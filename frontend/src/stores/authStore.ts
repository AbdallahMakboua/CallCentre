import { create } from 'zustand'
import api, { setAccessToken, getAccessToken, setRefreshToken, getRefreshToken, setTenantSlug, getTenantSlug } from '@/services/api'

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
  authInitialized: boolean  // Track if initial auth check is complete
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
  authInitialized: false,  // Start as false - will be true after loadUser completes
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
      setRefreshToken(refresh_token)
      setTenantSlug(tenantSlug)
      
      console.log('[AUTH] Login success:', {
        authInitialized: true,
        isAuthenticated: true,
        hasToken: !!access_token,
        tenant_slug: tenantSlug,
        user: user.email
      })
      
      set({
        user,
        accessToken: access_token,
        refreshToken: refresh_token,
        isAuthenticated: true,
        authInitialized: true,
        isLoading: false,
        error: null,
      })
    } catch (error: any) {
      const message = error.response?.data?.detail || 'Login failed'
      console.log('[AUTH] Login failed:', message)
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
      setRefreshToken(null)
      setTenantSlug(null)
      
      console.log('[AUTH] Logout complete:', {
        authInitialized: true,
        isAuthenticated: false,
        hasToken: false,
        tenant_slug: null
      })
      
      set({
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        authInitialized: true,
        error: null,
      })
    }
  },

  refreshTokens: async () => {
    const refreshToken = getRefreshToken()
    if (!refreshToken) return false
    try {
      const response = await api.post('/auth/refresh', {
        refresh_token: refreshToken,
      })
      const { access_token, refresh_token: new_refresh_token } = response.data
      setAccessToken(access_token)
      setRefreshToken(new_refresh_token)
      set({
        accessToken: access_token,
        refreshToken: new_refresh_token,
      })
      return true
    } catch {
      setAccessToken(null)
      setRefreshToken(null)
      setTenantSlug(null)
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
    const accessToken = getAccessToken()
    const refreshToken = getRefreshToken()
    const tenantSlug = getTenantSlug()
    
    console.log('[AUTH] loadUser starting:', {
      hasAccessToken: !!accessToken,
      hasRefreshToken: !!refreshToken,
      hasTenantSlug: !!tenantSlug
    })
    
    // No tokens or tenant slug - user not logged in
    if ((!accessToken && !refreshToken) || !tenantSlug) {
      console.log('[AUTH] loadUser: No tokens or tenant slug, marking as initialized')
      set({ isLoading: false, isAuthenticated: false, authInitialized: true })
      return
    }
    
    // Try to refresh if no access token but have refresh token
    if (!accessToken && refreshToken) {
      console.log('[AUTH] loadUser: No access token, attempting refresh')
      const { refreshTokens } = get()
      const refreshed = await refreshTokens()
      if (!refreshed) {
        console.log('[AUTH] loadUser: Refresh failed, marking as initialized')
        set({ isLoading: false, isAuthenticated: false, authInitialized: true })
        return
      }
    }
    
    set({ isLoading: true })
    try {
      console.log('[AUTH] loadUser: Calling /auth/me')
      const response = await api.get('/auth/me')
      const storedAccessToken = getAccessToken()
      const storedRefreshToken = getRefreshToken()
      
      console.log('[AUTH] loadUser success:', {
        authInitialized: true,
        isAuthenticated: true,
        hasToken: !!storedAccessToken,
        tenant_slug: tenantSlug,
        user: response.data.email
      })
      
      set({ 
        user: response.data, 
        accessToken: storedAccessToken,
        refreshToken: storedRefreshToken,
        isAuthenticated: true,
        authInitialized: true,
        isLoading: false 
      })
    } catch (error) {
      console.log('[AUTH] loadUser failed, clearing auth data:', error)
      // Clear all auth data on failure
      setAccessToken(null)
      setRefreshToken(null)
      setTenantSlug(null)
      set({ 
        user: null,
        accessToken: null,
        refreshToken: null,
        isLoading: false, 
        isAuthenticated: false,
        authInitialized: true
      })
    }
  },

  clearError: () => set({ error: null }),
  setUser: (user) => set({ user }),
}))
