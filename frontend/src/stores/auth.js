import { computed, reactive } from 'vue'

import { authApi } from '@/api'

const TOKEN_KEY = 'rv_token'
const USER_KEY = 'rv_user'

function readStoredUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY) || 'null')
  } catch {
    return null
  }
}

export const authState = reactive({
  token: localStorage.getItem(TOKEN_KEY) || '',
  user: readStoredUser(),
})

export function useAuth() {
  const isAuthenticated = computed(() => Boolean(authState.token))
  const isAdmin = computed(() => authState.user?.role === 'admin')

  function setSession(payload) {
    authState.token = payload.access_token
    authState.user = payload.user
    localStorage.setItem(TOKEN_KEY, payload.access_token)
    localStorage.setItem(USER_KEY, JSON.stringify(payload.user))
  }

  function clearSession() {
    authState.token = ''
    authState.user = null
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
  }

  async function login(form) {
    const { data } = await authApi.login(form)
    setSession(data)
    return data.user
  }

  async function register(form) {
    const { data } = await authApi.register(form)
    setSession(data)
    return data.user
  }

  async function fetchMe() {
    if (!authState.token) {
      return null
    }
    try {
      const { data } = await authApi.me()
      authState.user = data
      localStorage.setItem(USER_KEY, JSON.stringify(data))
      return data
    } catch {
      clearSession()
      return null
    }
  }

  return {
    state: authState,
    isAuthenticated,
    isAdmin,
    setSession,
    clearSession,
    login,
    register,
    fetchMe,
  }
}

