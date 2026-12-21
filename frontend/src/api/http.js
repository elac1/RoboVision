import axios from 'axios'

const http = axios.create({
  baseURL: '/api',
  timeout: 600000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('rv_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status
    const url = String(error.config?.url || '')
    const isCredentialRequest =
      url.includes('/auth/login') ||
      url.includes('/auth/register') ||
      url.includes('/auth/refresh')
    if (status === 401 && !isCredentialRequest) {
      localStorage.removeItem('rv_token')
      localStorage.removeItem('rv_user')
      if (!window.location.pathname.startsWith('/login')) {
        window.location.assign(
          `/login?redirect=${encodeURIComponent(
            window.location.pathname + window.location.search,
          )}`,
        )
      }
    }
    return Promise.reject(error)
  },
)

export function getErrorMessage(error, fallback = '操作失败，请稍后重试') {
  const detail = error?.response?.data?.detail
  if (typeof detail === 'string') {
    return detail
  }
  if (Array.isArray(detail)) {
    return detail
      .map((item) => item?.msg || '参数校验失败')
      .join('；')
  }
  if (detail && typeof detail === 'object') {
    return detail.message || JSON.stringify(detail)
  }
  return error?.message || fallback
}

export default http

