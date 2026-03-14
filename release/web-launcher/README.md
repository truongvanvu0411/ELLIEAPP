# Ellie Web Launcher Package

This folder contains the packaging assets for a shareable Windows build of the web version.

## Build

From the repo root:

```powershell
.\release\web-launcher\build.ps1
```

## Output

The packaged launcher is written to:

```text
release\web-launcher\dist\EllieWebLauncher.exe
```

## How it works

- Starts the local FastAPI server from the packaged bundle
- Opens the default browser to the local Ellie Web URL
- Keeps a small launcher window open so the user can reopen the browser or stop the app cleanly

## Share with another user

Send `EllieWebLauncher.exe` to the other user. When they open it, the app creates its writable `data` folder next to the executable if needed and seeds the bundled SQLite database automatically.
