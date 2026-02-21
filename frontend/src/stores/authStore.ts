import { create } from 'zustand'
import api, { setAccessToken } from '@/services/api'

export interface User {
  id: string
  tenant_id: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  role: 'admin' | 'agent' | 'customer' | 'ai_bot'
  is_active: boolean
  last_login: string | null
  created_at: string
}

interface AuthState {
  user: User | null
  accessToken: string | null
  refreshToken: string | null
  isAuthenticated: boolean
  isLoading: boolean
  error: string | null
}

interface AuthActions {
  login: (email: string, password: string, tenantSlug: string) => Promise<void>
  register: (data: RegisterData) => Promise<void>
  logout: () => Promise<void>
  refreshTokens: () => Promise<boolean>
  loadUser: () => Promise<void>
  clearError: () => void
  setUser: (user: User) => void
}

export interface RegisterData {
  email: string
  password: string
  first_name: string
  last_name: string
  tenant_slug: string
}

type AuthStore = AuthState & AuthActions

export const useAuthStore = create<AuthStore>((set, get) => ({
  // State
  user: null,
  accessToken: null,
  refreshToken: null,
  isAuthenticated: false,
  isLoading: false,
  error: null,

  // Actions
  login: async (email, password, tenantSlug) => {
    set({ isLoading: true, error: null })
    try {
      const response = await api.post('/auth/login', { email, password }, {
        headers: { 'X-Tenant-Slug': tenantSlug },
      })
      const { access_token, refresh_token, user } = response.data
      setAccessToken(access_token)
      set({
        user,
        accessToken: access_token,
        refreshToken: refresh_token,
        isAuthenticated: true,
        isLoading: false,
        error: null,
      })
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Login failed'
      set({ isLoading: false, error: message, isAuthenticated: false })
      throw error
    }
  },

  register: async (data) => {
    set({ isLoading: true, error: null })
    try {
      await api.post('/auth/register', data)
      set({ isLoading: false })
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Registration failed'
      set({ isLoading: false, error: message })
      throw error
    }
  },

  logout: async () => {
    const { refreshToken } = get()
    try {
      if (refreshToken) {
        await api.post('/auth/logout', { refresh_token: refreshToken })
      }
    } finally {
      setAccessToken(null)
      set({
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        error: null,
      })
    }
  },

  refreshTokens: async () => {
    const { refreshToken } = get()
    if (!refreshToken) return false
    try {
      const response = await api.post('/auth/refresh', {
        refresh_token: refreshToken,
      })
      const { access_token, refresh_token } = response.data
      setAccessToken(access_token)
      set({
        accessToken: access_token,
        refreshToken: refresh_token,
      })
      return true
    } catch {
      setAccessToken(null)
      set({
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
      })
      return false
    }
  },

  loadUser: async () => {
    const { accessToken, refreshTokens } = get()
    if (!accessToken) {
      // Try silent refresh
      const refreshed = await refreshTokens()
      if (!refreshed) {
        set({ isLoading: false })
        return
      }
    }
    set({ isLoading: true })
    try {
      const response = await api.get('/auth/me')
      set({ user: response.data, isAuthenticated: true, isLoading: false })
    } catch {
      set({ isLoading: false, isAuthenticated: false })
    }
  },

  clearError: () => set({ error: null }),
  setUser: (user) => set({ user }),
}))
