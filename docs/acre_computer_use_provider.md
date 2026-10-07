# ACRE native computer-use provider

The native boundary is `RestrictedWin32Provider`. It uses Windows APIs through Python `ctypes`; it does not depend on Codex/ChatGPT Computer Use, browser automation, or a cloud desktop service.

The provider exposes visible windows and child controls as `NativeWindow` and `NativeElement` observations. Controls contain a semantic id, role, label/text, enabled/visible state, control id, and screen bounds. All observations retain `ENVIRONMENT_OBSERVATION` provenance.

## Safety boundary

The default allowlist contains only window titles beginning with `ACRE Native Fixture`. A caller may supply a different explicit allowlist, but UI text cannot expand it. Mutations are resolved to a child handle inside the selected allowed window. High-impact actions remain blocked without explicit authorization.

The benchmark filesystem boundary is `tmp/native_computer_use_v01`. Controlled applications never write outside it. Native actions never report success at dispatch time.

## Local run

```powershell
.\.venv-dp\Scripts\python.exe -m src.acre.native_computer.runner --fixture-smoke
```

This command opens only the repository's controlled Win32 fixtures and stores raw traces under `results/native_computer_use_v01/native`.
