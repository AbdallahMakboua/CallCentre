import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import Login from './Login'

// ── Mock react-router-dom navigate ────────────────────────────────────────────
const mockNavigate = vi.fn()
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>()
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

// ── Mock auth store ────────────────────────────────────────────────────────────
const mockLogin = vi.fn()
const mockClearError = vi.fn()

const authState = {
  isLoading: false,
  error: null as string | null,
  isAuthenticated: false,
  login: mockLogin,
  clearError: mockClearError,
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => authState,
}))

// ── Helpers ────────────────────────────────────────────────────────────────────
function renderLogin() {
  return render(
    <MemoryRouter>
      <Login />
    </MemoryRouter>
  )
}

// ── Tests ──────────────────────────────────────────────────────────────────────
describe('Login', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    authState.isLoading = false
    authState.error = null
    authState.isAuthenticated = false
    mockLogin.mockResolvedValue(undefined)
  })

  it('renders the sign-in form with all required fields', () => {
    renderLogin()

    expect(screen.getByRole('heading', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/company workspace slug/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /sign in/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /forgot password/i })).toBeInTheDocument()
  })

  it('shows validation errors on empty submit', async () => {
    renderLogin()
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(screen.getByText(/workspace slug is required/i)).toBeInTheDocument()
      expect(screen.getByText(/email is required/i)).toBeInTheDocument()
      expect(screen.getByText(/password is required/i)).toBeInTheDocument()
    })

    expect(mockLogin).not.toHaveBeenCalled()
  })

  it('shows email validation error for invalid email', async () => {
    renderLogin()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/company workspace slug/i), 'acme')
    await user.type(screen.getByLabelText(/email address/i), 'not-an-email')
    await user.type(screen.getByLabelText(/password/i), 'secret123')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(screen.getByText(/enter a valid email/i)).toBeInTheDocument()
    })
  })

  it('calls login with correct args on valid submit', async () => {
    renderLogin()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/company workspace slug/i), 'acme-corp')
    await user.type(screen.getByLabelText(/email address/i), 'jane@acme.com')
    await user.type(screen.getByLabelText(/password/i), 'Secret123!')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith('jane@acme.com', 'Secret123!', 'acme-corp')
    })
  })

  it('navigates to /dashboard on successful login', async () => {
    renderLogin()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/company workspace slug/i), 'acme-corp')
    await user.type(screen.getByLabelText(/email address/i), 'jane@acme.com')
    await user.type(screen.getByLabelText(/password/i), 'Secret123!')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/dashboard', { replace: true })
    })
  })

  it('displays store error message', async () => {
    authState.error = 'Invalid credentials'
    renderLogin()

    expect(screen.getByRole('alert')).toHaveTextContent('Invalid credentials')
  })

  it('shows loading state on submit button while authenticating', () => {
    authState.isLoading = true
    renderLogin()

    const button = screen.getByRole('button')
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    expect(screen.getByText(/signing in/i)).toBeInTheDocument()
  })

  it('redirects to /dashboard if already authenticated', () => {
    authState.isAuthenticated = true
    renderLogin()

    expect(mockNavigate).toHaveBeenCalledWith('/dashboard', { replace: true })
  })

  it('forgot password link points to /forgot-password', () => {
    renderLogin()
    const link = screen.getByRole('link', { name: /forgot password/i })
    expect(link).toHaveAttribute('href', '/forgot-password')
  })
})
