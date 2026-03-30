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
- 2026-03-16: Web modals must never dismiss on backdrop interaction when forms contain selectable text.
  Detection signal: dragging a text selection from inside a popup field to outside the dialog closed the popup immediately and discarded in-progress edits.
  Prevention rule: for editable modals, disable backdrop-dismiss by default and route every close path through one dirty-aware `requestClose` guard.
- 2026-03-16: Packaging scripts and spec files must be updated together when release assets move folders.
  Detection signal: the launcher rebuild failed because `build.ps1` resolved the repo root as `release`, and the spec resolved `ROOT` one level too shallow after the packaging assets lived under `release/share/web-launcher`.
  Prevention rule: whenever packaging files are relocated, re-verify every relative path in both the build script and the `.spec` file before assuming rebuilds still work.
- 2026-03-16: Service smoke tests must read actual master data values instead of hardcoding guessed labels.
  Detection signal: a customer-opportunity verification script failed with `ValidationError("Pipeline status is invalid.")` because the temporary DB did not contain the guessed Vietnamese stage label.
  Prevention rule: when verifying workflows against seeded master data, fetch allowed values from `MasterDataService` first and build the test payload from those values.
- 2026-03-17: A successful bundle build is not enough for React changes that touch a specific render path.
  Detection signal: the app white-screened on `/opportunities` with `ReferenceError: month is not defined` even though `npm run build` passed after the schedule header refactor.
  Prevention rule: after modifying a view-specific render path, run at least one route-level smoke check against that screen instead of relying on compile/build success alone.
- 2026-03-17: Timeline drag persistence must be derived from the snapped slot model, not reinterpreted through separate percent-to-date rounding.
  Detection signal: after resizing a gantt bar to the visible target cell, saving shifted the entire bar left or right by one slot.
  Prevention rule: when a drag UI already snaps to discrete slots, commit the persisted start/end dates from those snapped slot counts directly and add a small deterministic math smoke check.
- 2026-03-17: Drag release logic must recompute from the final `mouseup` position instead of trusting the last `mousemove` draft.
  Detection signal: the gantt bar looked correct while the mouse was still held down, but snapped one cell after release when the final pointer move did not fire another `mousemove`.
  Prevention rule: for pointer-driven resize interactions, run the same snap calculation on `mouseup` before persisting so release behavior matches the exact visible cursor position.
- 2026-03-17: Date-only timeline values must never round-trip through `toISOString()` in a positive UTC offset timezone.
  Detection signal: gantt bars visually snapped to the intended slot while dragging, but after save they rerendered one day earlier because local-midnight dates serialized to the previous UTC date.
  Prevention rule: keep day-only values as local `YYYY-MM-DD` strings or format them from local date parts; do not derive persisted date-only fields from `Date.toISOString().slice(0, 10)`.
- 2026-03-20: Settings screens should not render soft-deleted master rows unless there is an explicit recovery workflow.
  Detection signal: deleting a user/master value only disabled it in the DB, but the settings screen kept showing the row as inactive, which made delete look broken and cluttered the UI.
  Prevention rule: if delete is implemented as soft-delete for safety, return/filter active records by default in admin UIs and add separate recovery tooling only when it is intentionally supported.
- 2026-03-20: Local web verification must hit the exact live port/process the user is browsing, not only `TestClient` or a newly spawned background server.
  Detection signal: backend source code and `TestClient` both showed `/api/settings/ai` and `/api/forecast/dashboard` working, but the browser still hit `405/404` because port `8002` was serving a stale Python process and the frontend also sent an empty `customer_id=` query.
  Prevention rule: after web changes, verify the actual browser port with a real HTTP request against the same running instance, and strip blank query params on the client before sending typed filter values.
- 2026-03-21: Import flows that create related rows inside one transaction must reuse the caller connection when they call shared CRUD services.
  Detection signal: reset/import from the real forecast workbook failed with `ValidationError("Customer not found.")` because forecast import inserted customers on one open connection, then `create_opportunity()` opened a fresh connection that could not see those uncommitted parent rows yet.
  Prevention rule: when reusing shared service methods inside an import/reset transaction, add an optional `conn` parameter and keep all related inserts on the same database connection.
