/* Actual app.js, actual HTTP mock server and controlled DOM/event doubles.
   This verifies frontend logic and API integration, not browser layout/painting. */
'use strict';
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm'), assert = require('node:assert/strict');
const root = path.resolve(__dirname,'..'), base = process.argv[2];
if(!base)throw new Error('Pass the isolated server URL');
const source = fs.readFileSync(path.join(root,'assets/app.js'),'utf8');
const rows = JSON.parse(fs.readFileSync(path.join(root,'data/services.json'),'utf8'));
const results = [];
class Node {
 constructor(id='',value=''){this.id=id;this.value=value;this.textContent='';this.children=[];this.dataset={};this.attrs={};this.listeners={};this.disabled=false;this.hidden=false;this.classes=new Set();this.classList={toggle:(name,on)=>on?this.classes.add(name):this.classes.delete(name)};}
 addEventListener(type,cb){(this.listeners[type]??=[]).push(cb);}
 dispatch(type,event={}){return Promise.all((this.listeners[type]||[]).map(cb=>cb({preventDefault(){},...event})));}
 click(){return this.dispatch("click");}
 append(...children){this.children.push(...children);}
 replaceChildren(...children){this.children=children;this.value=children[0]?.value||'';}
 setAttribute(k,v){this.attrs[k]=String(v);}
 getAttribute(k){return this.attrs[k]||null;}
 focus(){this.owner.activeElement=this;}
 showModal(){this.open=true;}
 close(){this.open=false;this.dispatch('close');}
}
function make(page='booking',query='',fail=null){
 const html=fs.readFileSync(path.join(root,page+'.html'),'utf8');
 const ids=Object.fromEntries(Array.from(html.matchAll(/\bid="([^"]+)"/g),m=>[m[1],new Node(m[1])]));
 const doc={body:{dataset:{page:'test'}},activeElement:null,getElementById:id=>ids[id],createElement:()=>new Node(),listeners:{},addEventListener(type,cb){(this.listeners[type]??=[]).push(cb);},dispatch(type,event){return Promise.all((this.listeners[type]||[]).map(cb=>cb(event)));}};
 for(const n of Object.values(ids)) n.owner=doc;
 const pending=[];
 let requests=[];let failUrl=fail;
 if(page==='booking'){
   ids['success-panel'].hidden=true;ids['confirm-button'].disabled=true;ids['service-select'].disabled=true;
   ids['api-status'].textContent='Loading services from mock API…';
 }else if(page==='services') ids['service-grid'].append({textContent:'Loading services from mock API…'});
 const context=vm.createContext({document:doc,location:{search:query},URLSearchParams,Intl,Date,
 Option:function(text,value){const n=new Node('',value);n.textContent=text;return n;},
 fetch:(url,options={})=>{
   requests.push({url,method:options.method||'GET',body:options.body});
   const req=(failUrl===url?Promise.reject(new TypeError('Failed to fetch')):fetch(base+url,options));
   pending.push(req.catch(()=>null)); return req;
 }});
 vm.runInContext(source,context);
 return {ids,doc,context,requests,setup:()=>vm.runInContext(({booking:'setupBooking()',services:'setupCatalog()',index:'setupHome()',bookings:'setupBookings()'})[page],context),pending,restore:()=>{failUrl=null;}};
}
async function set(t,id,value,type='input'){t.ids[id].value=value;await t.ids[id].dispatch(type);}
function date(offset){let d=new Date();d.setDate(d.getDate()+offset);return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-');}
async function fill(t,id='SERVICE-0001',day=date(1)){
 await set(t,'service-select',id,'change');await set(t,'booking-date',day);
 await set(t,'booking-time',rows.find(x=>x.service_id===id).available_slot,'change');
 await set(t,'customer-name','Demo Customer');await set(t,'customer-email','demo@example.com');
}
async function run(id,name,expected,fn){
 let observed,status;
 try{observed=await fn();status='PASS';}catch(e){observed=String(e.stack||e);status='FAIL';}
 results.push([id,name,expected,observed,status,'evidence/test-log.txt#'+id]);
 console.log(id,status,observed);
}
(async()=>{
 let bookingId;
 await run('T08','JS catalog loading and fetch','Initial loading state; real HTTP GET; 24 cards rendered in DOM double.',async()=>{
   const t=make('services');const ready=t.setup();
   assert.equal(t.ids['service-grid'].children[0].textContent,'Loading services from mock API…');
   assert.equal(t.requests[0].url,'/api/services');await ready;
   assert.equal(t.ids['service-grid'].children.length,24);
   assert.equal(t.ids['result-count'].textContent,'24 services found');
   await set(t,'service-search','SERVICE-0001');assert.equal(t.ids['service-grid'].children.length,1);
   return 'Loading placeholder retained during pending GET; after actual GET, 24 cards and search returns one.';
 });
 await run('T09','JS missing input','Five corrective field messages; no POST.',async()=>{
   const t=make();await t.setup();await t.ids['booking-form'].dispatch('submit');
   const errors=['service','date','time','name','email'].map(k=>t.ids[k+'-error'].textContent);
   assert(errors.every(Boolean));assert.equal(t.doc.activeElement.id,'service-select');
   assert(!t.requests.some(r=>r.method==='POST'));assert(t.ids['success-panel'].hidden);
   return errors.join(' | ')+'; POST not sent.';
 });
 await run('T10','JS API submission and loading','Actual POST with only service_id/date/time; disabled controls; confirmation from response.',async()=>{
   const t=make('booking','?service=SERVICE-0001');const setup=t.setup();assert(t.ids['confirm-button'].disabled);assert.match(t.ids['api-status'].textContent,/Loading/);await setup;
   await fill(t);
   const saving=t.ids['booking-form'].dispatch('submit');
   assert(t.ids['confirm-button'].disabled);assert.equal(t.ids['confirm-button'].textContent,'Confirming…');assert.match(t.ids['api-status'].textContent,/Sending booking/);
   const payload=JSON.parse(t.requests.find(r=>r.method==='POST').body);
   assert.deepEqual(payload,{service_id:'SERVICE-0001',date:date(1),time:'11:00'});
   await saving;assert(!t.ids['success-panel'].hidden);assert(t.ids['booking-layout'].hidden);
   const bookings=await (await fetch(base+'/api/bookings')).json();
   assert.equal(bookings.length,1);bookingId=bookings[0].id;
   assert.match(t.ids['success-message'].textContent,new RegExp(bookingId));
   return 'Pending state and disabled submit verified; real booking '+bookingId+' confirmed; payload contains only booking fields.';
 });
 await run('T11','JS duplicate API response','Real POST receives 409; error displayed and controls re-enabled.',async()=>{
   const t=make();await t.setup();await fill(t);await t.ids['booking-form'].dispatch('submit');
   assert.match(t.ids['form-message'].textContent,/already booked/);assert(!t.ids['confirm-button'].disabled);assert(t.ids['success-panel'].hidden);
   return t.ids['form-message'].textContent+'; controls re-enabled.';
 });
 await run('T12','JS network failure','Simulated failed POST shows retry guidance with no false confirmation.',async()=>{
   const t=make('booking','','/api/bookings');await t.setup();await fill(t,'SERVICE-0002');await t.ids['booking-form'].dispatch('submit');
   assert.match(t.ids['form-message'].textContent,/Unable to reach the mock API/);assert(!t.ids['confirm-button'].disabled);assert(t.ids['success-panel'].hidden);
   const msg=t.ids['form-message'].textContent;
   assert.equal(t.ids['customer-name'].value,'Demo Customer');
   assert.equal(t.ids['service-select'].value,'SERVICE-0002');
   return msg+' Form data retained; retry is enabled.';
 });
 await run('T13','JS history and cancel','Real GET loads history, PATCH cancels and refreshed GET shows cancelled.',async()=>{
   const t=make('bookings');t.setup();
   const wait=async f=>{for(let i=0;i<60;i++){if(f())return;await new Promise(r=>setTimeout(r,50));}throw Error('Timed out');};
   assert.equal(t.ids['booking-list'].children[0].textContent,'Loading bookings from mock API…');
   await wait(()=>t.ids['booking-list'].children[0]?.children?.length===3);
   const side=t.ids['booking-list'].children[0].children[2];assert.equal(side.children[0].textContent,'Confirmed');
   await side.children[1].dispatch('click');assert(t.ids['cancel-dialog'].open);
   const pending=t.ids['confirm-cancel'].dispatch('click');assert.equal(t.ids['confirm-cancel'].textContent,'Cancelling…');assert(t.ids['confirm-cancel'].disabled);
   await pending;
   assert.equal(t.ids['booking-list'].children[0].children[2].children[0].textContent,'Cancelled');
   assert(t.requests.some(r=>r.method==='PATCH'&&r.url.endsWith(bookingId)));
   return 'History GET: Confirmed; PATCH with pending state; refreshed GET: Cancelled.';
 });
 await run('T14','JS failed catalog','Failed GET prevents booking and gives corrective message.',async()=>{
   const t=make('booking','','/api/services');await t.setup();assert(t.ids['confirm-button'].disabled);assert.match(t.ids['form-message'].textContent,/Unable to load services/);
   return t.ids['form-message'].textContent;
 });
 await run('T15','JS data field mapping','All 24 service selections use exact supplied records and slots.',async()=>{
   const t=make();await t.setup();
   for(const row of rows){
     await set(t,'service-select',row.service_id,'change');
     assert.equal(t.ids['summary-id'].textContent,row.service_id);assert.equal(t.ids['summary-name'].textContent,row.name);
     assert.equal(t.ids['summary-duration'].textContent,row.duration_min+' minutes');
     assert.equal(t.ids['booking-time'].children[1].value,row.available_slot);
     assert.equal(t.ids['summary-price'].textContent,new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(row.price));
   }
   return '24/24 service selections and all five supplied fields matched.';
 });
 await run('T16','Keyboard menu event logic (DOM double)','Menu opens; Escape closes it, updates aria-expanded and restores focus.',async()=>{
   const t=make('index'), menu=t.ids['menu-toggle'], nav=t.ids['main-nav'];
   menu.setAttribute('aria-expanded','false');
   await menu.click();assert.equal(menu.getAttribute('aria-expanded'),'true');assert(nav.classes.has('open'));
   await t.doc.dispatch('keydown',{key:'Escape'});assert.equal(menu.getAttribute('aria-expanded'),'false');assert(!nav.classes.has('open'));assert.equal(t.doc.activeElement,menu);
   return 'Click handler expanded menu; Escape handler removed open state and requested focus on menu. DOM double, not real keyboard navigation.';
 });
 await run('T17','Recover from failed POST (DOM double + real HTTP)','Failed POST leaves data intact, retry creates exactly one booking.',async()=>{
   const t=make('booking','','/api/bookings');await t.setup();await fill(t,'SERVICE-0002');await t.ids['booking-form'].dispatch('submit');
   assert.match(t.ids['form-message'].textContent,/Unable to reach/);assert(t.ids['success-panel'].hidden);assert(!t.ids['confirm-button'].disabled);
   t.restore();await t.ids['booking-form'].dispatch('submit');assert(!t.ids['success-panel'].hidden);
   const list=await (await fetch(base+'/api/bookings')).json();assert.equal(list.filter(b=>b.serviceId==='SERVICE-0002').length,1);
   return 'Injected network failure followed by actual HTTP retry; exactly one confirmed SERVICE-0002 reservation.';
 });
 fs.writeFileSync(path.join(root,'evidence','node-results.json'),JSON.stringify(results,null,2));
 process.exitCode=results.every(r=>r[4]==='PASS')?0:1;
})().catch(e=>{console.error(e);process.exitCode=1;});
