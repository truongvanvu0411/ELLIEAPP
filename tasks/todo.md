- [x] Restate goal + acceptance criteria
- [x] Locate the current web entrypoint and packaging constraints
- [x] Design a minimal launcher flow for a shareable web `.exe`
- [x] Implement launcher + packaging files inside a dedicated repo folder
- [x] Build the frontend bundle and packaged `.exe`
- [x] Smoke test the packaged launcher
- [x] Summarize changes + verification story
- [x] Record lessons (if any)

Acceptance Criteria
- The repo contains a dedicated packaging folder for the shareable web build.
- There is a Windows `.exe` launcher that starts the local web app and opens it for the user.
- The packaged build includes the bundled frontend, logo, fonts, and seed database needed to run on another machine.

Working Notes
- Prefer the smallest reliable approach: package the existing FastAPI + React bundle with a tiny launcher window instead of introducing a new desktop shell dependency.
- A one-file PyInstaller build is acceptable if the launcher can start the server and the app works from the extracted bundle.

Results
- Added `main_web_launcher.py` as a small native launcher that starts the bundled FastAPI app, opens the browser, and shuts the server down when the launcher closes.
- Added `release/web-launcher/` with the PyInstaller spec, build script, and packaging README.
- Built `release/web-launcher/dist/EllieWebLauncher.exe`.
- Smoke-tested the packaged `.exe` by launching it, confirming `http://127.0.0.1:8000/api/health` returned `200 {"status":"ok"}`, then stopping the launcher and confirming the port stopped responding.
