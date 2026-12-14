// Evidence is retained as data. Provider prose never determines the award decision.
export function normalizeAnalysis(data: any) {
  return {
    ...data,
    analysis_data: Array.isArray(data?.analysis_data) ? data.analysis_data : [],
    offers_analyzed: Array.isArray(data?.analysis_data) ? data.analysis_data.length : 0,
  };
}

export function attachEvidence(data: any, index: number, permit: string, report: any) {
  if (!report || !Array.isArray(report.qcc_data) || report.qcc_data.some((source: any) => !source || typeof source !== 'object' || Array.isArray(source)) || typeof report.analysis?.decision?.status !== 'string' || !report.analysis.decision.status) {
    throw new Error('Expected a CN Evidence JSON report with qcc_data and analysis.decision.status.');
  }
  const normalized = normalizeAnalysis(data);
  if (!normalized.analysis_data[index] || !permit.trim() || permit.trim().length > 255) {
    throw new Error('Choose a bidder and enter the claimed permit number.');
  }
  return {
    ...normalized,
    analysis_data: normalized.analysis_data.map((offer: any, i: number) => i === index
      ? { ...offer, claimed_permit: permit.trim(), cn_evidence: report } : offer),
  };
}

export function permitWarnings(offer: any): string[] {
  const report = offer.cn_evidence;
  const permit = typeof offer.claimed_permit === 'string' ? offer.claimed_permit.trim() : '';
  if (!report && !permit) return [];
  const sources = Array.isArray(report?.qcc_data)
    ? report.qcc_data.filter((source: any) => source?.topic === 'licenses') : [];
  const matched = sources.some((source: any) => Array.isArray(source.observations?.records) &&
    source.observations.records.some((record: any) =>
      record && [record['决定文书/许可编号'], record.permit_number, record.license_number].includes(permit)));
  const partial = !sources.length || sources.some((source: any) =>
    source.coverage !== 'complete' || source.primary_gaps_closed !== true || source.vendor_total_claim == null);
  const warnings: string[] = [];
  // A matching record still requires scope, validity and identity verification.
  if (permit) warnings.push(`${permit} unverified. Request the permit and check its scope and validity before award.`);
  else warnings.push('Licence evidence is unresolved. Request the claimed permit and check its scope and validity before award.');
  if (partial || report?.analysis?.decision?.status === 'insufficient_evidence') {
    warnings.push('Licence records are partial or completeness is unestablished. Missing matches do not establish absence. Checks returned does not mean the licence claim passed.');
  }
  if (matched) warnings.push('A matching record was returned; current permission and scope remain unverified.');
  return warnings;
}
