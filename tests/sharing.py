"""Offline browser check. Pass a directory containing jose.js (browser ESM) and qrcode.min.js."""
import base64
import io
import zxingcpp
from PIL import Image, ImageOps
import json
import sys
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from playwright.sync_api import sync_playwright

assets = Path(sys.argv[1])
app = Path(__file__).resolve().parents[1] / 'index.html'
fixture = """
const secret = {text:{div:'PRIVATE'}, note:[{text:'PRIVATE'}],
  extension:[{valueString:'PRIVATE'}], contained:[{id:'PRIVATE'}],
  subject:{reference:'Patient/PRIVATE',display:'PRIVATE'}, id:'PRIVATE'};
const concept = code => ({coding:[{code,extension:[{valueString:'PRIVATE'}]}]});
function obs(code,value) {
  const unit = code==='8302-2'?'cm':['8480-6','8462-4'].includes(code)?'mmHg':'mg/dL';
  return {...secret,resourceType:'Observation',status:'final',code:concept(code),
    category:[concept('laboratory')],valueQuantity:{value,unit,extension:secret.extension}};
}
const panel = obs('85354-9');
delete panel.valueQuantity;
panel.component=[obs('8480-6',120),obs('8462-4',80),obs('2085-9',999)];
const recent=[obs('8302-2',170),panel,obs('2085-9',45),obs('13457-7',90)];
const nka = {code:{coding:[{system:'http://snomed.info/sct',code:'716186003'}]}};
const allergen = {code:concept('allergen')};
const allergyCases = {
  empty: [], paged: [nka], nka: [nka], conflict: [nka,allergen],
  text: [{code:{text:'No known allergies'}}],
  inactive: [{...nka,clinicalStatus:concept('inactive')}],
  refuted: [{...nka,verificationStatus:concept('refuted')}],
  wrongLabel: [{code:{...nka.code,text:'Peanut allergy'}}],
  mixedStatus: [nka,{...nka,verificationStatus:concept('refuted')}],
  contradictory: [{code:{text:'NKA',coding:[{system:'http://snomed.info/sct',code:'91935009'}]}}],
  missing: [{}], other: [{...nka,patient:{reference:'Patient/other'}}]
};
if (location.hash==='#history') {
  const old = obs('8302-2',165);
  old.effectiveDateTime='2021-01-01';
  recent[0].effectiveDateTime='2024-01-01';
  recent.push(old);
}
const records={
  Observation:[...recent,obs('2345-7',100),
    obs('14646-4',999),obs('22748-8',999),
    {...obs('PRIVATE',999),subject:{reference:'Patient/other'}},
    {...obs('PRIVATE',999),subject:{reference:'https://other.test/Patient/PRIVATE'}},
    {...obs('PRIVATE',999),status:'entered-in-error'},{...obs('PRIVATE',999),category:[]}],
  Condition:[{code:concept('condition')}],
  AllergyIntolerance:allergyCases[location.hash.slice(1)] || [allergen],
  MedicationRequest:[{status:'active',intent:'order',medicationCodeableConcept:concept('medicine'),
    reasonReference:[{reference:'PRIVATE'}]}],
  Immunization:[{status:'completed',vaccineCode:concept('vaccine')}]
};
window.FHIR={oauth2:{ready:async()=>({
  state:{serverUrl:'https://launch.smarthealthit.org/v/r4/sim/demo/fhir'},
  patient:{id:'PRIVATE',read:async()=>({...secret,name:[{text:'Demo'}],birthDate:'2000-01-01'})},
  request:async(url,opt)=>{
    if(opt) return recent;
    const type=url.split('?')[0];
    return {resourceType:'Bundle',link:location.hash==='#paged'?[{relation:'next'}]:[],entry:records[type].map(item=>({resource:{...secret,resourceType:type,...item}}))};
  }
})}};
"""
mock_upload = """
window.fetch=async(url,options)=>{
  if(url.endsWith('/file')) {
    if(window.failUpload) return {ok:false,status:503};
    window.upload=options.body;
  }
  return {ok:true,json:async()=>({id:'demo',managementToken:'mock'})};
};
"""

def decode(value):
    return base64.urlsafe_b64decode(value + '===')

