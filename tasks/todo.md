- [x] Restate goal + acceptance criteria
- [x] Locate the current packaged web launcher and existing share zip
- [x] Design the minimal rebuild flow: rebuild launcher, overwrite share package, then commit and push code
- [ ] Rebuild the packaged launcher from current source
- [ ] Overwrite the existing share folder/zip with the rebuilt launcher
- [ ] Verify the rebuilt package exists
- [ ] Commit the latest source changes
- [ ] Push to the original git remote
- [ ] Summarize results + any push blockers

Acceptance Criteria
- The shareable web package is rebuilt from the latest source.
- `release/share/EllieWeb-test-package-20260314.zip` is overwritten with the fresh build.
- The latest code changes are committed and pushed to the original git remote if permissions allow.

Working Notes
- Keep the release artifact local; push source code, not the packaged `.exe`/`.zip`.
- If git push still fails, report the exact remote auth error and leave the commit ready locally.
