# Free Court Finder: web app

Angular 22 (standalone, signals, zoneless) + Angular Material + Transloco. Design: `../docs/tech-design.md` §5.

```bash
npm ci
npm start          # http://localhost:4200, proxies /api to the backend on 127.0.0.1:8000 (python src/main.py)
npm test           # Vitest: domain logic, shared golden cases (../tests/golden), components
npm run e2e        # Playwright smoke test with a mocked API (first time: npx playwright install chromium)
npm run build      # dist/courtfinder/browser
```

API types are generated from the backend's OpenAPI schema:

```bash
npm run api:export   # backend schema → src/app/api/openapi.json (needs the Python venv)
npm run api:types    # → src/app/api/api-types.ts
```

Layout: `domain/` pure TypeScript (windows, filters, URL state, view model), `state/` signal stores,
`ui/` components, `i18n/` translations (`pl.json` is the source; `en.json` must have the same keys).
