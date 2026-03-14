# Lessons Learned

- 2026-03-13: Adding a new UI dependency is not fully verified by service-level UAT.
  Detection signal: `GUI smoke check` failed with `ModuleNotFoundError: No module named 'PIL'` even though UAT passed.
  Prevention rule: after changing desktop UI imports or build assets, run a real GUI smoke check and ensure the venv has been updated from `requirements.txt` before building the `.exe`.
- 2026-03-14: New modal child widgets must not assume `self.app` exists unless the modal base class stores it.
  Detection signal: `TaskDialog` rendered a blank/degraded section after adding the calendar field, and a direct repro raised `AttributeError: 'TaskDialog' object has no attribute 'app'`.
  Prevention rule: when extending modal dialogs, either pass dependencies explicitly to child widgets or store shared app context on the modal base class before wiring new composite fields.
- 2026-03-14: FastAPI lifespan setup is not guaranteed in tests unless the client enters the app context.
  Detection signal: initial API smoke with `TestClient(app)` failed because `request.app.state.services` was missing.
  Prevention rule: when verifying a FastAPI app that relies on lifespan state, use `with TestClient(app) as client:` or an equivalent startup-aware runner.
- 2026-03-14: SPA fallback routes must never swallow unknown `/api/*` requests.
  Detection signal: the web Settings screen showed `Unexpected token '<'` because a missing API path returned `index.html` with `200 text/html` instead of a JSON error.
  Prevention rule: when serving a bundled SPA from the backend, explicitly short-circuit unmatched `/api/*` paths to structured JSON 404 responses before the HTML fallback.
- 2026-03-14: Web API adapters must strip UI-only fields before delegating to core services.
  Detection signal: a `PATCH /api/tasks/{id}` smoke test failed with `TaskService.update_task() got an unexpected keyword argument 'opportunity_id'`.
  Prevention rule: when reusing shared service methods from the web layer, validate the exact service signature and remove transport-only fields before forwarding payloads.
- 2026-03-14: Timeline headers, boundaries, bars, and drag conversion must share the exact same day-span math.
  Detection signal: a task ending on `2026-04-25` looked correct in the popup but visually spilled into May in Master Schedule, and resize math could commit the day after the intended end date.
  Prevention rule: when rendering or editing gantt-style timelines, compute month widths, separator positions, bar widths, and percent-to-date conversions from one shared inclusive date span instead of mixing equal-width CSS columns with day-based percentages.
- 2026-03-14: GUI launchers that embed Uvicorn need thread-safe startup settings for packaged builds.
  Detection signal: the packaged `EllieWebLauncher.exe` exited immediately because Uvicorn tried to install signal handlers in a background thread, then crashed again because the default logging formatter expected `stdout/stderr` in a windowed executable.
  Prevention rule: when starting Uvicorn inside a desktop launcher, disable `install_signal_handlers`, avoid default console log config in windowed mode, and smoke-test the actual packaged `.exe` rather than assuming the plain Python script proves packaging works.
