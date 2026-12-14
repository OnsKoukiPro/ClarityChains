import React, { useState } from 'react';
import './EvidenceImport.css';
import { attachEvidence } from './evidence';
import { backendBase, latestSavedAnalysis, saveEvidence } from '../../api/evidence';

export default function EvidenceImport({ analysisData, onChange }: { analysisData: any; onChange: (data: any) => void }) {
  const [bidder, setBidder] = useState(0);
  const [permit, setPermit] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  return <section className="evidence-import" aria-label="Offline licence evidence">
    <h2 className="font-semibold">Offline licence evidence</h2>
    <p className="text-sm">Choose the bidder this report belongs to. {analysisData.id ? 'Evidence is saved to this analysis through your backend.' : 'Evidence stays in this browser session.'} Ranking stays unchanged pending review.</p>
    {backendBase && <button type="button" disabled={busy} className="border rounded px-3 py-1" onClick={async () => {
      setBusy(true);
      try {
        onChange(await latestSavedAnalysis());
        setBidder(0);
        setMessage('Saved analysis loaded.');
      } catch (error) { setMessage(error instanceof Error ? error.message : 'Could not load saved analysis.'); }
      finally { setBusy(false); }
    }}>Load latest saved analysis</button>}
    <div className="evidence-import__fields">
    <label className="evidence-import__field">Bidder <select disabled={busy} value={bidder} onChange={event => setBidder(Number(event.target.value))}>
      {analysisData.analysis_data.map((offer: any, index: number) => <option key={index} value={index}>{offer.supplier_name} — {offer.offer_name}</option>)}
    </select></label>
    <label className="evidence-import__field">Claimed permit <input disabled={busy} placeholder="e.g. DEMO-303" value={permit} onChange={event => setPermit(event.target.value)} /></label>
    <label className="evidence-import__field evidence-import__file">Evidence JSON (max 5 MB) <input title="Selecting a JSON file attaches it to this bidder." disabled={busy} type="file" accept=".json,application/json" onChange={async event => {
      const file = event.target.files?.[0];
      const input = event.target;
      if (!file) return;
      setBusy(true);
      try {
        if (file.size > 5 * 1024 * 1024) throw new Error('Report must be smaller than 5 MB.');
        const report = JSON.parse(await file.text());
        const attached = attachEvidence(analysisData, bidder, permit, report);
        onChange(analysisData.id
          ? await saveEvidence(analysisData.id, analysisData.analysis_data[bidder].offer_name, permit, report)
          : attached);
        setMessage('Evidence attached. Verify company identity before relying on these records.');
      } catch (error) { setMessage(error instanceof Error ? error.message : 'Invalid evidence report.'); }
      input.value = '';
      setBusy(false);
    }} /></label>
    </div>
    <p className="evidence-import__status" role="status">{busy ? 'Processing evidence…' : message}</p>
  </section>;
}
