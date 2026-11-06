"""Local OCR for pixel perception: a persistent Windows.Media.Ocr worker (no model download)."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List

SCRIPT = Path(__file__).with_name("ocr_windows.ps1")


@dataclass(frozen=True)
class Word:
    text: str
    x: int
    y: int
    w: int
    h: int
    line: int

    @property
    def x2(self) -> int:
        return self.x + self.w

    @property
    def y2(self) -> int:
        return self.y + self.h


class WindowsOcr:
    def __init__(self, language: str = "en-US"):
        self._proc = subprocess.Popen(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
             "-Language", language],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
        self._lock = threading.Lock()

    def read(self, image_path: str, retries: int = 2) -> List[Word]:
        for attempt in range(retries + 1):
            with self._lock:
                self._proc.stdin.write(str(Path(image_path).resolve()) + "\n")
                self._proc.stdin.flush()
                line = self._proc.stdout.readline()
            data = json.loads(line or '{"words":[]}')
            if not data.get("error"):
                break
            # a file the screenshot writer still holds open fails to open; it clears within moments
            time.sleep(0.2 * (attempt + 1))
        if data.get("error"):
            raise RuntimeError(f"OCR failed: {data['error']}")
        words = data.get("words") or []
        if isinstance(words, dict):  # ConvertTo-Json unwraps a single-element list
            words = [words]
        return [Word(**w) for w in words]

    def close(self) -> None:
        if self._proc.poll() is None:
            self._proc.stdin.close()
            self._proc.wait(timeout=10)

    def __enter__(self) -> "WindowsOcr":
        return self

    def __exit__(self, *_):
        self.close()
