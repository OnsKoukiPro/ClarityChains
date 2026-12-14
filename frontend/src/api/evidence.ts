const environment = (import.meta as any).env;
export const agentBase = (environment.VITE_AGENT_API_URL || (environment.DEV ? 'http://localhost:8001' : '')).replace(/\/$/, '');
export const backendBase = (environment.VITE_BACKEND_API_URL || '').replace(/\/$/, '');

export function agentUrl(path: string) {
  if (!agentBase) throw new Error('Agent service is not configured. Offline evidence review remains available in Analysis Results.');
  return `${agentBase}${path}`;
}

async function backendRequest(path: string, body?: any) {
  if (!backendBase) throw new Error('Backend service is not configured.');
  const csrf = typeof document === 'undefined' ? '' : document.cookie.split('; ').find(value => value.startsWith('csrftoken='))?.slice(10);
  const response = await fetch(`${backendBase}/api/procurement/${path}/`, {
    method: body ? 'POST' : 'GET',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(csrf ? { 'X-CSRFToken': decodeURIComponent(csrf) } : {}) },
    ...(body ? { body: JSON.stringify(body) } : {}),
  });
  if (!response.ok) throw new Error(`Backend request failed (${response.status}). Evidence was not saved. Check your sign-in and service connection.`);
  return response.json();
}

export function saveEvidence(analysisId: string, offerName: string, permit: string, report: any) {
  return backendRequest('evidence', { analysis_id: analysisId, offer_name: offerName, claimed_permit: permit, cn_evidence: report });
}

export function chatWithSavedAnalysis(analysisId: string, message: string) {
  return backendRequest('chat', { analysis_id: analysisId, message });
}

export async function latestSavedAnalysis() {
  const response = await backendRequest('analysis_results');
  const records = Array.isArray(response) ? response : response.results;
  const latest = records?.find((record: any) => record.status === 'completed');
  if (!latest) throw new Error('No completed saved analysis found.');
  return latest;
}
