# Current Task
- [completed] Reproduce AI Expand / AI Polish failure path in mindmap editor
- [completed] Isolate whether the break is in frontend modal state, API wiring, or AI provider routing
- [completed] Fix the root cause with the smallest safe change
- [completed] Verify with build + backend compile and note results

# Working Notes
- User reports AI Expand and AI Polish were broken after recent provider/settings changes.
- Root cause was backend AI response handling and prompt discipline, not the popup buttons.
- Gemini text lane still wrapped or malformed JSON for expand, so strict JSON parsing needed a tolerant fallback.
- Live app also needed a restart so the running process picked up the backend fix.

# Results
- Added tolerant JSON extraction for AI expand so Gemini code-fence / malformed JSON does not degrade into junk nodes.
- Tightened AI polish prompts so title/note rewrite stays scoped to the selected node instead of echoing the whole opportunity context.
- Verified with direct live calls to `/api/mindmap/opportunity/80/ai-expand` and `/api/mindmap/opportunity/80/ai-polish` after restart.
- Build and backend compile both pass.
