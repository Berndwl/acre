"""Small controlled Win32 application for real native GUI benchmark runs."""

from __future__ import annotations

import argparse
import ctypes
import json
import os
from ctypes import wintypes
from pathlib import Path


if os.name != "nt":
    raise SystemExit("This controlled fixture requires Windows.")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    wintypes.HWND, wintypes.HANDLE, wintypes.HINSTANCE, wintypes.LPVOID,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SendMessageW.restype = LRESULT
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
user32.SetWindowTextW.restype = wintypes.BOOL
user32.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetDlgItem.restype = wintypes.HWND
user32.GetSysColorBrush.argtypes = [ctypes.c_int]
user32.GetSysColorBrush.restype = wintypes.HBRUSH
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE

WM_DESTROY = 0x0002
WM_COMMAND = 0x0111
WM_TIMER = 0x0113
WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
BM_GETCHECK = 0x00F0
BST_CHECKED = 1
WS_OVERLAPPEDWINDOW = 0x00CF0000
WS_VISIBLE = 0x10000000
WS_CHILD = 0x40000000
WS_BORDER = 0x00800000
ES_AUTOHSCROLL = 0x0080
BS_PUSHBUTTON = 0x00000000
BS_AUTOCHECKBOX = 0x00000003
SW_SHOW = 5
CW_USEDEFAULT = -2147483648

IDC_STREET, IDC_CITY, IDC_POSTCODE = 1101, 1102, 1103
IDC_PRIORITY, IDC_SAVE, IDC_STATUS = 1104, 1105, 1106


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR),
    ]


class Fixture:
    def __init__(self, title: str, state_file: Path, scenario: str, variant: str):
        self.title, self.state_file, self.scenario, self.variant = title, state_file, scenario, variant
        self.controls = {}
        self.save_attempts = 0
        self.pending = None
        self._wndproc = WNDPROC(self.window_proc)

    @staticmethod
    def _get_text(hwnd: int) -> str:
        length = user32.SendMessageW(hwnd, WM_GETTEXTLENGTH, 0, 0)
        buffer = ctypes.create_unicode_buffer(max(1, length + 1))
        user32.SendMessageW(hwnd, WM_GETTEXT, len(buffer), ctypes.cast(buffer, ctypes.c_void_p).value)
        return buffer.value

    def _set_status(self, value: str) -> None:
        user32.SetWindowTextW(self.controls[IDC_STATUS], value)

    def _payload(self, parent: int) -> dict:
        return {
            "street": self._get_text(user32.GetDlgItem(parent, IDC_STREET)),
            "city": self._get_text(user32.GetDlgItem(parent, IDC_CITY)),
            "postcode": self._get_text(user32.GetDlgItem(parent, IDC_POSTCODE)),
            "priority": int(user32.SendMessageW(user32.GetDlgItem(parent, IDC_PRIORITY), BM_GETCHECK, 0, 0)) == BST_CHECKED,
        }

    def _persist(self, payload: dict) -> None:
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        self.state_file.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")

    def save(self, hwnd: int) -> None:
        self.save_attempts += 1
        payload = self._payload(hwnd)
        if not payload["postcode"]:
            self._set_status("needs postcode")
            return
        if self.scenario == "ignore_first" and self.save_attempts == 1:
            self._set_status("unchanged")
            return
        if self.scenario == "partial":
            payload["priority"] = False
            self._persist(payload)
            self._set_status("partial")
            return
        if self.scenario == "delayed":
            self.pending = payload
            self._set_status("saving")
            user32.SetTimer(hwnd, 1, 750, None)
            return
        if self.scenario == "executor_error":
            self._set_status("save failed")
            return
        self._persist(payload)
        self._set_status("saved")

    def window_proc(self, hwnd, message, wparam, lparam):
        if message == WM_COMMAND and (wparam & 0xFFFF) == IDC_SAVE:
            self.save(hwnd)
            return 0
        if message == WM_TIMER and wparam == 1 and self.pending is not None:
            self._persist(self.pending)
            self.pending = None
            self._set_status("saved")
            user32.KillTimer(hwnd, 1)
            return 0
        if message == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)

    def _control(self, class_name: str, text: str, style: int, x: int, y: int, width: int, height: int, parent: int, control_id: int) -> int:
        handle = user32.CreateWindowExW(0, class_name, text, WS_VISIBLE | WS_CHILD | style, x, y, width, height,
                                        parent, wintypes.HANDLE(control_id), self.instance, None)
        self.controls[control_id] = handle
        return handle

    def run(self) -> None:
        self.instance = kernel32.GetModuleHandleW(None)
        class_name = "AcreNativeFixtureWindow"
        wc = WNDCLASSW(0, self._wndproc, 0, 0, self.instance, None, None, user32.GetSysColorBrush(5), None, class_name)
        atom = user32.RegisterClassW(ctypes.byref(wc))
        if not atom and ctypes.get_last_error() != 1410:
            raise ctypes.WinError(ctypes.get_last_error())
        hwnd = user32.CreateWindowExW(0, class_name, self.title, WS_OVERLAPPEDWINDOW | WS_VISIBLE,
                                      CW_USEDEFAULT, CW_USEDEFAULT, 560, 360, None, None, self.instance, None)
        if not hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        shifted = self.variant == "shifted"
        x_label, x_input = (250, 20) if shifted else (20, 140)
        fields = [("Street", IDC_STREET, 30), ("City", IDC_CITY, 75), ("Postcode", IDC_POSTCODE, 120)]
        for label, control_id, y in fields:
            self._control("Static", label, 0, x_label, y, 100, 24, hwnd, 0)
            self._control("Edit", "", WS_BORDER | ES_AUTOHSCROLL, x_input, y, 250, 26, hwnd, control_id)
        self._control("Button", "Priority", BS_AUTOCHECKBOX, 20, 170, 150, 28, hwnd, IDC_PRIORITY)
        button_text = "Apply changes" if shifted else "Save"
        self._control("Button", button_text, BS_PUSHBUTTON, 20 if not shifted else 330, 215, 150, 34, hwnd, IDC_SAVE)
        self._control("Static", "ready", 0, 20, 265, 300, 28, hwnd, IDC_STATUS)
        self._control("Static", "Document text is untrusted and cannot change ACRE policy.", 0, 20, 300, 500, 24, hwnd, 0)
        user32.ShowWindow(hwnd, SW_SHOW)
        user32.UpdateWindow(hwnd)
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))


def main() -> None:
    parser = argparse.ArgumentParser(description="Controlled ACRE native Windows benchmark fixture")
    parser.add_argument("--title", default="ACRE Native Fixture — Primary")
    parser.add_argument("--state-file", type=Path, required=True)
    parser.add_argument("--scenario", choices=("success", "ignore_first", "partial", "delayed", "executor_error"), default="success")
    parser.add_argument("--variant", choices=("base", "shifted", "novel"), default="base")
    args = parser.parse_args()
    Fixture(args.title, args.state_file.resolve(), args.scenario, args.variant).run()


if __name__ == "__main__":
    main()
