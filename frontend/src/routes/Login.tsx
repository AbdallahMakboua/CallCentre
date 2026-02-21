import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'

export default function Login() {
  const navigate = useNavigate()
  const { login, isLoading, error, isAuthenticated, clearError } = useAuthStore()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [tenantSlug, setTenantSlug] = useState('')
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})

  useEffect(() => {
    if (isAuthenticated) {
      navigate('/dashboard', { replace: true })
    }
  }, [isAuthenticated, navigate])

  useEffect(() => {
    return () => {
      clearError()
    }
  }, [clearError])

  function validate(): boolean {
    const errs: Record<string, string> = {}
    if (!email.trim()) errs.email = 'Email is required'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errs.email = 'Enter a valid email'
    if (!password) errs.password = 'Password is required'
    if (!tenantSlug.trim()) errs.tenantSlug = 'Workspace slug is required'
    setFieldErrors(errs)
    return Object.keys(errs).length === 0
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!validate()) return
    try {
      await login(email, password, tenantSlug)
      navigate('/dashboard', { replace: true })
    } catch {
      // error is set in authStore
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900 px-4 py-12">
      <div className="w-full max-w-md">
        {/* Logo / brand */}
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-primary-600">ServiceDesk</h1>
          <p className="mt-2 text-sm text-gray-500 dark:text-gray-400">Sign in to your workspace</p>
        </div>

        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-md p-8">
          <h2 className="text-xl font-semibold text-gray-900 dark:text-gray-100 mb-6">
            Sign in
          </h2>

          {/* Store-level error */}
          {error && (
            <div
              role="alert"
              aria-live="polite"
              className="mb-4 rounded-md bg-danger-light border border-danger text-danger px-4 py-3 text-sm"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate aria-label="Sign in form">
            {/* Workspace slug */}
            <div className="mb-4">
              <label
                htmlFor="tenantSlug"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
              >
                Company workspace slug <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="tenantSlug"
                type="text"
                autoComplete="organization"
                value={tenantSlug}
                onChange={(e) => setTenantSlug(e.target.value)}
                aria-required="true"
                aria-invalid={!!fieldErrors.tenantSlug}
                aria-describedby={fieldErrors.tenantSlug ? 'tenantSlug-error' : undefined}
                placeholder="e.g. acme-corp"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.tenantSlug
                    ? 'border-danger focus:ring-danger'
                    : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.tenantSlug && (
                <p id="tenantSlug-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.tenantSlug}
                </p>
              )}
            </div>

            {/* Email */}
            <div className="mb-4">
              <label
                htmlFor="email"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
              >
                Email address <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-required="true"
                aria-invalid={!!fieldErrors.email}
                aria-describedby={fieldErrors.email ? 'email-error' : undefined}
                placeholder="you@company.com"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.email
                    ? 'border-danger focus:ring-danger'
                    : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.email && (
                <p id="email-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.email}
                </p>
              )}
            </div>

            {/* Password */}
            <div className="mb-2">
              <div className="flex items-center justify-between mb-1">
                <label
                  htmlFor="password"
                  className="block text-sm font-medium text-gray-700 dark:text-gray-300"
                >
                  Password <span aria-hidden="true" className="text-danger">*</span>
                </label>
                <Link
                  to="/forgot-password"
                  className="text-xs text-primary-600 hover:text-primary-700 focus:outline-none focus:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-required="true"
                aria-invalid={!!fieldErrors.password}
                aria-describedby={fieldErrors.password ? 'password-error' : undefined}
                placeholder="••••••••"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.password
                    ? 'border-danger focus:ring-danger'
                    : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.password && (
                <p id="password-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.password}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isLoading}
              aria-busy={isLoading}
              className="mt-6 w-full rounded-md bg-primary-600 hover:bg-primary-700 active:bg-primary-800 text-white text-sm font-semibold px-4 py-2.5 transition focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {isLoading ? (
                <span className="flex items-center justify-center gap-2">
                  <svg
                    className="animate-spin h-4 w-4"
                    xmlns="http://www.w3.org/2000/svg"
                    fill="none"
                    viewBox="0 0 24 24"
                    aria-hidden="true"
                  >
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z" />
                  </svg>
                  Signing in…
                </span>
              ) : (
                'Sign in'
              )}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-gray-500 dark:text-gray-400">
            Don&apos;t have an account?{' '}
            <Link
              to="/register"
              className="font-medium text-primary-600 hover:text-primary-700 focus:outline-none focus:underline"
            >
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
