import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios'

const api = axios.create({
  baseURL: '/api/v1',
  headers: { 'Content-Type': 'application/json' },
  withCredentials: false,
})

// Token storage with localStorage persistence
const TOKEN_KEY = 'access_token'
const REFRESH_TOKEN_KEY = 'refresh_token'
const TENANT_SLUG_KEY = 'tenant_slug'

// Module-level variable for in-memory token (synced with localStorage)
let accessToken: string | null = null

// Initialize token from localStorage on module load
if (typeof window !== 'undefined' && window.localStorage) {
  accessToken = localStorage.getItem(TOKEN_KEY)
}

let isRefreshing = false
let refreshSubscribers: Array<(token: string) => void> = []

export const setAccessToken = (token: string | null): void => {
  accessToken = token
  if (token) {
    localStorage.setItem(TOKEN_KEY, token)
  } else {
    localStorage.removeItem(TOKEN_KEY)
  }
}

export const getAccessToken = (): string | null => {
  // Always read from localStorage to ensure we have the latest value
  if (typeof window !== 'undefined' && window.localStorage) {
    accessToken = localStorage.getItem(TOKEN_KEY)
  }
  return accessToken
}

export const setRefreshToken = (token: string | null): void => {
  if (token) {
    localStorage.setItem(REFRESH_TOKEN_KEY, token)
  } else {
    localStorage.removeItem(REFRESH_TOKEN_KEY)
  }
}

export const getRefreshToken = (): string | null => {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

export const setTenantSlug = (slug: string | null): void => {
  if (slug) {
    localStorage.setItem(TENANT_SLUG_KEY, slug)
  } else {
    localStorage.removeItem(TENANT_SLUG_KEY)
  }
}

export const getTenantSlug = (): string | null => {
  return localStorage.getItem(TENANT_SLUG_KEY)
}

function onRefreshed(token: string): void {
  refreshSubscribers.forEach((cb) => cb(token))
  refreshSubscribers = []
}

function addRefreshSubscriber(cb: (token: string) => void): void {
  refreshSubscribers.push(cb)
}

// Request interceptor: attach access token and tenant slug
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  // Always read fresh token from localStorage
  const token = getAccessToken()
  if (token && config.headers) {
    config.headers.Authorization = `Bearer ${token}`
  }
  const tenantSlug = getTenantSlug()
  if (tenantSlug && config.headers) {
    config.headers['X-Tenant-Slug'] = tenantSlug
  }
  return config
})

// Response interceptor: handle 401 with token refresh
api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as InternalAxiosRequestConfig & {
      _retry?: boolean
    }

    // Don't retry if already retried, or if it's a refresh/logout endpoint
    const isAuthEndpoint = originalRequest.url?.includes('/auth/refresh') || 
                          originalRequest.url?.includes('/auth/logout')
    
    if (error.response?.status === 401 && !originalRequest._retry && !isAuthEndpoint) {
      if (isRefreshing) {
        // Queue while refresh is in progress
        return new Promise((resolve, reject) => {
          addRefreshSubscriber((token) => {
            if (token) {
              originalRequest.headers.Authorization = `Bearer ${token}`
              const tenantSlug = getTenantSlug()
              if (tenantSlug) {
                originalRequest.headers['X-Tenant-Slug'] = tenantSlug
              }
              resolve(api(originalRequest))
            } else {
              reject(error)
            }
          })
        })
      }

      originalRequest._retry = true
      isRefreshing = true

      try {
        // Dynamic import to avoid circular dependency
        const { useAuthStore } = await import('@/stores/authStore')
        const refreshed = await useAuthStore.getState().refreshTokens()
        isRefreshing = false
        
        if (refreshed) {
          const newToken = useAuthStore.getState().accessToken!
          onRefreshed(newToken)
          originalRequest.headers.Authorization = `Bearer ${newToken}`
          const tenantSlug = getTenantSlug()
          if (tenantSlug) {
            originalRequest.headers['X-Tenant-Slug'] = tenantSlug
          }
          return api(originalRequest)
        } else {
          // Refresh failed - notify subscribers with null
          onRefreshed('')
          return Promise.reject(error)
        }
      } catch (refreshError) {
        isRefreshing = false
        onRefreshed('')
        return Promise.reject(error)
      }
    }

    return Promise.reject(error)
  }
)

export default api
