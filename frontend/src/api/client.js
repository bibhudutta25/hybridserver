const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { 'Content-Type': 'application/json', ...options.headers },
  })
  const body = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) throw new Error(body?.detail || `Request failed (${response.status})`)
  return body
}

export const api = {
  health: () => request('/api/health'),
  getConfig: () => request('/api/config'),
  listTargets: () => request('/api/targets'),
  listDeployments: () => request('/api/deployments'),
  getDeployment: (id) => request(`/api/deployments/${encodeURIComponent(id)}`),
  createDeployment: (payload) => request('/api/deployments', { method: 'POST', body: JSON.stringify(payload) }),
  triggerDeployment: (id) => request(`/api/deployments/${encodeURIComponent(id)}/trigger`, { method: 'POST' }),
  listRules: () => request('/api/security/rules'),
  createRule: (payload) => request('/api/security/rules', { method: 'POST', body: JSON.stringify(payload) }),
  updateRule: (id, payload) => request(`/api/security/rules/${encodeURIComponent(id)}`, { method: 'PUT', body: JSON.stringify(payload) }),
  deleteRule: (id) => request(`/api/security/rules/${encodeURIComponent(id)}`, { method: 'DELETE' }),
  applyRule: (id, confirmPublicAccess) => request(`/api/security/rules/${encodeURIComponent(id)}/apply`, {
    method: 'POST', body: JSON.stringify({ confirm_public_access: confirmPublicAccess }),
  }),
}