---
description: Run UI and integration tests on the website using the Playwright skill
---

Use the playwright skill to run UI and integration tests against the BSO frontend at `http://localhost:5173`.

Follow these steps:
1. Check if the Vite dev server is running on port 5173. If not, start it: `cd apps/web && npm run dev`.
2. Open the app, inspect the accessibility snapshots, and map out the main user flows (navigation, forms, buttons, and interactive states).
3. Test each critical flow end-to-end, checking for broken layouts, console errors, or failed network requests.
4. For integration testing, intercept the primary API endpoints to verify how the UI handles both valid data and error states (such as 500 responses or empty payloads).
5. Save the passing flows as reusable Playwright test files in `tests/` using resilient role-based locators (`getByRole`, `getByLabel`).
6. Summarize any UI bugs, console warnings, or API integration issues found, and propose fixes for the broken components.
