import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import type { User } from '@/stores/authStore'
import Sidebar from './Sidebar'

// ── Mock auth store ────────────────────────────────────────────────────────────
const authState: { user: User } = {
  user: {
    id: '1',
    tenant_id: 'acme',
    email: 'jane@acme.com',
    first_name: 'Jane',
    last_name: 'Doe',
    full_name: 'Jane Doe',
    role: 'agent',
    is_active: true,
    last_login: null,
    created_at: '2026-01-01',
  },
}

vi.mock('@/stores/authStore', () => ({
  useAuthStore: () => authState,
}))

// ── Helpers ────────────────────────────────────────────────────────────────────
function renderSidebar(path = '/dashboard', role: User['role'] = 'agent') {
  authState.user.role = role
  return render(
    <MemoryRouter initialEntries={[path]}>
      <Sidebar mobileOpen={false} onMobileClose={vi.fn()} />
    </MemoryRouter>
  )
}

// ── Tests ──────────────────────────────────────────────────────────────────────
describe('Sidebar', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders all non-admin nav items for agent role', () => {
    renderSidebar('/dashboard', 'agent')

    expect(screen.getByRole('link', { name: /dashboard/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /tickets/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /knowledge base/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /ai chat/i })).toBeInTheDocument()
  })

  it('hides admin-only links (Billing, Admin) for agent role', () => {
    renderSidebar('/dashboard', 'agent')

    expect(screen.queryByRole('link', { name: /billing/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('link', { name: /admin/i })).not.toBeInTheDocument()
  })

  it('shows admin-only links for admin role', () => {
    renderSidebar('/dashboard', 'admin')

    expect(screen.getByRole('link', { name: /billing/i })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /admin/i })).toBeInTheDocument()
  })

  it('marks active route with aria-current="page"', () => {
    renderSidebar('/tickets', 'agent')

    const ticketsLink = screen.getByRole('link', { name: /tickets/i })
    expect(ticketsLink).toHaveAttribute('aria-current', 'page')

    const dashboardLink = screen.getByRole('link', { name: /dashboard/i })
    expect(dashboardLink).not.toHaveAttribute('aria-current', 'page')
  })

  it('collapses and expands when toggle button is clicked', () => {
    renderSidebar()

    // Initially expanded — labels visible
    expect(screen.getByText('Dashboard')).toBeInTheDocument()

    const toggleBtn = screen.getByRole('button', { name: /collapse sidebar/i })
    fireEvent.click(toggleBtn)

    // After collapse — labels hidden, expand button visible
    expect(screen.queryByText('Dashboard')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument()
  })

  it('renders mobile drawer when mobileOpen is true', () => {
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Sidebar mobileOpen={true} onMobileClose={vi.fn()} />
      </MemoryRouter>
    )

    expect(screen.getByRole('dialog', { name: /navigation menu/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /close navigation menu/i })).toBeInTheDocument()
  })

  it('calls onMobileClose when close button is clicked', () => {
    const onClose = vi.fn()
    render(
      <MemoryRouter initialEntries={['/dashboard']}>
        <Sidebar mobileOpen={true} onMobileClose={onClose} />
      </MemoryRouter>
    )

    fireEvent.click(screen.getByRole('button', { name: /close navigation menu/i }))
    expect(onClose).toHaveBeenCalledOnce()
  })

  it('displays user initials and name in the footer', () => {
    renderSidebar()

    expect(screen.getByText('Jane Doe')).toBeInTheDocument()
    expect(screen.getByText('JD')).toBeInTheDocument()
  })
})
