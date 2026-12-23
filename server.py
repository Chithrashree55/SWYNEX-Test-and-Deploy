"""Local-only mock HTTP API and static site. Python standard library only."""
import argparse
import json
import re
import threading
import time
import uuid
from datetime import date, timedelta
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
SERVICES = json.loads((ROOT / "data/services.json").read_text(encoding="utf-8"))
BY_ID = {item["service_id"]: item for item in SERVICES}
BOOKINGS = []
LOCK = threading.Lock()
DELAY = 0.7
FAIL_FIRST_SERVICES = False
FAIL_FIRST_BOOKING = False
PAGES = {"/", "/index.html", "/services.html", "/booking.html", "/bookings.html",
         "/assets/styles.css", "/assets/app.js"}

class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message
        super().__init__(message)

def create_booking(data):
    if not isinstance(data, dict):
        raise ApiError(400, "Expected a JSON object.")
    required = ("service_id", "date", "time")
    if any(not isinstance(data.get(key), str) or not data[key].strip() for key in required):
        raise ApiError(400, "Service, date and time are required.")
    if set(data) != set(required):
        raise ApiError(400, "Only service_id, date and time are accepted; do not send contact information.")
    service = BY_ID.get(data["service_id"])
    if not service:
        raise ApiError(404, "Unknown service ID.")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", data["date"]):
        raise ApiError(422, "Date must use YYYY-MM-DD.")
    try:
        requested = date.fromisoformat(data["date"])
    except ValueError:
        raise ApiError(422, "Choose a valid appointment date.")
    if not date.today() <= requested <= date.today() + timedelta(days=90):
        raise ApiError(422, "Choose a date from today through the next 90 days.")
    if data["time"] != service["available_slot"]:
        raise ApiError(422, "Choose the available slot: " + service["available_slot"] + ".")
    with LOCK:
        if any(b["status"] == "confirmed" and (b["serviceId"], b["date"], b["time"]) ==
               (data["service_id"], data["date"], data["time"]) for b in BOOKINGS):
            raise ApiError(409, "This service and time are already booked. Choose another date or cancel the existing booking.")
        record = {"id": "HE-" + uuid.uuid4().hex[:12].upper(), "serviceId": service["service_id"],
                  "serviceName": service["name"], "icon": "✦", "color": "mint",
                  "price": service["price"], "duration": service["duration_min"],
                  "date": data["date"], "time": data["time"], "status": "confirmed"}
        BOOKINGS.insert(0, record)
        return record.copy()

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def json_response(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        try:
            self.wfile.write(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def read_json(self):
        if self.headers.get_content_type() != "application/json":
            raise ApiError(415, "Use application/json.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ApiError(400, "Invalid Content-Length.")
        if not 0 < length <= 4096:
            raise ApiError(400, "Expected a JSON body of at most 4096 bytes.")
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise ApiError(400, "Invalid JSON body.")

    def take_failure(self, kind):
        global FAIL_FIRST_SERVICES, FAIL_FIRST_BOOKING
        with LOCK:
            if kind == "services" and FAIL_FIRST_SERVICES:
                FAIL_FIRST_SERVICES = False
                return True
            if kind == "booking" and FAIL_FIRST_BOOKING:
                FAIL_FIRST_BOOKING = False
                return True
            return False

    def do_GET(self):
        path = urlsplit(self.path).path
        if path.startswith("/api/"):
            time.sleep(DELAY)
            if path == "/api/services":
                if self.take_failure("services"):
                    return self.json_response(503, {"error": "Simulated unavailable. Try again."})
                return self.json_response(200, SERVICES)
            if path == "/api/bookings":
                with LOCK:
                    rows = [b.copy() for b in BOOKINGS]
                return self.json_response(200, rows)
            return self.json_response(404, {"error": "Endpoint not found."})
        if path not in PAGES:
            return self.send_error(404)
        if path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_HEAD(self):
        if urlsplit(self.path).path not in PAGES:
            return self.send_error(404)
        if urlsplit(self.path).path == "/":
            self.path = "/index.html"
        return super().do_HEAD()

    def do_POST(self):
        path = urlsplit(self.path).path
        time.sleep(DELAY)
        try:
            if path != "/api/bookings":
                raise ApiError(404, "Endpoint not found.")
            data = self.read_json()
            if self.take_failure("booking"):
                raise ApiError(503, "Simulated unavailable. Try again.")
            self.json_response(201, create_booking(data))
        except ApiError as exc:
            self.json_response(exc.status, {"error": exc.message})

    def do_PATCH(self):
        path = urlsplit(self.path).path
        time.sleep(DELAY)
        try:
            match = re.fullmatch(r"/api/bookings/(HE-[A-F0-9]{12})", path)
            if not match:
                raise ApiError(404, "Endpoint not found.")
            if self.read_json() != {"status": "cancelled"}:
                raise ApiError(422, "Only cancellation is supported.")
            with LOCK:
                booking = next((b for b in BOOKINGS if b["id"] == match[1]), None)
                if booking is None:
                    raise ApiError(404, "Booking not found.")
                if booking["status"] != "confirmed":
                    raise ApiError(409, "Booking is already cancelled.")
                booking["status"] = "cancelled"
                record = booking.copy()
            self.json_response(200, record)
        except ApiError as exc:
            self.json_response(exc.status, {"error": exc.message})

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--delay", type=float, default=0.7, help="Simulated latency in seconds")
    parser.add_argument("--fail-first-services", action="store_true", help="QA: return HTTP 503 once for catalog")
    parser.add_argument("--fail-first-booking", action="store_true", help="QA: return HTTP 503 once for booking")
    args = parser.parse_args()
    FAIL_FIRST_SERVICES = args.fail_first_services
    FAIL_FIRST_BOOKING = args.fail_first_booking
    if not 0 <= args.delay <= 5:
        parser.error("delay must be between 0 and 5 seconds")
    DELAY = args.delay
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"HomeEase local mock API: http://127.0.0.1:{server.server_port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
