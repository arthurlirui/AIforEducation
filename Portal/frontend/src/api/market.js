/** Fetch client for Artilus market & remix studio APIs (Bearer token in localStorage). */
const TOKEN_KEY = 'artilus-market-token'

export function getToken() {
  try { return localStorage.getItem(TOKEN_KEY) || '' } catch { return '' }
}
export function setToken(token) {
  try { token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY) } catch { /* storage unavailable */ }
}

function errorDetail(data, status) {
  if (data && typeof data.detail === 'string') return data.detail
  if (data && Array.isArray(data.detail)) {
    const first = data.detail[0]
    if (first?.msg) return String(first.msg)
  }
  return `请求失败（HTTP ${status}）`
}

async function request(path, { method = 'GET', body, auth = true } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth) {
    const token = getToken()
    if (token) headers.Authorization = `Bearer ${token}`
  }
  let response
  try {
    response = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch {
    throw new Error('无法连接 Artilus 服务，请确认后端正在运行。')
  }
  let data = null
  const contentType = response.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    data = await response.json().catch(() => null)
  }
  if (!response.ok) throw new Error(errorDetail(data, response.status))
  return data
}

export const slots = () => request('/api/market/slots', { auth: false })
export const gallery = () => request('/api/market/gallery', { auth: false })
export const register = payload => request('/api/market/auth/register', { method: 'POST', body: payload, auth: false })
export const login = payload => request('/api/market/auth/login', { method: 'POST', body: payload, auth: false })
export const me = () => request('/api/market/me')

export const createInstallation = payload => request('/api/market/installations', { method: 'POST', body: payload })
export const payRent = orderId => request(`/api/market/rent-orders/${orderId}/pay`, { method: 'POST' })
export const withdrawInstallation = id => request(`/api/market/installations/${id}/withdraw`, { method: 'POST' })
export const myInstallations = () => request('/api/market/me/installations')

export const createOrder = payload => request('/api/market/orders', { method: 'POST', body: payload })
export const payOrder = id => request(`/api/market/orders/${id}/pay`, { method: 'POST' })
export const shipOrder = (id, payload) => request(`/api/market/orders/${id}/ship`, { method: 'POST', body: payload })
export const deliverOrder = id => request(`/api/market/orders/${id}/deliver`, { method: 'POST' })
export const cancelOrder = id => request(`/api/market/orders/${id}/cancel`, { method: 'POST' })
export const myOrders = () => request('/api/market/me/orders')

export const createDerivative = payload => request('/api/market/derivatives', { method: 'POST', body: payload })
export const listDerivatives = () => request('/api/market/derivatives', { auth: false })
export const addPublication = (id, payload) => request(`/api/market/derivatives/${id}/publications`, { method: 'POST', body: payload, auth: false })

export const scanExhibits = () => request('/api/artilus/scan-exhibits', { auth: false })
