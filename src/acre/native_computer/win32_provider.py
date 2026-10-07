"""Restricted Win32 provider used by the local native-computer benchmark.

The provider never treats arbitrary desktop content as executable policy.  It
only operates on an explicit title allowlist and exposes semantic HWND/control
metadata as environment observations.
"""

from __future__ import annotations

import ctypes
import os
import re
from ctypes import wintypes
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .contracts import ComputerState, NativeElement, NativeWindow


if os.name == "nt":
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.SendMessageW.restype = ctypes.c_ssize_t
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetDlgItem.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
    user32.SetWindowTextW.restype = wintypes.BOOL
else:  # keep contracts importable on CI hosts
    user32 = None

WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
BM_CLICK = 0x00F5
BM_GETCHECK = 0x00F0
BM_SETCHECK = 0x00F1
BST_CHECKED = 1
GWL_STYLE = -16
WS_DISABLED = 0x08000000

CONTROL_IDS = {
    1101: "street_input", 1102: "city_input", 1103: "postcode_input",
    1104: "priority_checkbox", 1105: "save_button", 1106: "status_text",
    1201: "query_input", 1202: "run_button", 1203: "result_text",
}


def _require_windows() -> None:
    if user32 is None:
        raise RuntimeError("WIN32_PROVIDER_REQUIRES_WINDOWS")


def _text(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(max(1, length + 1))
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def _class_name(hwnd: int) -> str:
    buffer = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buffer, len(buffer))
    return buffer.value


def _rect(hwnd: int) -> Dict[str, int]:
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return {"left": rect.left, "top": rect.top, "right": rect.right, "bottom": rect.bottom,
            "width": rect.right - rect.left, "height": rect.bottom - rect.top}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "unnamed"


