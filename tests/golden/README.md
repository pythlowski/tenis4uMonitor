# Golden cases for the window rules

Each file is one behavioural case for the window rules (PRD BR-1–BR-3, ADR-0004): free 30-min slots of
one day plus filters in, expected windows out. Both test suites run every file:

- Python: `tests/test_golden.py` (`availability.court_windows`)
- TypeScript: `web/src/app/domain/windows.golden.spec.ts`

Format: `date` (the day), `now` (local Warsaw time, windows starting earlier are hidden), `courts`
(`short` + free `slots` with `start` `HH:MM` and `since`), `filters` (`duration` in minutes, optional
`from`/`to` `HH:MM`), `expected` windows (`court`, `start`, `end`, `since`), compared ignoring order.
Times of day and the weekend option are frontend-only and are not part of these cases.
