# Task 4 — Assumptions, decisions and limitations

## Inputs and changes
- Continued from the available Task 3 HomeEase mock-API project, rather than rewriting it.
- Preserved all seven supplied Task 4 inputs without edits. Regenerated the working
  JSON from the supplied CSV and checked exact equality with the supplied mock JSON.
- Every service has the given fictional ID/name, duration in minutes, numeric price and
  HH:MM slot. Repeated names are deliberately kept; the ID distinguishes them.
- Synthetic demo customer and example.com email are browser-only. No real contact
  information, external images, credentials, private data or payment data is needed.

## Test and deployment decisions
- Continue with same-origin Python standard-library HTTP server (no extra server dependencies).
- Use local/sandbox deployment, required by the supplied working conditions.
- Keep the original layout and add tablet navigation breakpoint, main-content skip target,
  visible focus styling, and actionable catalog/history retry navigation.
- Normalize failed fetch messages, preserve form data on failed POST and permit retry.
- Add opt-in first-request 503 flags to reproduce real HTTP failures deterministically.
  Ensure those flags cannot create a reservation on the failed request.
- Test API directly, exercise actual frontend JS with DOM/event doubles and actual HTTP,
  verify markup/CSS rules, and attempt browser checks. Run deployment smoke last.
- Validation uses the given CSV template's fields; distinguish observed PASS from NOT RUN.
  Evidence is in readable text, not imaginary screenshots.

## Limitations
- Chromium was unavailable locally, its download failed, and the remote browser
  could not reach the sandbox server. Actual viewport rendering, native Tab
  order and keyboard-only interactions remain pending. The static and DOM-double
  tests do not substitute for those browser checks. Run the Playwright tests locally.
- This is a single-machine preview, not a public production deployment.
  GitHub stores source/evidence; GitHub Pages cannot run this Python API.
- No persistent database or login; restart clears demo bookings.
- Currency was unspecified; INR is display-only. Booking slots repeat on all
  dates within today through the next 90 days. No real provider schedules.
- Failed request simulation covers explicit HTTP 503 and injected request rejection,
  not every possible network outage or timeout.
- Automated accessibility is not a guarantee of full WCAG compliance.

## Reproducibility
The source, original data, data generator, test scripts, observed evidence and
Windows launcher are packaged together. No external service is required.
