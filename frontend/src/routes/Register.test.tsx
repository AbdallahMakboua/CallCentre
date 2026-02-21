import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import Register from './Register'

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
const mockRegister = vi.fn()
const mockClearError = vi.fn()

const authState = {
  isLoading: false,
  error: null as string | null,
  register: mockRegister,
  clearError: mockClearError,
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => authState,
}))

// ── Helpers ────────────────────────────────────────────────────────────────────
function renderRegister() {
  return render(
    <MemoryRouter>
      <Register />
    </MemoryRouter>
  )
}

async function fillValidForm() {
  const user = userEvent.setup()
  await user.type(screen.getByLabelText(/first name/i), 'Jane')
  await user.type(screen.getByLabelText(/last name/i), 'Doe')
  await user.type(screen.getByLabelText(/email address/i), 'jane@acme.com')
  await user.type(screen.getByLabelText(/workspace slug/i), 'acme-corp')
  await user.type(screen.getByLabelText(/password/i), 'Secret123!')
  await user.click(screen.getByLabelText(/i agree/i))
  return user
}

// ── Tests ──────────────────────────────────────────────────────────────────────
describe('Register', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    authState.isLoading = false
    authState.error = null
    mockRegister.mockResolvedValue(undefined)
  })

  it('renders the registration form with all required fields', () => {
    renderRegister()

    expect(screen.getByRole('heading', { name: /create an account/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/first name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/last name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email address/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/workspace slug/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/i agree/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create account/i })).toBeInTheDocument()
  })

  it('shows validation errors on empty submit', async () => {
    renderRegister()
    fireEvent.click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => {
      expect(screen.getByText(/first name is required/i)).toBeInTheDocument()
      expect(screen.getByText(/last name is required/i)).toBeInTheDocument()
      expect(screen.getByText(/email is required/i)).toBeInTheDocument()
      expect(screen.getByText(/workspace slug is required/i)).toBeInTheDocument()
      expect(screen.getByText(/password is required/i)).toBeInTheDocument()
      expect(screen.getByText(/must accept the terms/i)).toBeInTheDocument()
    })

    expect(mockRegister).not.toHaveBeenCalled()
  })

  it('shows password length error when too short', async () => {
    renderRegister()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/first name/i), 'Jane')
    await user.type(screen.getByLabelText(/last name/i), 'Doe')
    await user.type(screen.getByLabelText(/email address/i), 'jane@acme.com')
    await user.type(screen.getByLabelText(/workspace slug/i), 'acme')
    await user.type(screen.getByLabelText(/password/i), 'abc')
    await user.click(screen.getByLabelText(/i agree/i))
    await user.click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => {
      expect(screen.getByText(/at least 8 characters/i)).toBeInTheDocument()
    })
  })

  it('shows password strength indicator as user types', async () => {
    renderRegister()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/password/i), 'weakpwd')
    expect(screen.getByText(/password strength: weak/i)).toBeInTheDocument()

    await user.clear(screen.getByLabelText(/password/i))
    await user.type(screen.getByLabelText(/password/i), 'Stronger1')
    expect(screen.getByText(/password strength: fair/i)).toBeInTheDocument()

    await user.clear(screen.getByLabelText(/password/i))
    await user.type(screen.getByLabelText(/password/i), 'SuperStrong1!')
    expect(screen.getByText(/password strength: strong/i)).toBeInTheDocument()
  })

  it('calls register with correct data on valid submit', async () => {
    renderRegister()
    await fillValidForm()
    await userEvent.setup().click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => {
      expect(mockRegister).toHaveBeenCalledWith({
        email: 'jane@acme.com',
        password: 'Secret123!',
        first_name: 'Jane',
        last_name: 'Doe',
        tenant_slug: 'acme-corp',
      })
    })
  })

  it('navigates to /login with flash message on success', async () => {
    renderRegister()
    await fillValidForm()
    fireEvent.click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => {
      expect(mockNavigate).toHaveBeenCalledWith('/login', {
        replace: true,
        state: { flash: 'Account created! Please log in.' },
      })
    })
  })

  it('displays store error message', () => {
    authState.error = 'Email already registered'
    renderRegister()

    expect(screen.getByRole('alert')).toHaveTextContent('Email already registered')
  })

  it('shows loading state on submit button while registering', () => {
    authState.isLoading = true
    renderRegister()

    const button = screen.getByRole('button')
    expect(button).toBeDisabled()
    expect(button).toHaveAttribute('aria-busy', 'true')
    expect(screen.getByText(/creating account/i)).toBeInTheDocument()
  })

  it('blocks submit when terms are not accepted', async () => {
    renderRegister()
    const user = userEvent.setup()

    await user.type(screen.getByLabelText(/first name/i), 'Jane')
    await user.type(screen.getByLabelText(/last name/i), 'Doe')
    await user.type(screen.getByLabelText(/email address/i), 'jane@acme.com')
    await user.type(screen.getByLabelText(/workspace slug/i), 'acme-corp')
    await user.type(screen.getByLabelText(/password/i), 'Secret123!')
    // do NOT check terms
    await user.click(screen.getByRole('button', { name: /create account/i }))

    await waitFor(() => {
      expect(screen.getByText(/must accept the terms/i)).toBeInTheDocument()
    })
    expect(mockRegister).not.toHaveBeenCalled()
  })
})
