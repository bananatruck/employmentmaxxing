/** Every call the page makes. All of them go to the server on this computer. */
async function call(path, method = 'GET', body) {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body && JSON.stringify(body),
  });
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(typeof answer.detail === 'string' ? answer.detail : `The server answered ${response.status}.`);
  return answer;
}

export const API = {
  jobs: (params) => call(`/jobs?${new URLSearchParams(Object.entries(params).filter(([, value]) => value !== '' && value != null))}`),
  job: (id) => call(`/jobs/${encodeURIComponent(id)}`),
  profile: () => call('/profile'),
  skills: () => call('/profile/skills'),
  saveProfile: (profile) => call('/profile', 'POST', profile),
  applications: () => call('/applications'),
  track: (jobId) => call('/applications', 'POST', { job_id: jobId }),
  move: (id, status) => call(`/applications/${id}`, 'PATCH', { status }),
  untrack: (id) => call(`/applications/${id}`, 'DELETE'),
  numbers: () => call('/analytics'),
  status: () => call('/scrape/status'),
  update: () => call('/scrape/trigger', 'POST'),
};