- 2026-03-21: Dynamic SQL helpers must execute the built SQL string itself, not wrap it inside another quoted string.
  Detection signal: forecast dedupe/update logic silently behaved incorrectly because `_find_existing_record()` executed the literal string `{query}` instead of the composed SQL statement.
  Prevention rule: whenever a helper builds SQL incrementally, add at least one direct smoke check for the exact lookup path and execute the final query variable directly.
- 2026-03-21: React hooks must stay above all early-return branches, even in small dashboard tweaks.
  Detection signal: `/dashboard` white-screened with minified React error `#310` immediately after adding customer dedupe logic because `useMemo()` was placed after loading/error early returns.
  Prevention rule: when adding hooks to a component with guard returns, place the new hook declarations before any conditional `return` and verify the route with a real browser runtime, not only API/build checks.
- 2026-03-21: Stacked detail screens should not combine `flex: 1` children with parent `overflow: hidden` unless the height contract is explicit.
  Detection signal: the Opportunities page showed `Project Tasks` visually colliding with `Revenue` and `Opportunity Mindmap`, and the schedule/tab switch looked broken because the top panel consumed/clipped the vertical flow.
  Prevention rule: for page sections that need to stack naturally, let the main column overflow visibly, add explicit gaps between panels, and keep scroll constraints local to the inner body that actually needs scrolling.
- 2026-03-21: Modal forms should not depend on freshly-created array props in their reset effect dependencies.
  Detection signal: typing inside the Task create popup immediately cleared the field because `setTaskFormDirty()` rerendered the parent, recreated `stageNames/stageStatuses`, and triggered `TaskForm` to rebuild its initial state on every keystroke.
  Prevention rule: memoize derived option arrays passed into modal forms, or key the reset effect to stable identifiers rather than array identity.
- 2026-03-21: Live web verification must restart the real local runner before trusting route/API behavior after backend refactors.
  Detection signal: `/api/mindmap/customer/33` still returned the old `nodes/edges` payload shape even after the new document-first service and routes were compiled, because port `8002` was serving a stale process.
  Prevention rule: after changing live FastAPI route payload shapes, restart the actual local runner and verify the exact browser port before assuming compile/TestClient results reflect what the user will see.
- 2026-03-21: Autosave editors should snapshot the last persisted document and skip saving on initial load.
  Detection signal: the new mindmap editor showed `Saving...` immediately on first open and unnecessarily bumped save state/version because the autosave effect treated the loaded document as a fresh edit.
  Prevention rule: keep a serialized `lastSavedSnapshot` (document + viewport + title) and only schedule autosave when the current editor state differs from the last persisted snapshot.
- 2026-03-21: Custom graph nodes should separate the drag surface from inline controls, and inspector forms should not write straight into graph state on every keystroke.
  Detection signal: the mindmap editor felt impossible to drag, inline title editing was unreliable, and inspector text fields felt broken because the node body was crowded with buttons while graph rerenders fought direct controlled writes.
  Prevention rule: in graph editors, keep a clean dedicated drag surface, mark inline inputs as `nodrag`, remove non-essential node-local controls, and use a small local draft state for inspector text before committing back into the graph document.

- 2026-03-21: After programmatic itView, do not immediately persist the pre-fit viewport back into state.
  Detection signal: Smart Create briefly showed the generated branches, then snapped back to a root-only view because the editor restored the old viewport right after fitting.
  Prevention rule: when fitting a graph after structural changes, let the fit finish and use the resulting viewport from flow callbacks instead of reading getViewport() before the animation settles.
- 2026-03-21: Initial document-load effects in autosave editors must not depend on unstable parent callback props.
  Detection signal: `Smart create -> Apply` correctly built a 31-node local document, but the editor immediately reloaded a stale 4-node server snapshot because the parent rerender changed `onError`/`onNotice` identities and retriggered the load effect.
  Prevention rule: store parent callback props in refs for effect-time usage, and key load/autosave effects only to real document identity inputs such as `entityType` and `entityId`.
