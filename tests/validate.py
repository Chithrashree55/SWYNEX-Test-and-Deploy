"""Reproducible API and browser checks. Run from repository root: python tests/validate.py"""
import csv
import json
import subprocess
import sys
import shutil
from pathlib import Path
from datetime import date, timedelta
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
EVIDENCE.mkdir(exist_ok=True)
RESULTS = []
LOG = []

@contextmanager
def server(delay='.7', *flags):
    process = subprocess.Popen([sys.executable, str(ROOT/'server.py'), '--port','0','--delay',delay,*flags],
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    try:
        line = process.stdout.readline().strip()
        assert 'http://127.0.0.1:' in line, line
        yield line.split()[-1]
    finally:
        process.terminate()
        process.wait(timeout=5)

def request(base, method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = Request(base+path, data=body, method=method, headers={'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=5) as r:
            return r.status, json.loads(r.read())
    except HTTPError as e:
        return e.code,json.loads(e.read())

def check(test_id, case, expected, func, extra=''):
    try:
        observed = func()
        record = [test_id, case, expected, observed, 'PASS', 'evidence/test-log.txt#'+test_id+extra]
    except Exception as e:
        record = [test_id, case, expected, f'{type(e).__name__}: {e}', 'FAIL','evidence/test-log.txt#'+test_id]
    RESULTS.append(record)
    LOG.append(f'{test_id} | {record[4]} | {case}\nExpected: {expected}\nObserved: {record[3]}\n')
    print(LOG[-1], flush=True)

def run_api(base):
    day = (date.today()+timedelta(days=1)).isoformat()
    payload = {'service_id':'SERVICE-0001','date':day,'time':'11:00'}
    saved = {}
    def normal():
        status, rows=request(base,'GET','/api/services')
        assert status==200 and rows==json.loads((ROOT/'data/services.json').read_text())
        status, booking=request(base,'POST','/api/bookings',payload)
        assert status==201 and booking['serviceId']==payload['service_id'] and booking['time']=='11:00' and booking['status']=='confirmed'
        assert booking['price']==306 and booking['duration']==84
        saved.update(booking)
        status, rows=request(base,'GET','/api/bookings')
        assert status==200 and rows==[booking]
        return f'GET services 200: 24 exact records; POST 201: {booking["id"]}, confirmed; GET bookings 200: one matching record.'
    check('T01','Normal input','Catalog returns 24 records; valid POST creates confirmed booking; GET lists it.',normal)
    def missing():
        status, body=request(base,'POST','/api/bookings',{})
        assert status==400 and 'required' in body['error']
        assert len(request(base,'GET','/api/bookings')[1])==1
        return f'HTTP {status}: {body["error"]} Booking count unchanged.'
    check('T02','Missing or empty input','POST with empty object rejected with 400; no reservation added.',missing)
    def invalid():
        status, body=request(base,'POST','/api/bookings',{**payload,'time':'12:00'})
        assert status==422 and '11:00' in body['error']
        assert len(request(base,'GET','/api/bookings')[1])==1
        return f'HTTP {status}: {body["error"]} Booking count unchanged.'
    check('T03','Constraint violation','Unavailable slot rejected with HTTP 422; no booking added.',invalid)
    def duplicate():
        status, body=request(base,'POST','/api/bookings',payload)
        assert status==409 and 'already booked' in body['error']
        return f'HTTP {status}: {body["error"]}'
    check('T04','Duplicate booking','Repeated confirmed service/date/time rejected with 409.',duplicate)
    def cancel():
        status, body=request(base,'PATCH','/api/bookings/'+saved['id'],{'status':'cancelled'})
        assert status==200 and body['status']=='cancelled'
        status,new=request(base,'POST','/api/bookings',payload)
        assert status==201 and new['id']!=saved['id']
        return 'PATCH 200: cancelled; same date and slot rebooked with POST 201 and new ID.'
    check('T05','Cancel and rebook','Cancellation changes status; released slot can be booked again.',cancel)
    def date_range():
        status,body=request(base,'POST','/api/bookings',{**payload,'date':(date.today()-timedelta(days=1)).isoformat()})
        assert status==422
        return f'HTTP {status}: {body["error"]}'
    check('T06','Past date','Past calendar date rejected with 422.',date_range)
    def privacy():
        status,body=request(base,'POST','/api/bookings',{**payload,'email':'demo@example.com'})
        assert status==400 and 'contact' in body['error']
        assert all('email' not in b and 'customer_name' not in b for b in request(base,'GET','/api/bookings')[1])
        return 'HTTP 400 for extra contact field; GET response contains no email or customer name.'
    check('T07','Contact data minimization','API rejects contact fields; booking list contains no contact details.',privacy)

def run_browser(base):
    from playwright.sync_api import sync_playwright, expect
    import shutil
    with sync_playwright() as p:
        opts={'headless':True}
        if shutil.which('chromium') and Path('/usr/lib/chromium/chromium').is_file():
            opts.update(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        browser=p.chromium.launch(**opts)
        ctx=browser.new_context(viewport={'width':1440,'height':900})
        page=ctx.new_page()
        day=(date.today()+timedelta(days=1)).isoformat()
        def screenshot(name): page.screenshot(path=str(EVIDENCE/name),full_page=False,animations='disabled')
        def catalog():
            page.goto(base+'/services.html',wait_until='domcontentloaded')
            expect(page.get_by_text('Loading services from mock API…')).to_be_visible()
            screenshot('01-catalog-loading.png')
            expect(page.locator('.service-card')).to_have_count(24)
            expect(page.locator('#result-count')).to_have_text('24 services found')
            page.locator('#service-search').fill('SERVICE-0001')
            expect(page.locator('.service-card')).to_have_count(1)
            page.locator('#service-search').fill('')
            expect(page.locator('.service-card')).to_have_count(24)
            screenshot('02-catalog-loaded.png')
            return 'Visible catalog loading message, then 24 service cards; search narrows to one and clears to 24.'
        check('B08','Browser catalog loading and search','Loading appears before GET completes; 24 cards and functioning search.',catalog,'; 01-catalog-loading.png; 02-catalog-loaded.png')
        def booking_open():
            page.goto(base+'/booking.html?service=SERVICE-0001',wait_until='domcontentloaded')
            expect(page.locator('#confirm-button')).to_be_disabled()
            expect(page.locator('#service-select')).to_have_value('SERVICE-0001')
            expect(page.locator('#confirm-button')).to_be_enabled()
        def fill_form():
            page.locator('#booking-date').fill(day)
            page.locator('#booking-time').select_option('11:00')
            page.locator('#customer-name').fill('Demo Customer')
            page.locator('#customer-email').fill('demo@example.com')
        # Verify client-side invalid form without fabricating a timeout success.
        def empty_simple():
            booking_open()
            posts=[]
            def listener(req):
                if req.method=='POST': posts.append(req.url)
            page.on('request',listener)
            try:
                page.locator('#confirm-button').click()
                expect(page.locator('#date-error')).to_contain_text('Choose an appointment date')
                expect(page.locator('#email-error')).to_contain_text('Enter a fictional email')
                expect(page.locator('#success-panel')).to_be_hidden()
                screenshot('03-validation-error.png')
                assert not posts
            finally: page.remove_listener('request',listener)
            return 'Required field messages visible; confirmation stays hidden; no POST sent.'
        check('B09','Browser required field validation','Missing date/time/contact fields show corrective errors and no POST.',empty_simple,'; 03-validation-error.png')
        def book():
            fill_form()
            screenshot('04-booking-form.png')
            with page.expect_response(lambda r:r.url.endswith('/api/bookings') and r.request.method=='POST') as response:
                page.locator('#confirm-button').click()
                expect(page.locator('#confirm-button')).to_be_disabled()
                expect(page.locator('#api-status')).to_have_text('Sending booking to mock API…')
                screenshot('05-booking-loading.png')
            result=response.value
            assert result.status==201 and result.request.post_data_json=={'service_id':'SERVICE-0001','date':day,'time':'11:00'}
            expect(page.locator('#success-panel')).to_be_visible()
            expect(page.locator('#success-message')).to_contain_text(result.json()['id'])
            screenshot('06-booking-confirmed.png')
            return f'POST 201, request includes exactly ID/date/time (no contacts); disabled confirming button and loading text observed; confirmation shows {result.json()["id"]}.'
        check('B10','Browser booking request and loading','Real POST with only ID/date/time; loading/disabled state; success panel with returned ID.',book,'; 04-booking-form.png; 05-booking-loading.png; 06-booking-confirmed.png')
        def conflict():
            booking_open(); fill_form()
            with page.expect_response(lambda r:r.url.endswith('/api/bookings') and r.request.method=='POST') as response:
                page.locator('#confirm-button').click()
            assert response.value.status==409
            expect(page.locator('#form-message')).to_contain_text('already booked')
            expect(page.locator('#confirm-button')).to_be_enabled()
            screenshot('07-duplicate-error.png')
            return 'POST 409; corrective server error displayed; confirm button re-enabled.'
        check('B11','Browser API rejection','Duplicate booking receives 409 and displays actionable error.',conflict,'; 07-duplicate-error.png')
        def network():
            page.goto(base+'/booking.html?service=SERVICE-0002',wait_until='domcontentloaded')
            expect(page.locator('#service-select')).to_have_value('SERVICE-0002')
            fill_form()
            page.route('**/api/bookings',lambda route:route.abort() if route.request.method=='POST' else route.continue_())
            page.locator('#confirm-button').click()
            expect(page.locator('#form-message')).to_contain_text('Unable to reach the mock API')
            expect(page.locator('#confirm-button')).to_be_enabled()
            screenshot('08-network-error.png')
            page.unroute('**/api/bookings')
            return 'Browser intentionally aborted POST to simulate network failure; error shown, form retained and button re-enabled.'
        check('B12','Browser network failure','Aborted POST leaves form usable with API error feedback.',network,'; 08-network-error.png')
        def history():
            page.goto(base+'/bookings.html',wait_until='domcontentloaded')
            expect(page.locator('#booking-list')).to_contain_text('Loading bookings from mock API')
            expect(page.locator('.booking-card')).to_have_count(1)
            expect(page.locator('.booking-card')).to_contain_text('Confirmed')
            screenshot('09-booking-history.png')
            page.get_by_role('button',name='Cancel booking HE-',exact=False).click()
            with page.expect_response(lambda r:r.request.method=='PATCH' and '/api/bookings/' in r.url) as response:
                page.locator('#confirm-cancel').click()
                expect(page.locator('#confirm-cancel')).to_have_text('Cancelling…')
            assert response.value.status==200
            expect(page.locator('.booking-card')).to_contain_text('Cancelled')
            screenshot('10-cancelled.png')
            return 'GET list displays confirmed record; PATCH 200, cancelling state, then refreshed list shows Cancelled.'
        check('B13','Browser history and cancellation','GET history, PATCH cancellation and updated status.',history,'; 09-booking-history.png; 10-cancelled.png')
        def mobile():
            page.set_viewport_size({'width':390,'height':844})
            page.goto(base+'/booking.html?service=SERVICE-0001',wait_until='domcontentloaded')
            expect(page.locator('#confirm-button')).to_be_enabled()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            screenshot('11-mobile-booking.png')
            page.locator('#menu-toggle').click()
            expect(page.locator('#main-nav')).to_be_visible()
            page.get_by_role('link',name='Services',exact=True).click()
            expect(page.locator('.service-card')).to_have_count(24)
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            return '390 px booking and catalog: no horizontal overflow; menu navigation works; 24 services fetched.'
        check('B14','Mobile layout','At 390px, booking and catalog fit the viewport and menu works.',mobile,'; 11-mobile-booking.png')
        def get_failure():
            page.route('**/api/services',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"Simulated unavailable"}'))
            page.goto(base+'/services.html',wait_until='domcontentloaded')
            expect(page.get_by_text('Catalog unavailable')).to_be_visible()
            page.unroute('**/api/services')
            page.get_by_role('link',name='Try again').click()
            expect(page.locator('.service-card')).to_have_count(24)
            return 'Injected GET 503 displays catalog error; refresh after clearing injected failure recovers 24 cards.'
        check('B15','Catalog API failure and recovery','GET 503 shows error; retry via refresh recovers.',get_failure)
        def keyboard():
            page.set_viewport_size({'width':390,'height':844})
            page.goto(base+'/index.html',wait_until='domcontentloaded')
            page.keyboard.press('Tab')
            expect(page.get_by_role('link',name='Skip to main content')).to_be_focused()
            page.keyboard.press('Enter')
            expect(page.locator('#main-content')).to_be_focused()
            page.reload()
            page.keyboard.press('Tab')
            page.keyboard.press('Tab')
            page.keyboard.press('Tab')
            expect(page.locator('#menu-toggle')).to_be_focused()
            page.keyboard.press('Enter')
            expect(page.locator('#menu-toggle')).to_have_attribute('aria-expanded','true')
            page.keyboard.press('Tab')
            expect(page.get_by_role('link',name='Home',exact=True)).to_be_focused()
            page.keyboard.press('Escape')
            expect(page.locator('#menu-toggle')).to_be_focused()
            expect(page.locator('#main-nav')).to_be_hidden()
            screenshot('12-keyboard-focus.png')
            return 'Tab reached skip link, Enter focused main, menu opened with Enter, Escape closed and restored focus.'
        check('B16','Real-browser keyboard navigation','Keyboard-only skip, mobile navigation and focus restoration.',keyboard,'; 12-keyboard-focus.png')
        def responsive_all():
            for width in (320,390,768,1024,1440):
                page.set_viewport_size({'width':width,'height':900})
                for path in ('index.html','services.html','booking.html','bookings.html'):
                    page.goto(base+'/'+path)
                    expect(page.locator('#main-content')).to_be_visible()
                    page.wait_for_function('!document.querySelector(".loading")')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), f'{path} overflow at {width}'
            page.set_viewport_size({'width':390,'height':844})
            page.goto(base+'/index.html')
            screenshot('13-mobile-home.png')
            return 'All four pages fit 320, 390, 768, 1024 and 1440px viewports.'
        check('B17','Real-browser responsive widths','No horizontal page overflow at 5 widths on all 4 pages.',responsive_all,'; 13-mobile-home.png')
        def retry_post():
            page.goto(base+'/booking.html?service=SERVICE-0002')
            expect(page.locator('#confirm-button')).to_be_enabled();fill_form()
            page.route('**/api/bookings',lambda route:route.abort() if route.request.method=='POST' else route.continue_())
            page.locator('#confirm-button').click()
            expect(page.locator('#form-message')).to_contain_text('Unable to reach')
            expect(page.locator('#customer-name')).to_have_value('Demo Customer')
            page.unroute('**/api/bookings')
            page.locator('#confirm-button').click()
            expect(page.locator('#success-panel')).to_be_visible()
            return 'Network fault retained form; retry succeeded without re-entry.'
        check('B18','Real-browser failed-request recovery','Failed POST then retry succeeds.',retry_post)
        browser.close()

def failure_demo(base):
    day=(date.today()+timedelta(days=1)).isoformat()
    payload={'service_id':'SERVICE-0002','date':day,'time':'11:00'}
    def catalog():
        a,b=request(base,'GET','/api/services')
        c,d=request(base,'GET','/api/services')
        assert a==503 and 'Try again' in b['error'] and c==200 and len(d)==24
        return 'GET 503 with retry guidance; second GET 200 with 24 records.'
    check('T18','Actual HTTP catalog fault and recovery','First GET 503, retry 200 and all 24 services.',catalog)
    def booking():
        a,b=request(base,'POST','/api/bookings',payload)
        assert a==503 and request(base,'GET','/api/bookings')[1]==[]
        c,d=request(base,'POST','/api/bookings',payload)
        assert c==201 and d['status']=='confirmed' and len(request(base,'GET','/api/bookings')[1])==1
        return f'First POST HTTP 503, zero bookings; retry HTTP 201, exactly one confirmed ({d["id"]}).'
    check('T19','Actual HTTP booking fault and recovery','Failed POST creates nothing; retry succeeds once.',booking)

def static_check():
    from html.parser import HTMLParser
    class Markup(HTMLParser):
        def __init__(self):
            super().__init__();self.tags=[]
        def handle_starttag(self,tag,attrs):self.tags.append((tag,dict(attrs)))
    def semantics():
        for file in ROOT.glob('*.html'):
            m=Markup();m.feed(file.read_text())
            ids=[a['id'] for _,a in m.tags if 'id' in a]
            assert len(ids)==len(set(ids))
            assert any(t=='meta' and a.get('name')=='viewport' for t,a in m.tags)
            assert any(t=='main' and a.get('id')=='main-content' and a.get('tabindex')=='-1' for t,a in m.tags)
            assert any(t=='a' and a.get('href')=='#main-content' for t,a in m.tags)
            assert all(a['for'] in ids for t,a in m.tags if t=='label' and 'for' in a)
            assert all(int(a['tabindex'])<=0 for _,a in m.tags if 'tabindex' in a)
        return '4 pages: viewport meta, unique IDs, main focus target, skip link, valid label references, no positive tabindex.'
    check('T20','Static responsive and keyboard markup','All pages have viewport, accessible labels, focusable main and skip link.',semantics)
    def styles():
        css=(ROOT/'assets/styles.css').read_text()
        assert '@media(max-width:650px)' in css and '@media(max-width:820px)' in css
        assert '.service-grid,.how{grid-template-columns:1fr' in css
        assert '.booking-layout{grid-template-columns:1fr' in css
        assert ':focus-visible' in css and 'prefers-reduced-motion' in css
        return 'Mobile grid/form collapse, tablet menu breakpoint, focus styling and reduced-motion rules present. Source check only.'
    check('T21','Static mobile CSS and keyboard focus rules','Responsive and focus styles exist; real rendering requires browser.',styles)

def deployment_smoke(base):
    def smoke():
        paths=['/','/index.html','/services.html','/booking.html','/bookings.html','/assets/styles.css','/assets/app.js']
        lines=[]
        for path in paths:
            with urlopen(base+path,timeout=5) as response:
                assert response.status==200 and response.read()
                lines.append(f'GET {path}: {response.status} ({response.headers.get_content_type()})')
        assert request(base,'GET','/api/services')[0]==200
        lines.append('GET /api/services: 200; 24 rows')
        assert len(request(base,'GET','/api/services')[1])==24
        try:urlopen(base+'/server.py')
        except HTTPError as e:assert e.code==404;lines.append('GET /server.py: 404 (not served)')
        else:raise AssertionError('Source exposed')
        (EVIDENCE/'deployment-smoke.txt').write_text('Local sandbox preview: '+base+'\n'+'\n'.join(lines)+'\n')
        return '; '.join(lines)
    check('T22','Local sandbox deployment smoke','All pages/assets 200, catalog 200, server source blocked.',smoke)

if __name__=='__main__':
    with server('.02') as base:
        run_api(base)
    if '--api-only' not in sys.argv:
        with server('.25') as base:
            node_result = EVIDENCE/'node-results.json'
            if node_result.exists(): node_result.unlink()
            subprocess.run(['node',str(ROOT/'tests/validate-node.cjs'),base])
            if not node_result.exists(): raise RuntimeError('Node frontend test did not generate results')
            for record in json.loads(node_result.read_text()):
                RESULTS.append(record)
                LOG.append(f'{record[0]} | {record[4]} | {record[1]}\nExpected: {record[2]}\nObserved: {record[3]}\n')
            node_result.unlink()
    with server('.02','--fail-first-services','--fail-first-booking') as base:
        failure_demo(base)
    static_check()
    browser_failed = False
    browser_reason='Not requested; run with --browser after installing Playwright and Chromium.'
    if '--browser' in sys.argv:
        try:
            with server('1.2') as base:
                run_browser(base)
            browser_reason='Browser suite executed; inspect individual results.'
        except Exception as exc:
            browser_failed=True
            browser_reason=str(exc).splitlines()[0]
            print('Browser suite unavailable:',browser_reason,file=sys.stderr)
    browser_cases={'B08':'Catalog loading and search','B09':'Required field validation','B10':'Book and confirm','B11':'Duplicate conflict','B12':'Network failure','B13':'History/cancellation','B14':'390px mobile layout','B15':'GET failure/recovery','B16':'Keyboard navigation','B17':'Responsive viewport overflow','B18':'POST retry'}
    for test_id,name in browser_cases.items():
        if not any(r[0]==test_id for r in RESULTS):
            RESULTS.append([test_id,'Browser: '+name,'Run real Chromium interaction per test function.',browser_reason,'NOT RUN','evidence/browser-status.txt'])
    (EVIDENCE/'browser-status.txt').write_text(browser_reason+'\nBrowser runtime and layout tests are distinct from Node DOM-double/static source tests.\n',encoding='utf-8')
    with server('.02') as base:
        deployment_smoke(base)
    with (EVIDENCE/'validation-results.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.writer(f);writer.writerow(['test_id','test_case','expected','observed','pass_fail','evidence']);writer.writerows(RESULTS)
    (EVIDENCE/'test-log.txt').write_text('\n'.join(LOG),encoding='utf-8')
    print(f'{sum(r[4]=="PASS" for r in RESULTS)} passed; {sum(r[4]=="FAIL" for r in RESULTS)} failed; {sum(r[4]=="NOT RUN" for r in RESULTS)} not run.')
    sys.exit(1 if browser_failed or any(r[4]=='FAIL' for r in RESULTS) else 0)
