import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { createServer } from 'vite';

const server = await createServer({ optimizeDeps: { noDiscovery: true, include: [] }, server: { middlewareMode: true }, appType: 'custom' });
try {
  const { attachEvidence, permitWarnings } = await server.ssrLoadModule('/src/components/procurement/evidence.ts');
  const { default: Ranking } = await server.ssrLoadModule('/src/components/procurement/AnalysisResults.tsx');
  const { default: Report } = await server.ssrLoadModule('/src/components/procurement/ExecutiveReport.tsx');
  const evidence = JSON.parse(await readFile(new URL('./fixtures/partial-licence.json', import.meta.url), 'utf8'));
  const offer = { supplier_name: 'Synthetic Bidder', offer_name: 'Fictional offer', recommendation: 'Best Offer', total_weighted_score: 95, risk: { summary: 'UNSUPPORTED COMPLIANCE CLAIM', dimension_scores: { 'HSE / Compliance Risk': 1 } } };
  const original = { analysis_data: [offer, { ...offer, supplier_name: 'Other Bidder', recommendation: 'Alternative', risk: {} }] };
  const data = attachEvidence(original, 0, 'DEMO-303', evidence);
  assert.equal(data.analysis_data[0].cn_evidence.qcc_data[0].vendor_total_claim, null);
  assert.equal(data.analysis_data[0].cn_evidence.qcc_data[0].primary_gaps_closed, false);
  assert.equal(data.analysis_data[0].total_weighted_score, 95);
  assert.equal(data.analysis_data[0].recommendation, 'Best Offer');
  assert.equal(original.analysis_data[0].cn_evidence, undefined);
  assert.deepEqual(permitWarnings(data.analysis_data[1]), []);
  const warning = 'DEMO-303 unverified. Request the permit and check its scope and validity before award.';
  for (const Component of [Ranking, Report]) {
    const html = renderToStaticMarkup(React.createElement(Component, { analysisData: data, onNavigate() {} }));
    assert.ok(html.includes(warning));
    assert.ok(html.includes('Synthetic Bidder'));
    assert.ok(!html.includes('full compliance standards'));
    assert.ok(!html.includes('UNSUPPORTED COMPLIANCE CLAIM'));
    assert.ok(html.includes('Unverified') || html.includes('unverified'));
    assert.doesNotThrow(() => renderToStaticMarkup(React.createElement(Component, { analysisData: evidence, onNavigate() {} })));
  }
  const matching = attachEvidence(original, 0, 'DEMO-101', evidence);
  assert.ok(permitWarnings(matching.analysis_data[0]).some(w => w.includes('matching record')));
  assert.ok(permitWarnings(matching.analysis_data[0])[0].includes('unverified'));
  assert.throws(() => attachEvidence(original, 0, 'DEMO-303', {}));
  assert.throws(() => attachEvidence(original, 10, 'DEMO-303', evidence));
  assert.throws(() => attachEvidence(original, 0, '', evidence));
  console.log('PASS: both outputs preserve permit uncertainty; ranking unchanged; evidence isolated; invalid inputs handled.');
} finally {
  await server.close();
}
