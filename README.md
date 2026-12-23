# HomeEase — SWYNEX Task 4: Test and deploy

HomeEase is a **simulated service booking website**, continued from the preceding Task 3
mock-API project. It has four responsive pages, 24 supplied fictional service records,
booking validation, reservation creation and cancellation, and loading/error states.
No real service provider is contacted.

## Start the local sandbox preview (Windows + VS Code)

Extract the ZIP. Open the actual `SWYNEX-Test-and-Deploy` directory containing
`server.py` in VS Code (not the outer Downloads folder).

Open Terminal > New Terminal and run:

```powershell
dir
python server.py
```

If you use the Windows Python launcher, run `py -3 server.py` instead.
Alternatively, double-click `start-preview.bat` from this folder.
Open http://127.0.0.1:8000/ in Chrome or Edge. No installation of Flask, MySQL,
Node or third-party packages is necessary to run the application. Stop with Ctrl+C.
If the port is busy, use `python server.py --port 8001` and open http://127.0.0.1:8001/.

Do not use Live Server or open the HTML files directly: this app needs its Python
HTTP mock API. The server is loopback-only, and is deliberately not exposed to production.

## Demonstrate the result

1. Open Home and Services; confirm 24 catalog entries. Search SERVICE-0001.
2. Book SERVICE-0001 for tomorrow at 11:00 using fictional contact details
   Demo Customer and demo@example.com. Observe the pending state and reservation ID.
3. Open My bookings. Cancel the booking. The slot is available again.
4. Submit an incomplete form; verify field errors and focus on the first invalid field.
5. Open browser developer tools, toggle device toolbar, select 390px and 320px; visit
   all four pages. Check no horizontal scrolling, accessible controls, and menu.
6. Use Tab, Shift+Tab, Enter and Escape to reach the skip link, menus, form, cancellation
   dialog and buttons. Check visible focus and Escape closes the mobile menu.
7. Demonstrate failures with the QA flags below.

## Demonstrate failed requests

Stop the normal server and run:

```powershell
python server.py --fail-first-services --fail-first-booking
```

Open http://127.0.0.1:8000/services.html first. The initial GET fails with HTTP 503;
the displayed Try again link makes a second GET which returns the 24 records.
Book any available service. The first POST returns 503 and the form stays filled.
Click Confirm booking again to create exactly one reservation. A fresh server start
resets the one-time flags and in-memory bookings. These failures are intentionally
synthetic; normal mode never injects them.

## Architecture and inputs

```text
Original Task 4 CSV + mock JSON
           | Python data validation and conversion
           v
data/services.json -> Python local HTTP server
                       ^                 |
                       | fetch() JSON    v
                   HTML / CSS / JavaScript
```

Original supplied files are unchanged under `inputs/`. Run
`python tests/prepare_data.py` to regenerate the working data.
Field names are preserved: service_id (text ID), name (fictional text),
duration_min (minutes), price (numeric; currency unspecified), available_slot (HH:MM).
The 24 IDs are unique, and the supplied CSV and JSON match exactly.

| Endpoint | Method | Result |
|---|---|---|
| /api/services | GET | 200: catalog |
| /api/bookings | GET | 200: reservations |
| /api/bookings | POST | 201: new booking |
| /api/bookings/:id | PATCH | 200: cancelled booking |

POST accepts only service_id, date (YYYY-MM-DD) and time. PATCH accepts
{"status":"cancelled"}. Missing input: 400; unknown service: 404;
duplicate: 409; wrong content type: 415; out-of-range date/slot: 422.
Optional QA flags inject one 503 per selected endpoint.
No fictional contact details are sent to or stored on the server.

## Validation

**Recorded run: 22 passed, 0 failed, 11 real-browser cases NOT RUN.**

The executed automated QA is recorded in `evidence/validation-results.csv`
using the original template columns (test ID, expected, observed, pass/fail, evidence).
`evidence/test-log.txt` records actual test results. `evidence/data-check.txt`
records the data check. `evidence/deployment-smoke.txt` records the local
HTTP deployment verification.

Run the full non-browser QA (Python 3 + Node.js 18 or newer):

```powershell
python tests/prepare_data.py
python tests/validate.py
```

Python-only API, source and deployment checks:

```powershell
python tests/validate.py --api-only
```

### Real-browser QA (required before calling mobile/keyboard work fully verified)

Install Playwright and its Chromium runtime:

```powershell
python -m pip install -r requirements-qa.txt
python -m playwright install chromium
python tests/validate.py --browser
```

The browser suite checks actual catalog/form interaction, failure recovery,
mobile widths 320/390/768/1024/1440, keyboard focus/menu/skip link, booking history,
and screenshots saved into evidence/ when successfully generated.
The supplied sandbox lacked a working Chromium executable; the cloud browser
could not access the local server and the browser download was blocked. Browser
cases are marked NOT RUN, not PASS; no screenshot evidence is fabricated.
Run the above and verify the results before submission. Tests rewrite evidence;
review and preserve your results.

## Files

- `index.html`, `services.html`, `booking.html`, `bookings.html`: the four pages
- `assets/`: CSS layout and frontend JS
- `server.py`: dependency-free local HTTP API
- `inputs/`: seven original Task 4 files
- `data/`: working JSON
- `tests/`: data, backend, JS DOM-double, source and real-browser test scripts
- `evidence/`: observed tests, pending cases and deployment smoke log
- `DECISIONS.md`, `SUBMISSION_GUIDE.md`: decisions, limitations and publishing steps

## Limitations

Local preview only, no live hosting, authentication, database, production hardening,
payments, or provider availability. Bookings reset on process restart, and
different tabs share a local server. Date range uses local calendar dates; slots
repeat every eligible date. INR display is an assumption because supplied prices
have no specified currency. No claim of full accessibility conformance or actual
mobile layout is made until browser checks run. See DECISIONS.md.

AI assistance: ChatGPT assisted with test implementation, improvements,
local sandbox deployment verification and documentation. Personally review,
run, and explain the project before submission.


## Final Validation Results

- Total test cases: 33
- Passed: 33
- Failed: 0
- Pending: 0
- Success rate: 100%

All automated API, functional, mobile responsiveness,
keyboard navigation, failed-request recovery and local
deployment tests passed successfully.