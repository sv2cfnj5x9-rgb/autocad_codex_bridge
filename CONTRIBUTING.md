# Contributing

Thanks for improving AutoCAD Codex Bridge.

## Development Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Run a syntax check:

```powershell
python -m py_compile autocad_codex_bridge\server.py client.py draw_ahu_structure.py draw_iphone17_three_views.py
```

Run dry-run mode before testing against a real drawing:

```powershell
$env:AUTOCAD_BRIDGE_DRY_RUN="1"
python -m uvicorn autocad_codex_bridge.server:app --host 127.0.0.1 --port 8766
```

## Guidelines

- Keep AutoCAD version-specific behavior configurable.
- Prefer structured JSON actions over arbitrary command strings.
- Avoid destructive actions unless they include clear confirmation or safety checks.
- Test on copied DWG files, not production drawings.
