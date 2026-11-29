const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1'

async function request(path, body, token) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (response.status === 204) return null
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = result.detail
    const message = Array.isArray(detail)
      ? detail.map((issue) => issue.msg).join(' ')
      : detail || 'Request failed. Please try again.'
    throw new Error(message)
  }
  return result
}

async function get(path) {
  const response = await fetch(`${API_BASE}${path}`)
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.detail || 'Could not load this information.')
  return result
}

async function getAuthenticated(path, token) {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(result.detail || 'Could not load this information.')
  return result
}

export const authApi = {
  getProgrammes: () => get('/programmes'),
  getDepartments: () => get('/departments'),
  register: (body) => request('/auth/register', body),
  verifyEmail: (body) => request('/auth/verify-email', body),
  resendEmailOtp: (body) => request('/auth/resend-email-otp', body),
  login: (body) => request('/auth/login', body),
  logout: (token) => request('/auth/logout', undefined, token),
  forgotPassword: (body) => request('/auth/forgot-password', body),
  resetPassword: (body) => request('/auth/reset-password', body),
  getDashboardData: async (token) => {
    const paths = {
      announcements: '/announcements?limit=6',
      courses: '/courses?limit=6',
      documents: '/documents?limit=6',
      appointments: '/appointments?limit=6',
      notifications: '/notifications?limit=6',
    }
    const entries = Object.entries(paths)
    const results = await Promise.allSettled(entries.map(([key, path]) =>
      getAuthenticated(path, token).then((value) => [key, value]),
    ))
    return Object.fromEntries(results.map((result, index) =>
      result.status === 'fulfilled'
        ? result.value
        : [entries[index][0], { error: result.reason.message }],
    ))
  },
  askAssistant: (body, token) => request('/chatbot/ask', body, token),
  markNotificationRead: (id, token) => request(`/notifications/${id}/read`, undefined, token),
}