- 2026-03-21: Long JSON-only LLM outputs are brittle for complex planning trees, even when the schema is valid.
  Detection signal: Smart Create repeatedly failed with `AI smart create returned invalid JSON` because the model response was truncated mid-structure when asked to generate the entire multi-level tree, relations, and planning metadata in one shot.
  Prevention rule: ask the model only for a compact planning brief, then build the deeper deterministic tree/relations in backend code from normalized business context and a small AI summary.
- 2026-03-21: Mixed “context fields” and “planning fields” in the same opportunity tab make users re-enter data and hide the true Smart Create inputs.
  Detection signal: the opportunity popup felt duplicative because revenue, target timing, assumptions, and stakeholder responsibility were spread across tabs without a single planning source of truth.
  Prevention rule: keep opportunity editing split into identity/context, planning assumptions, and stakeholder ownership; Smart Create should read planning + stakeholders directly and treat the general overview as background only.
- 2026-03-21: Tab UIs inside dense modals should keep the tab bar and action footer fixed while only the inner content scrolls.
  Detection signal: the previous opportunity popup layout made the tab rail stretch and jump as stakeholder cards changed height, which felt visually unstable and hard to use.
  Prevention rule: use a fixed horizontal tab bar, a dedicated content panel with its own scrolling, and a sticky footer for save/cancel so tab switching does not reflow the shell.
- 2026-03-21: AI-assisted graph editors need one request/controller lifecycle per action, not one shared “working” flag.
  Detection signal: `AI Expand` and `Polish` worked once, but subsequent clicks felt dead because preview/loading state from the previous action lingered and there was no request-specific cancellation path.
  Prevention rule: model each AI action as its own modal lifecycle, keep an `AbortController` per in-flight request, and clear preview/loading/mode state on every apply, dismiss, and abort.
- 2026-03-21: “Convert mindmap to tasks” should not depend entirely on the model returning perfect JSON.
  Detection signal: the first live `POST /api/mindmap/opportunity/80/ai-convert-tasks` returned `400` with `AI convert to tasks returned invalid JSON.` even though the feature concept and prompt were sound.
  Prevention rule: for complex AI-to-structured-data conversions, keep a deterministic fallback that can build a minimally usable preview from the current document when the model output is malformed or empty.
- 2026-03-21: Revenue-planning helpers must normalize target currency and staffing unit prices before converting revenue into man-month estimates.
  Detection signal: Smart Create originally showed absurd `onsite/offshore equivalent` values in the hundreds because the target was stored in `VND` while the configured onsite/offshore unit prices were effectively `JPY`-scale numbers.
  Prevention rule: when converting revenue targets into staffing MM, first infer or supply a common currency basis (for example from forecast FX data) and only then compute onsite/offshore MM patterns.
- 2026-03-21: Currency-aware planning previews must carry the chosen display/target currency all the way into every formatter instead of relying on a default money suffix.
  Detection signal: the Smart Create setup popup correctly showed `12,000,000 JPY`, but the preview cards still rendered `12,000,000 VND` and monthly amounts in `VND` because `_format_money(...)` defaulted to `VND` and preview helpers did not pass `target_currency`.
  Prevention rule: once a planning context resolves `target_currency` and `pricing_currency`, pass them explicitly into every preview/prompt formatter for target, monthly, pattern, and price values; never let currency-sensitive previews fall back to a generic default.
- 2026-03-21: Revenue-planning mindmaps must separate pre-sales months from revenue-bearing months instead of dividing target evenly across the whole selling window.
  Detection signal: Smart Create originally put a `Target tháng` node on hearing/discovery months, which implied revenue could be recognized before contract close and delivery readiness.
  Prevention rule: compute a phase-aware month plan from `target_start_date`, `target_end_date`, `contract_lead_time_days`, and `delivery_prep_days`; only revenue-bearing months get monthly revenue targets, while earlier months carry commercial milestones/actions only.
- 2026-03-21: Task deadline heuristics should prefer the earliest relevant commercial milestone, not the first keyword match in a mixed description.
  Detection signal: `Convert to tasks` initially anchored a strategy/commercial draft to `delivery_ready` simply because the description contained the word `delivery`, even though the task should have been due before proposal/contract alignment.
  Prevention rule: order timing heuristics from strategy/commercial -> contract -> proposal -> discovery -> delivery, and include a human-readable `date_reason` plus `planning_anchor` in every generated task draft.
