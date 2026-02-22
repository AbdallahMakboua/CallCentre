import { useEffect } from 'react'
import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'

import AppLayout from '@/components/templates/AppLayout'
import Login from '@/routes/Login'
import Register from '@/routes/Register'
import ForgotPassword from '@/routes/ForgotPassword'
import Dashboard from '@/routes/Dashboard'
import Tickets from '@/routes/Tickets'
import KnowledgeBase from '@/routes/KnowledgeBase'
import AIChat from '@/routes/AIChat'
import Billing from '@/routes/Billing'
import Admin from '@/routes/Admin'
import Profile from '@/routes/Profile'
import Settings from '@/routes/Settings'

// ── Spinner ─────────────────────────────────────────────────────────────────
function FullPageSpinner() {
  return (
    <div
      className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900"
      role="status"
      aria-label="Loading"
    >
      <svg
        className="animate-spin h-10 w-10 text-primary-600"
        xmlns="http://www.w3.org/2000/svg"
        fill="none"
        viewBox="0 0 24 24"
        aria-hidden="true"
      >
        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
      </svg>
    </div>
  )
}

// ── ProtectedRoute ───────────────────────────────────────────────────────────
function ProtectedRoute() {
  const { isAuthenticated, authInitialized } = useAuthStore()

  console.log('[GUARD] ProtectedRoute check:', {
    authInitialized,
    isAuthenticated,
    hasToken: !!localStorage.getItem('access_token'),
    tenant_slug: localStorage.getItem('tenant_slug')
  })

  // Wait for auth initialization before making routing decisions
  if (!authInitialized) {
    console.log('[GUARD] Auth not initialized yet, showing loading screen')
    return <FullPageSpinner />
  }

  // Auth initialized - now we can safely check authentication
  if (!isAuthenticated) {
    console.log('[GUARD] Not authenticated, redirecting to login')
    return <Navigate to="/login" replace />
  }

  console.log('[GUARD] Authenticated, rendering protected content')
  return <Outlet />
}

// ── App ──────────────────────────────────────────────────────────────────────
export default function App() {
  const { loadUser } = useAuthStore()

  useEffect(() => {
    void loadUser()
  }, [loadUser])

  return (
    <BrowserRouter>
      {/* Skip-to-content for keyboard/screen reader users */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:px-4 focus:py-2 focus:bg-primary-600 focus:text-white focus:rounded-md focus:text-sm focus:font-medium"
      >
        Skip to main content
      </a>

      <Routes>
        {/* Public routes */}
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
        <Route path="/forgot-password" element={<ForgotPassword />} />

        {/* Protected routes — wrapped in AppLayout */}
        <Route element={<ProtectedRoute />}>
          <Route element={<AppLayout />}>
            <Route index element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/profile" element={<Profile />} />
            <Route path="/settings" element={<Settings />} />
            <Route path="/tickets" element={<Tickets />} />
            <Route path="/kb" element={<KnowledgeBase />} />
            <Route path="/ai" element={<AIChat />} />
            <Route path="/billing" element={<Billing />} />
            <Route path="/admin" element={<Admin />} />
          </Route>
        </Route>

        {/* Fallback: redirect unknown paths to dashboard */}
        <Route path="*" element={<Navigate to="/dashboard" replace />} />
      </Routes>
    </BrowserRouter>
  )
}