def verify(expected, name="Demo"):
    page.click('#share')
    page.wait_for_selector('#qr img, #qr canvas', state='attached')
    link = page.input_value('#share-link')
    image = page.eval_on_selector('#qr canvas', 'c=>c.toDataURL()')
    pixels = Image.open(io.BytesIO(base64.b64decode(image.split(',')[1]))).convert('RGB')
    assert zxingcpp.read_barcode(ImageOps.expand(pixels,32,'white')).text == link
    payload = json.loads(decode(link.split('shlink:/')[1]))
    header, _, iv, ciphertext, tag = page.evaluate('window.upload').split('.')
    plain = AESGCM(decode(payload['key'])).decrypt(
        decode(iv), decode(ciphertext) + decode(tag), header.encode())
    assert b'PRIVATE' not in plain and b'"value":999' not in plain
    entries = json.loads(plain)['entry']
    composition, patient, *resources = [e['resource'] for e in entries]
    if '716186003' in expected:
        assert resources[-1]['resourceType'] == 'AllergyIntolerance'
        assert resources[-1]['code']['coding'][0]['system'] == 'http://snomed.info/sct'
        assert composition['section'][-1]['title'] == 'Allergies'
        assert page.locator('#preview h4').last.inner_text() == 'Allergies'
        assert page.locator('#preview h4 + ul').last.inner_text() == 'NKA (No Known Allergies)'
        assert page.inner_text('#preview').count('NKA') == 1
    else:
        assert b'716186003' not in plain and b'NKA' not in plain
    assert composition['subject']['reference'] == entries[1]['fullUrl']
    assert set(patient) == {'resourceType','id','name','birthDate'}
    if '85354-9' in expected:
        bp = resources[expected.index('85354-9')]
        assert [c['valueQuantity']['value'] for c in bp['component']] == [120,80]
    assert patient['name'] == [{'text':name}] and patient['birthDate']=='2000-01-01'
    assert len(resources) == len(expected) == len(composition['section'])
    assert {r.get('subject', r.get('patient'))['reference'] for r in resources} == {entries[1]['fullUrl']}
    assert {ref['reference'] for s in composition['section'] for ref in s['entry']} == {e['fullUrl'] for e in entries[2:]}
    assert [next(r[k] for k in ('code','vaccineCode','medicationCodeableConcept') if k in r)
            ['coding'][0]['code'] for r in resources] == expected
    page.click('#clear-all')
    assert page.is_disabled('#share') and not page.input_value('#share-link')
    assert not page.locator('#qr *').count() and not page.get_attribute('#qr','title')

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path='/usr/bin/chromium')
    page = browser.new_page(viewport={'width':375,'height':800})
    page.set_default_timeout(4000)
    page.on('pageerror', lambda error: print(error))
    def route(request):
        url = request.request.url
        if url in ['https://example.test/'+file for file in ('passport.js','passport.css','sandbox.js')]:
            return request.fulfill(path=app.parent / url.split('/')[-1])
        if url in ('https://example.test/', 'https://example.test/?demo=morgan'):
            return request.fulfill(path=app)
        if 'qrcode.min.js' in url or 'jose@' in url:
            return request.fulfill(path=assets / ('jose.js' if 'jose@' in url else 'qrcode.min.js'),
                                   headers={'Access-Control-Allow-Origin':'*'},content_type='application/javascript')
        request.abort()
    page.route('**/*', route)
    page.add_init_script(fixture + mock_upload)
    page.goto('https://example.test/')
    page.wait_for_selector('#options input')
    assert page.get_by_text('Synthetic demo only.').is_visible()
    warning = page.locator('#sharing-warning')
    assert warning.is_visible()
    for phrase in ('synthetic data only', 'Anyone with the link or QR code', 'won’t revoke earlier links'):
        assert phrase in warning.inner_text()
    assert page.is_disabled('#share') and not page.locator('input[value=nka]').count()
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    expected=['8302-2','85354-9','2085-9','13457-7','condition','allergen','medicine','vaccine','2345-7']
    for i, code in enumerate(expected):
        page.locator('input:enabled').nth(i).check()
        verify([code])
    page.click('#select-all')
    verify(expected)
    page.click('#select-all')
    page.click('#share')
    page.wait_for_selector('#qr img', state='attached')
    page.uncheck('input[value=height]')
    assert not page.locator('#qr *').count() and not page.input_value('#share-link')
    def load_case(case):
        page.evaluate('name => location.hash = name', case)
        page.reload()
        page.wait_for_selector('#options input')
        return page.inner_text('#allergies')

    for case in ('empty', 'missing', 'paged', 'inactive', 'refuted', 'other', 'contradictory', 'wrongLabel', 'mixedStatus'):
        assert load_case(case) == 'Allergy status unknown'
        assert not page.locator('input[value=nka]').count()
        assert page.is_disabled('input[value=allergies]')
    assert load_case('conflict') == 'allergen'
    assert not page.locator('input[value=nka]').count()
    page.check('input[value=allergies]')
    verify(['allergen'])
    assert load_case('text') == 'NKA (No Known Allergies)'
    page.check('input[value=nka]')
    page.check('input[value=height]')
    verify(['8302-2','716186003'])
    assert load_case('nka') == 'NKA (No Known Allergies)'
    assert not page.is_checked('input[value=nka]')
    page.check('input[value=height]')
    verify(['8302-2'])
    page.check('input[value=nka]')
    page.evaluate('window.failUpload=true')
    page.click('#share')
    page.wait_for_function("document.querySelector('#share-status').textContent.includes('try again')")
    assert page.is_enabled('#share') and not page.input_value('#share-link')
    assert not page.locator('#qr *').count()
    page.evaluate('window.failUpload=false')
    verify(['716186003'])
    assert page.inner_text('#urgent-allergy') == 'NKA (No Known Allergies)'
    load_case('history')
    assert 'Demo' in page.inner_text('#welcome')
    assert 'Trend unavailable' in page.inner_text('#graph')
    page.select_option('#metric','height')
    assert page.locator('#graph circle').count() == 2
    assert '170' in page.inner_text('#height')
    assert page.evaluate("!sandboxIssuer('https://other.test/fhir')")
    before = page.get_attribute('#theme','aria-pressed')
    page.click('#theme')
    assert page.get_attribute('#theme','aria-pressed') != before
    page.click('#theme')
    page.check('input[value=height]')
    assert '170' in page.inner_text('#preview') and 'medicine' not in page.inner_text('#preview')
    assert page.is_enabled('#print')
    page.evaluate('window.print=()=>window.printed=true')
    page.click('#print')
    assert page.evaluate('window.printed')
    assert not page.input_value('#share-link')
    page.emulate_media(media='print')
    assert page.is_visible('#preview') and not page.is_visible('#summary')
    assert not page.is_visible('#share') and not page.is_visible('#qr')
    page.emulate_media(media='screen')
    page.click('#clear-all')
    assert page.is_disabled('#print') and '170' not in page.inner_text('#preview')
    page.click('nav a[href="#records"]')
    assert page.url.endswith('#records')
    page.set_viewport_size({'width':1280,'height':900})
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    # Simulate a signed-out visitor. Count any attempt to access SMART in local mode.
    page = browser.new_page()
    page.route('**/*', route)
    page.add_init_script(mock_upload)
    page.add_init_script("""
        window.smartCalls = 0;
        window.FHIR = {oauth2:{ready:async()=>{window.smartCalls++; throw Error('Signed out')}}};
    """)
    page.goto('https://example.test/')
    page.wait_for_selector('#try-demo')
    page.evaluate("sessionStorage.setItem('test-marker','keep')")
    page.set_viewport_size({'width':360,'height':800})
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    page.click('#try-demo')
    page.wait_for_selector('input[value=nka]')
    assert page.evaluate('window.smartCalls') == 0
    assert page.inner_text('#welcome') == 'Welcome, Morgan Demo'
    assert page.inner_text('#allergies') == page.inner_text('#urgent-allergy') == 'NKA (No Known Allergies)'
    assert page.locator('#options input:checked').count() == 0
    assert page.is_disabled('#share') and page.is_disabled('#print')
    page.click('#theme')
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    for keys, expected in [(['nka'], ['716186003']), (['height'], ['8302-2']),
                           (['height','nka'], ['8302-2','716186003'])]:
        for key in keys:
            page.check('input[value='+key+']')
        for media in ('print','screen'):
            page.emulate_media(media=media)
            assert page.is_visible('#preview')
            assert page.inner_text('#preview').count('NKA (No Known Allergies)') == int('nka' in keys)
            if media == 'print':
                assert not page.is_visible('#emergency') and not page.is_visible('#summary')
        verify(expected, 'Morgan Demo')
    assert page.evaluate('window.smartCalls') == 0
    page.click('#sign-out')
    page.wait_for_selector('#try-demo')
    assert page.evaluate("sessionStorage.getItem('test-marker')") == 'keep'
    assert page.is_hidden('#record')
    print('Passed synthetic portal, sharing and Morgan Demo checks')
