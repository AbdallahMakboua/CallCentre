import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import TopBar from './TopBar'

// ── Mock navigate ──────────────────────────────────────────────────────────────
const mockNavigate = vi.fn()
vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal<typeof import('react-router-dom')>()
  return {
    ...actual,
    useNavigate: () => mockNavigate,
  }
})

// ── Mock auth store ────────────────────────────────────────────────────────────
const mockLogout = vi.fn()
const authState = {
  user: {
    id: '1',
    tenant_id: 'acme-corp',
    email: 'jane@acme.com',
    first_name: 'Jane',
    last_name: 'Doe',
    full_name: 'Jane Doe',
    role: 'agent' as const,
    is_active: true,
    last_login: null,
    created_at: '2026-01-01',
  },
  logout: mockLogout,
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => authState,
}))

// ── Helpers ────────────────────────────────────────────────────────────────────
function renderTopBar() {
  return render(
    <MemoryRouter>
      <TopBar onMenuClick={vi.fn()} />
    </MemoryRouter>
  )
}

// ── Tests ──────────────────────────────────────────────────────────────────────
describe('TopBar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    mockLogout.mockResolvedValue(undefined)
  })

  it('renders the search bar', () => {
    renderTopBar()
    expect(screen.getByRole('searchbox', { name: /search/i })).toBeInTheDocument()
  })

  it('renders notification bell button', () => {
    renderTopBar()
    expect(screen.getByRole('button', { name: /notifications/i })).toBeInTheDocument()
  })

  it('renders user initials in avatar', () => {
    renderTopBar()
    expect(screen.getByText('JD')).toBeInTheDocument()
  })

  it('renders user first name next to avatar', () => {
    renderTopBar()
    // First name appears in button label area
    expect(screen.getByText('Jane')).toBeInTheDocument()
  })

  it('opens user dropdown on avatar button click', () => {
    renderTopBar()

    const avatarBtn = screen.getByRole('button', { name: /user menu/i })
    fireEvent.click(avatarBtn)

    expect(screen.getByRole('menu', { name: /user menu options/i })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /profile/i })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /settings/i })).toBeInTheDocument()
    expect(screen.getByRole('menuitem', { name: /log out/i })).toBeInTheDocument()
  })

  it('calls logout and navigates to /login on logout click', async () => {
    renderTopBar()

    fireEvent.click(screen.getByRole('button', { name: /user menu/i }))
    fireEvent.click(screen.getByRole('menuitem', { name: /log out/i }))

    await waitFor(() => {
      expect(mockLogout).toHaveBeenCalledOnce()
      expect(mockNavigate).toHaveBeenCalledWith('/login', { replace: true })
    })
  })

  it('closes dropdown on Escape key', () => {
    renderTopBar()

    fireEvent.click(screen.getByRole('button', { name: /user menu/i }))
    expect(screen.getByRole('menu')).toBeInTheDocument()

    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('menu')).not.toBeInTheDocument()
  })

  it('hamburger menu button calls onMenuClick', () => {
    const onMenuClick = vi.fn()
    render(
      <MemoryRouter>
        <TopBar onMenuClick={onMenuClick} />
      </MemoryRouter>
    )

    fireEvent.click(screen.getByRole('button', { name: /open navigation menu/i }))
    expect(onMenuClick).toHaveBeenCalledOnce()
  })
})
