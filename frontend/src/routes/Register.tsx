import { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'
import api from '@/services/api'

type PasswordStrength = 'weak' | 'fair' | 'strong'

function getPasswordStrength(pwd: string): PasswordStrength {
  if (pwd.length === 0) return 'weak'
  let score = 0
  if (pwd.length >= 8) score++
  if (pwd.length >= 12) score++
  if (/[A-Z]/.test(pwd)) score++
  if (/[0-9]/.test(pwd)) score++
  if (/[^A-Za-z0-9]/.test(pwd)) score++
  if (score <= 2) return 'weak'
  if (score <= 3) return 'fair'
  return 'strong'
}

const strengthConfig: Record<PasswordStrength, { label: string; color: string; width: string }> = {
  weak: { label: 'Weak', color: 'bg-danger', width: 'w-1/3' },
  fair: { label: 'Fair', color: 'bg-warning', width: 'w-2/3' },
  strong: { label: 'Strong', color: 'bg-success', width: 'w-full' },
}

export default function Register() {
  const navigate = useNavigate()
  const { clearError } = useAuthStore()

  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [tenantSlug, setTenantSlug] = useState('')
  const [agreeTerms, setAgreeTerms] = useState(false)
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const strength = getPasswordStrength(password)
  const { label: strengthLabel, color: strengthColor, width: strengthWidth } = strengthConfig[strength]

  useEffect(() => {
    return () => {
      clearError()
    }
  }, [clearError])

  function validate(): boolean {
    const errs: Record<string, string> = {}
    if (!firstName.trim()) errs.firstName = 'First name is required'
    if (!lastName.trim()) errs.lastName = 'Last name is required'
    if (!email.trim()) errs.email = 'Email is required'
    else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) errs.email = 'Enter a valid email'
    if (!password) errs.password = 'Password is required'
    else if (password.length < 8) errs.password = 'Password must be at least 8 characters'
    if (!tenantSlug.trim()) errs.tenantSlug = 'Workspace slug is required'
    else if (!/^[a-z0-9-]+$/.test(tenantSlug)) errs.tenantSlug = 'Only lowercase letters, numbers and hyphens'
    if (!agreeTerms) errs.agreeTerms = 'You must accept the terms to continue'
    setFieldErrors(errs)
    return Object.keys(errs).length === 0
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!validate()) return
    
    setIsLoading(true)
    setError(null)
    
    try {
      // Use onboard endpoint to create tenant + admin user
      await api.post('/tenants/onboard', {
        name: tenantSlug, // Using slug as name for simplicity
        slug: tenantSlug,
        plan: 'free',
        email,
        password,
        first_name: firstName,
        last_name: lastName,
      })
      navigate('/login', {
        replace: true,
        state: { flash: 'Account created! Please log in.' },
      })
    } catch (err: any) {
      const message = err.response?.data?.detail || 'Registration failed'
      setError(message)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-gray-50 dark:bg-gray-900 px-4 py-12">
      <div className="w-full max-w-lg">
        {/* Brand */}
        <div className="mb-8 text-center">
          <h1 className="text-3xl font-bold text-primary-600">ServiceDesk</h1>
          <p className="mt-2 text-sm text-gray-500 dark:text-gray-400">Create your workspace</p>
        </div>

        <div className="bg-white dark:bg-gray-800 rounded-xl shadow-md p-8">
          <h2 className="text-xl font-semibold text-gray-900 dark:text-gray-100 mb-6">
            Create an account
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

          <form onSubmit={handleSubmit} noValidate aria-label="Create account form">
            {/* Name row */}
            <div className="grid grid-cols-2 gap-4 mb-4">
              <div>
                <label
                  htmlFor="firstName"
                  className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
                >
                  First name <span aria-hidden="true" className="text-danger">*</span>
                </label>
                <input
                  id="firstName"
                  type="text"
                  autoComplete="given-name"
                  value={firstName}
                  onChange={(e) => setFirstName(e.target.value)}
                  aria-required="true"
                  aria-invalid={!!fieldErrors.firstName}
                  aria-describedby={fieldErrors.firstName ? 'firstName-error' : undefined}
                  placeholder="Jane"
                  className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                    fieldErrors.firstName ? 'border-danger' : 'border-gray-300 dark:border-gray-600'
                  }`}
                />
                {fieldErrors.firstName && (
                  <p id="firstName-error" role="alert" className="mt-1 text-xs text-danger">
                    {fieldErrors.firstName}
                  </p>
                )}
              </div>

              <div>
                <label
                  htmlFor="lastName"
                  className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
                >
                  Last name <span aria-hidden="true" className="text-danger">*</span>
                </label>
                <input
                  id="lastName"
                  type="text"
                  autoComplete="family-name"
                  value={lastName}
                  onChange={(e) => setLastName(e.target.value)}
                  aria-required="true"
                  aria-invalid={!!fieldErrors.lastName}
                  aria-describedby={fieldErrors.lastName ? 'lastName-error' : undefined}
                  placeholder="Doe"
                  className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                    fieldErrors.lastName ? 'border-danger' : 'border-gray-300 dark:border-gray-600'
                  }`}
                />
                {fieldErrors.lastName && (
                  <p id="lastName-error" role="alert" className="mt-1 text-xs text-danger">
                    {fieldErrors.lastName}
                  </p>
                )}
              </div>
            </div>

            {/* Email */}
            <div className="mb-4">
              <label
                htmlFor="reg-email"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
              >
                Email address <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="reg-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                aria-required="true"
                aria-invalid={!!fieldErrors.email}
                aria-describedby={fieldErrors.email ? 'reg-email-error' : undefined}
                placeholder="you@company.com"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.email ? 'border-danger' : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.email && (
                <p id="reg-email-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.email}
                </p>
              )}
            </div>

            {/* Workspace slug */}
            <div className="mb-4">
              <label
                htmlFor="reg-tenantSlug"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
              >
                Company name (workspace) <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="reg-tenantSlug"
                type="text"
                autoComplete="organization"
                value={tenantSlug}
                onChange={(e) => setTenantSlug(e.target.value.toLowerCase())}
                aria-required="true"
                aria-invalid={!!fieldErrors.tenantSlug}
                aria-describedby={fieldErrors.tenantSlug ? 'reg-tenantSlug-error' : 'reg-tenantSlug-hint'}
                placeholder="acme-corp"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.tenantSlug ? 'border-danger' : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.tenantSlug ? (
                <p id="reg-tenantSlug-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.tenantSlug}
                </p>
              ) : (
                <p id="reg-tenantSlug-hint" className="mt-1 text-xs text-gray-400">
                  This will be your workspace identifier (lowercase, numbers, hyphens)
                </p>
              )}
            </div>

            {/* Password */}
            <div className="mb-4">
              <label
                htmlFor="reg-password"
                className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1"
              >
                Password <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="reg-password"
                type="password"
                autoComplete="new-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                aria-required="true"
                aria-invalid={!!fieldErrors.password}
                aria-describedby={`reg-password-strength${fieldErrors.password ? ' reg-password-error' : ''}`}
                placeholder="••••••••"
                className={`w-full rounded-md border px-3 py-2 text-sm text-gray-900 dark:text-gray-100 bg-white dark:bg-gray-700 placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-primary-500 transition ${
                  fieldErrors.password ? 'border-danger' : 'border-gray-300 dark:border-gray-600'
                }`}
              />
              {fieldErrors.password && (
                <p id="reg-password-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.password}
                </p>
              )}
              {/* Strength indicator */}
              {password.length > 0 && (
                <div className="mt-2" aria-live="polite">
                  <div className="h-1.5 w-full bg-gray-200 dark:bg-gray-600 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all duration-300 ${strengthColor} ${strengthWidth}`}
                    />
                  </div>
                  <p
                    id="reg-password-strength"
                    className={`mt-1 text-xs font-medium ${
                      strength === 'strong'
                        ? 'text-success'
                        : strength === 'fair'
                        ? 'text-warning'
                        : 'text-danger'
                    }`}
                  >
                    Password strength: {strengthLabel}
                  </p>
                </div>
              )}
              {!password && (
                <p id="reg-password-strength" className="sr-only">
                  Password strength indicator will appear as you type
                </p>
              )}
            </div>

            {/* Terms */}
            <div className="mb-6">
              <div className="flex items-start gap-3">
                <input
                  id="agreeTerms"
                  type="checkbox"
                  checked={agreeTerms}
                  onChange={(e) => setAgreeTerms(e.target.checked)}
                  aria-required="true"
                  aria-invalid={!!fieldErrors.agreeTerms}
                  aria-describedby={fieldErrors.agreeTerms ? 'agreeTerms-error' : undefined}
                  className="mt-0.5 h-4 w-4 rounded border-gray-300 text-primary-600 focus:ring-primary-500 cursor-pointer"
                />
                <label htmlFor="agreeTerms" className="text-sm text-gray-600 dark:text-gray-400 cursor-pointer">
                  I agree to the{' '}
                  <a href="#" className="text-primary-600 hover:text-primary-700 underline">
                    Terms of Service
                  </a>{' '}
                  and{' '}
                  <a href="#" className="text-primary-600 hover:text-primary-700 underline">
                    Privacy Policy
                  </a>
                </label>
              </div>
              {fieldErrors.agreeTerms && (
                <p id="agreeTerms-error" role="alert" className="mt-1 text-xs text-danger">
                  {fieldErrors.agreeTerms}
                </p>
              )}
            </div>

            <button
              type="submit"
              disabled={isLoading}
              aria-busy={isLoading}
              className="w-full rounded-md bg-primary-600 hover:bg-primary-700 active:bg-primary-800 text-white text-sm font-semibold px-4 py-2.5 transition focus:outline-none focus:ring-2 focus:ring-primary-500 focus:ring-offset-2 disabled:opacity-60 disabled:cursor-not-allowed"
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
                  Creating account…
                </span>
              ) : (
                'Create account'
              )}
            </button>
          </form>

          <p className="mt-6 text-center text-sm text-gray-500 dark:text-gray-400">
            Already have an account?{' '}
            <Link
              to="/login"
              className="font-medium text-primary-600 hover:text-primary-700 focus:outline-none focus:underline"
            >
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
