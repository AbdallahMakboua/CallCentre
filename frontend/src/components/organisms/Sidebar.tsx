import { useState } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  LayoutDashboard,
  Ticket,
  BookOpen,
  Bot,
  CreditCard,
  Settings,
  ChevronLeft,
  ChevronRight,
  X,
} from 'lucide-react'
import { useAuthStore } from '@/stores/authStore'

interface NavItem {
  to: string
  label: string
  icon: React.ReactNode
  adminOnly?: boolean
}

const NAV_ITEMS: NavItem[] = [
  { to: '/dashboard', label: 'Dashboard', icon: <LayoutDashboard size={20} aria-hidden="true" /> },
  { to: '/tickets', label: 'Tickets', icon: <Ticket size={20} aria-hidden="true" /> },
  { to: '/kb', label: 'Knowledge Base', icon: <BookOpen size={20} aria-hidden="true" /> },
  { to: '/ai', label: 'AI Chat', icon: <Bot size={20} aria-hidden="true" /> },
  { to: '/billing', label: 'Billing', icon: <CreditCard size={20} aria-hidden="true" />, adminOnly: true },
  { to: '/admin', label: 'Admin', icon: <Settings size={20} aria-hidden="true" />, adminOnly: true },
]

interface SidebarProps {
  /** Mobile drawer open state — controlled by parent */
  mobileOpen: boolean
  onMobileClose: () => void
}

export default function Sidebar({ mobileOpen, onMobileClose }: SidebarProps) {
  const [collapsed, setCollapsed] = useState(false)
  const { user } = useAuthStore()
  const location = useLocation()
  const isAdmin = user?.role === 'admin'

  const visibleItems = NAV_ITEMS.filter((item) => !item.adminOnly || isAdmin)

  function isActive(to: string) {
    return location.pathname === to || location.pathname.startsWith(to + '/')
  }

  const sidebarContent = (
    <nav
      aria-label="Main navigation"
      className={`flex flex-col h-full bg-white dark:bg-gray-900 border-r border-gray-200 dark:border-gray-700 transition-all duration-200 ${
        collapsed ? 'w-16' : 'w-64'
      }`}
    >
      {/* Logo + collapse toggle */}
      <div className="flex items-center justify-between h-16 px-4 border-b border-gray-200 dark:border-gray-700 shrink-0">
        {!collapsed && (
          <span className="text-lg font-bold text-primary-600 truncate">ServiceDesk</span>
        )}
        <button
          onClick={() => setCollapsed((c) => !c)}
          aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          className="ml-auto p-1.5 rounded-md text-gray-500 hover:text-gray-700 hover:bg-gray-100 dark:hover:bg-gray-800 focus:outline-none focus:ring-2 focus:ring-primary-500 transition"
        >
          {collapsed ? <ChevronRight size={18} aria-hidden="true" /> : <ChevronLeft size={18} aria-hidden="true" />}
        </button>
      </div>

      {/* Nav items */}
      <ul className="flex-1 overflow-y-auto py-4 space-y-1 px-2" role="list">
        {visibleItems.map((item) => {
          const active = isActive(item.to)
          return (
            <li key={item.to}>
              <NavLink
                to={item.to}
                aria-current={active ? 'page' : undefined}
                className={`flex items-center gap-3 rounded-md px-2 py-2 text-sm font-medium transition focus:outline-none focus:ring-2 focus:ring-primary-500 ${
                  active
                    ? 'bg-primary-50 text-primary-700 dark:bg-primary-900/30 dark:text-primary-300'
                    : 'text-gray-600 dark:text-gray-400 hover:bg-gray-100 dark:hover:bg-gray-800 hover:text-gray-900 dark:hover:text-gray-100'
                }`}
                title={collapsed ? item.label : undefined}
              >
                <span className="shrink-0">{item.icon}</span>
                {!collapsed && <span className="truncate">{item.label}</span>}
              </NavLink>
            </li>
          )
        })}
      </ul>

      {/* User footer */}
      {user && !collapsed && (
        <div className="p-4 border-t border-gray-200 dark:border-gray-700 shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <div
              aria-hidden="true"
              className="flex-shrink-0 h-8 w-8 rounded-full bg-primary-600 flex items-center justify-center text-white text-xs font-semibold"
            >
              {user.first_name[0]}{user.last_name[0]}
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium text-gray-900 dark:text-gray-100 truncate">{user.full_name}</p>
              <p className="text-xs text-gray-500 dark:text-gray-400 capitalize truncate">{user.role}</p>
            </div>
          </div>
        </div>
      )}
    </nav>
  )

  return (
    <>
      {/* Desktop sidebar */}
      <aside className="hidden md:flex flex-col shrink-0" aria-label="Sidebar">
        {sidebarContent}
      </aside>

      {/* Mobile drawer overlay */}
      {mobileOpen && (
        <div className="md:hidden fixed inset-0 z-40 flex" role="dialog" aria-modal="true" aria-label="Navigation menu">
          {/* Backdrop */}
          <div
            className="fixed inset-0 bg-black/40"
            onClick={onMobileClose}
            aria-hidden="true"
          />
          {/* Drawer */}
          <div className="relative flex flex-col w-64 bg-white dark:bg-gray-900 h-full shadow-xl z-50">
            <button
              onClick={onMobileClose}
              aria-label="Close navigation menu"
              className="absolute top-3 right-3 p-1.5 rounded-md text-gray-500 hover:text-gray-700 hover:bg-gray-100 focus:outline-none focus:ring-2 focus:ring-primary-500"
            >
              <X size={18} aria-hidden="true" />
            </button>
            {sidebarContent}
          </div>
        </div>
      )}
    </>
  )
}
