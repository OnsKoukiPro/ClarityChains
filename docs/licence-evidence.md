# Licence evidence review

Imported reports are untrusted data. No provider client, wallet or paid API is needed.

## Frontend

Open Analysis Results, select the bidder, enter the claimed permit (for this fixture,
`DEMO-303`), and choose the synthetic JSON report. Open Generate Report. Both outputs
must show:

> DEMO-303 unverified. Request the permit and check its scope and validity before award.

Local demo imports last until refresh. They do not change scores or recommendations.
For saved analyses, configure `VITE_BACKEND_API_URL` to the backend origin, sign in
through that backend's session authentication, then choose Load latest saved analysis.
Imports against an analysis with an `id` are saved through the authenticated backend.
Failed saves leave the displayed analysis unchanged. Cross-origin deployments need
matching credentialed CORS and CSRF settings on the backend.

Configure `VITE_AGENT_API_URL` to the agent origin for the existing offer upload/chat
interface. Development defaults to `http://localhost:8001`; production has no default
agent. A frontend-only Vercel deploy supports offline imports without an agent.
Neither environment variable contains secrets. Do not expose the existing stateful
agent service publicly without authentication and per-user staging isolation.

## API

`POST /api/analyze` (agent multipart form) accepts an optional `evidence` field,
containing a JSON array. Django's authenticated `POST /api/procurement/analyze/`
accepts the same array as JSON and forwards it:

```json
[{"offer_name":"Offer 1","claimed_permit":"DEMO-303","cn_evidence":{}}]
```

Replace `{}` with the complete report. `offer_name` must identify exactly one staged
offer (`Offer 1`, `Offer 2`, etc.). Unknown or duplicate bindings are rejected before
model calls. The report must contain `qcc_data` and `analysis.decision.status`.
Evidence is attached after commercial scoring and before comparison generation.
Unresolved evidence triggers a deterministic comparison and executive summary, so
model-generated compliance claims cannot overwrite the warning.

`POST /api/review-evidence` is a stateless agent endpoint taking `analysis` (offer
array), `comparison_summary`, and `evidence` (bindings). It makes no model or external
provider calls. Scores remain unchanged. The response includes reviewed `analysis`,
`comparison_summary`, and `executive_summary`.

`POST /api/procurement/evidence/` accepts `analysis_id` plus one binding. It loads
only the authenticated user's completed analysis, reviews through the stateless
endpoint, and persists the reviewed results. No database migration is needed.
`analysis_results` returns the saved evidence. Backend chat with an `analysis_id`
uses that user's stored analysis, not another user's process-global analysis.
When licence evidence is unresolved, chat returns the deterministic warning and
provisional-award notice instead of generating further advice.

Partial records, unknown totals, and `all_contracted_checks_returned: true` never
establish a licence pass or automatic disqualification. Even a matching number stays
unverified until identity, scope and current validity are checked. Human sign-off and
clearing a verification warning are outside this change.

## Offline checks

From the repository root with Python dependencies installed:

```powershell
python -m unittest discover -s agent/tests -v
cd backend
python manage.py test tests --settings=tests.settings
cd ../frontend
npm run test:evidence
npm run build
```

Agent tests use the real policy and HTTP handlers with model factories stubbed.
The orchestration test isolates the real orchestration function from optional model
dependencies and verifies that report prose never reaches a model prompt. Django
tests use an isolated SQLite database and mock the agent HTTP transport. Live Azure
generation and a deployed backend are not covered by these offline checks.

Optional browser smoke test (requires Playwright and a browser):

```powershell
python -m pip install playwright
$env:EVIDENCE_BROWSER_CHANNEL = 'msedge' # installed Edge on Windows
python scripts/test_evidence_browser.py http://localhost:4173
```

Run `npm exec vite preview -- --port 4173` from `frontend` first. The browser test
uses only the synthetic fixture and checks that importing makes no network writes.
