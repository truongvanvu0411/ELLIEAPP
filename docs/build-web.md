# Ellie Web Runbook

## Local development

Backend:

```powershell
.\.venv\Scripts\python.exe main_web.py
```

Frontend dev server:

```powershell
cd web
cmd /c npm install
cmd /c npm run dev
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8000`.

## Production-style local run

Build the frontend:

```powershell
cd web
cmd /c npm run build
```

Start the backend:

```powershell
cd ..
.\.venv\Scripts\python.exe main_web.py
```

Then open:

```text
http://127.0.0.1:8000
```

## Packaging direction

- Keep FastAPI + React as the app core.
- Package later with a desktop shell such as Tauri or pywebview.
- Because the frontend is already bundled into `web/dist`, the shell only needs to start the local backend and render the web UI.