- 2026-03-21: Compile/build passing is not enough after widening SQL payloads. I introduced dual-currency opportunity columns and the app still compiled, but the live create route failed with `sqlite3.OperationalError: 45 values for 49 columns`. Detection signal: live `POST /api/opportunities` smoke test after restart. Prevention rule: whenever an `INSERT`/`UPDATE` column list changes materially, run a real route-level create/update smoke test, or build SQL placeholders from the values tuple instead of counting them manually.
- 2026-03-21: Mindmap-to-task conversion must classify planning branches as context before any AI or fallback task expansion.
  Detection signal: `Convert to tasks` was turning nodes like `Nếu đi theo fixed cost`, `Kế hoạch theo thời gian`, and `Tháng 03/2026` into bogus tasks because fallback logic accepted broad kinds such as `strategy` and `timeline`.
  Prevention rule: run an explicit actionability filter first, keep non-action branches only as context labels, and only let action-capable nodes flow into task draft generation.
- 2026-03-21: Generic action containers such as `Action trọng tâm` should inherit their concrete task title from note content, not from ancestor context.
  Detection signal: after filtering out month/timeline labels, fallback task drafts still appeared as vague titles like `Thực hiện bước hành động trong nhánh ...` because rewrite logic had no verb in the title and ignored the action note.
  Prevention rule: when a node label is generic but its note contains a real action, derive the task title from the first actionable note clause and then dedupe drafts by title plus planning anchor.
- 2026-03-21: Long-running AI UX in the mindmap editor needs explicit progress state, not just an indeterminate loader.
  Detection signal: Smart Create, AI Expand/Polish/Summarize, and Convert to tasks all showed the animated loader, but users still could not tell whether the request was moving or stuck.
  Prevention rule: keep the animation, but pair it with a lightweight estimated percentage that advances during the request and resets on apply, dismiss, abort, or error.
- 2026-03-21: When a backend delete/archive route already exists, prefer wiring the web client into that path instead of inventing a parallel remove flow; keep inline-list deletion and modal deletion on one shared handler so refresh/confirmation behavior stays consistent.
- 2026-03-21: When adding a second AI provider, first route all call sites through a provider-agnostic lane selector (`planning` vs `text`) before touching UI knobs; otherwise settings may appear to switch providers while hidden direct provider calls still bypass the new configuration.
- 2026-03-21: Do not split AI provider selection across a generic system panel and a separate credentials panel; users think in terms of "which AI service am I using?" not "which subsystem owns this setting?".
  Detection signal: even after Gemini routing worked, the UI still felt wrong because the active provider/model lived beside currency settings while API keys lived somewhere else, making the setup look like two unrelated forms.
  Prevention rule: keep money/exchange settings in `System Settings`, and group `active provider`, provider-specific API key, and provider-specific model choices into one `AI Services` panel with a single save action and a radio button for the active service.
- 2026-03-21: When a feature is intentionally disabled, disable it with a balanced custom layout rather than leaving native controls half-active.
  Detection signal: `Forecast Import` looked broken because the native file input height, text input, and buttons were visually misaligned, and the user could still think the feature was available.
  Prevention rule: replace native file input chrome with a system-styled button shell, show an explicit "temporarily unavailable" note, and disable every related control together so the panel looks intentionally paused rather than unfinished.
- 2026-03-22: A one-cell drift in a day-based timeline can be a timezone serialization bug, not a drag math bug.
  Detection signal: resizing the right edge of a Gantt bar in Asia/Tokyo always shifted the saved range by exactly one day on mouseup, and logs showed `startDate`/`endDate` changing after commit even when the draft slots were correct.
  Prevention rule: never serialize local day slots with `toISOString().slice(0, 10)` in the web client; parse `YYYY-MM-DD` strings as local dates and format input values with local year/month/day helpers so slot-based timelines stay stable across positive UTC offsets.

- 2026-03-30: After changing AI provider/model routing, smoke-test each feature endpoint (expand, polish, summarize, smart create, convert) on the live server. Gemini may still wrap JSON in code fences even with JSON-oriented prompting, so response parsing must tolerate fenced or partially malformed JSON instead of line-splitting into junk nodes.
