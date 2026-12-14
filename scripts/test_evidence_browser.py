"""Optional browser smoke test: pip install playwright, then install Chromium.

Usage: python scripts/test_evidence_browser.py http://localhost:4173
Set EVIDENCE_BROWSER_CHANNEL=msedge to use installed Microsoft Edge on Windows.
Only the synthetic fixture is uploaded, directly into the browser's local importer.
"""
import os
import re
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
WARNING = 'DEMO-303 unverified. Request the permit and check its scope and validity before award.'

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(headless=True, channel=os.environ.get('EVIDENCE_BROWSER_CHANNEL') or None, timeout=30000)
    page = browser.new_page(viewport={'width': 1440, 'height': 1000})
    page.set_default_timeout(15000)
    errors = []
    uploads = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('request', lambda request: uploads.append(request.url) if request.method == 'POST' else None)
    page.goto(sys.argv[1] if len(sys.argv) > 1 else 'http://localhost:4173', wait_until='networkidle')
    page.get_by_role('button', name=re.compile(r'^Analysis Results')).click()
    importer = page.get_by_role('region', name='Offline licence evidence')
    importer.get_by_label('Claimed permit').fill('DEMO-303')
    importer.get_by_label('Evidence JSON').set_input_files(ROOT / 'frontend/tests/fixtures/partial-licence.json')
    expect(page.get_by_role('status')).to_contain_text('Evidence attached')
    expect(page.get_by_text(WARNING, exact=True)).to_be_visible()
    page.get_by_role('tab', name='Suppliers', exact=True).click()
    expect(page.get_by_role('region', name='Unresolved licence evidence')).to_contain_text(WARNING)
    page.get_by_role('button', name='Generate Report', exact=True).click()
    expect(page.get_by_role('heading', name='Executive Report', exact=True)).to_be_visible()
    expect(page.get_by_role('alert').filter(has_text='DEMO-303 unverified')).to_be_visible()
    expect(page.get_by_text('Unverified; review required', exact=False)).to_be_visible()
    assert not errors, errors
    assert not uploads, f'Offline import unexpectedly made network writes: {uploads}'
    print('PASS: browser import, ranking, supplier tab and executive report retain warning; no uploads or page errors.')
    browser.close()