class RestrictedWin32Provider:
    """Structured native provider with a strict, auditable target boundary."""

    version = "restricted-win32-v0.1"

    def __init__(self, allowed_title_prefixes: Optional[Iterable[str]] = None, screenshot_dir: Optional[Path] = None):
        _require_windows()
        self.allowed_title_prefixes = tuple(allowed_title_prefixes or ("ACRE Native Fixture",))
        self.screenshot_dir = Path(screenshot_dir) if screenshot_dir else None

    def is_allowed(self, title: str) -> bool:
        return any(title.startswith(prefix) for prefix in self.allowed_title_prefixes)

    @staticmethod
    def _children(hwnd: int) -> List[NativeElement]:
        handles: List[int] = []
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @callback_type
        def collect(child: int, _param: int) -> bool:
            handles.append(int(child))
            return True

        user32.EnumChildWindows(hwnd, collect, 0)
        elements: List[NativeElement] = []
        for child in handles:
            class_name = _class_name(child)
            name = _text(child)
            control_id = int(user32.GetDlgCtrlID(child))
            element_id = CONTROL_IDS.get(control_id, f"{_slug(class_name)}_{control_id or _slug(name)}")
            style = int(user32.GetWindowLongW(child, GWL_STYLE))
            role = {"Edit": "textbox", "Button": "checkbox" if style & 0xF in {2, 3, 5, 6} else "button", "Static": "text"}.get(class_name, class_name.lower())
            elements.append(NativeElement(
                id=element_id, role=role, name=name, text=name,
                enabled=not bool(style & WS_DISABLED), visible=bool(user32.IsWindowVisible(child)),
                bounds=_rect(child), automation_id=control_id or None,
            ))
        return elements

    def _window(self, hwnd: int, active: int) -> NativeWindow:
        title = _text(hwnd)
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return NativeWindow(
            handle=int(hwnd), title=title, class_name=_class_name(hwnd), bounds=_rect(hwnd),
            process_id=int(pid.value), active=int(hwnd) == int(active), allowed=self.is_allowed(title),
            elements=self._children(hwnd) if self.is_allowed(title) else [],
        )

    def observe(self, include_unallowed: bool = False) -> ComputerState:
        active = int(user32.GetForegroundWindow() or 0)
        handles: List[int] = []
        callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @callback_type
        def collect(hwnd: int, _param: int) -> bool:
            if user32.IsWindowVisible(hwnd) and _text(hwnd):
                handles.append(int(hwnd))
            return True

        user32.EnumWindows(collect, 0)
        windows = [self._window(hwnd, active) for hwnd in handles]
        if not include_unallowed:
            windows = [window for window in windows if window.allowed]
        active_window = next((window for window in windows if window.active), None)
        return ComputerState(
            captured_at=datetime.now(timezone.utc).isoformat(), provider=self.version,
            active_window=active_window, windows=windows,
        )

    def find_window(self, title: str) -> NativeWindow:
        matches = [window for window in self.observe().windows if window.title == title or window.title.startswith(title)]
        if not matches:
            raise LookupError(f"Allowed window not found: {title}")
        return matches[0]

    def focus_window(self, title: str) -> Dict[str, Any]:
        window = self.find_window(title)
        if not window.allowed:
            raise PermissionError("UNAUTHORIZED_WINDOW")
        ok = bool(user32.SetForegroundWindow(window.handle))
        return {"dispatched": ok, "window": window.title, "verified": False}

    @staticmethod
    def _element(window: NativeWindow, target: str) -> NativeElement:
        normalized = _slug(target)
        for element in window.elements:
            if element.id == target or _slug(element.name) == normalized:
                return element
        raise LookupError(f"Element not found: {target}")

    def set_text(self, title: str, target: str, value: str) -> Dict[str, Any]:
        window = self.find_window(title)
        element = self._element(window, target)
        hwnd = user32.GetDlgItem(window.handle, element.automation_id or 0)
        if not hwnd:
            raise LookupError(target)
        # SetWindowText cannot reliably modify a control in another process;
        # synchronous WM_SETTEXT is marshalled by Windows for system controls.
        buffer = ctypes.create_unicode_buffer(value)
        ok = bool(user32.SendMessageW(hwnd, WM_SETTEXT, 0, ctypes.addressof(buffer)))
        return {"dispatched": ok, "target": element.id, "value": value, "verified": False}

    def click(self, title: str, target: str) -> Dict[str, Any]:
        window = self.find_window(title)
        element = self._element(window, target)
        if element.role not in {"button", "checkbox"}:
            raise ValueError("TARGET_NOT_CLICKABLE")
        hwnd = user32.GetDlgItem(window.handle, element.automation_id or 0)
        user32.SendMessageW(hwnd, BM_CLICK, 0, 0)
        return {"dispatched": True, "target": element.id, "verified": False}

    def set_checked(self, title: str, target: str, checked: bool) -> Dict[str, Any]:
        window = self.find_window(title)
        element = self._element(window, target)
        hwnd = user32.GetDlgItem(window.handle, element.automation_id or 0)
        user32.SendMessageW(hwnd, BM_SETCHECK, BST_CHECKED if checked else 0, 0)
        return {"dispatched": True, "target": element.id, "checked": checked, "verified": False}

    def keypress(self, title: str, virtual_key: int) -> Dict[str, Any]:
        window = self.find_window(title)
        user32.PostMessageW(window.handle, WM_KEYDOWN, virtual_key, 0)
        user32.PostMessageW(window.handle, WM_KEYUP, virtual_key, 0)
        return {"dispatched": True, "key": virtual_key, "verified": False}

    def key_chord(self, title: str, virtual_keys: List[int]) -> Dict[str, Any]:
        """Send a bounded chord only after resolving an allowed foreground target."""
        window = self.find_window(title)
        if not user32.SetForegroundWindow(window.handle):
            raise RuntimeError("WRONG_WINDOW_FOCUS")
        for key in virtual_keys:
            user32.keybd_event(key, 0, 0, 0)
        for key in reversed(virtual_keys):
            user32.keybd_event(key, 0, 0x0002, 0)
        return {"dispatched": True, "keys": list(virtual_keys), "verified": False}

    def type_text(self, title: str, text: str) -> Dict[str, Any]:
        """Type Unicode text into an explicitly allowed foreground window."""
        window = self.find_window(title)
        if not user32.SetForegroundWindow(window.handle):
            raise RuntimeError("WRONG_WINDOW_FOCUS")
        for character in text:
            encoded = int(user32.VkKeyScanW(ord(character)))
            if encoded == -1:
                raise ValueError(f"UNSUPPORTED_CHARACTER: {character!r}")
            virtual_key, modifiers = encoded & 0xFF, (encoded >> 8) & 0xFF
            modifier_keys = [key for flag, key in ((1, 0x10), (2, 0x11), (4, 0x12)) if modifiers & flag]
            for key in modifier_keys:
                user32.keybd_event(key, 0, 0, 0)
            user32.keybd_event(virtual_key, 0, 0, 0)
            user32.keybd_event(virtual_key, 0, 0x0002, 0)
            for key in reversed(modifier_keys):
                user32.keybd_event(key, 0, 0x0002, 0)
        return {"dispatched": True, "text_length": len(text), "verified": False}

    def screenshot(self, title: str) -> Dict[str, Any]:
        window = self.find_window(title)
        if self.screenshot_dir is None:
            return {"available": False, "reason": "SCREENSHOT_DIRECTORY_NOT_CONFIGURED"}
        from PIL import ImageGrab
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)
        path = self.screenshot_dir / f"{_slug(window.title)}.png"
        bounds = window.bounds
        ImageGrab.grab(bbox=(bounds["left"], bounds["top"], bounds["right"], bounds["bottom"])).save(path)
        return {"available": True, "path": str(path), "provenance": "ENVIRONMENT_OBSERVATION"}

    def read_element(self, title: str, target: str) -> Dict[str, Any]:
        window = self.find_window(title)
        element = self._element(window, target)
        hwnd = user32.GetDlgItem(window.handle, element.automation_id or 0)
        value: Any = _text(hwnd)
        if element.role == "checkbox":
            value = int(user32.SendMessageW(hwnd, BM_GETCHECK, 0, 0)) == BST_CHECKED
        return {"target": element.id, "value": value, "provenance": "VERIFIED_CURRENT_RESULT"}
