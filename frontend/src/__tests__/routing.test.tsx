import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from '../App'

function renderApp(initialRoute = '/') {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false }
    }
  })
  
  // Mock auth store to be authenticated
  localStorage.setItem('access_token', 'mock-token')
  localStorage.setItem('refresh_token', 'mock-refresh')
  localStorage.setItem('tenant_slug', 'test-tenant')
  
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Routing Tests', () => {
  it('should render /profile route without 404', () => {
    renderApp('/profile')
    
    // Should not show "Page not found" or redirect
    expect(screen.queryByText(/not found/i)).not.toBeInTheDocument()
    
    // Should render some profile content
    const main = document.querySelector('main')
    expect(main).toBeTruthy()
  })

  it('should render /settings route without 404', () => {
    renderApp('/settings')
    
    // Should not show "Page not found" or redirect
    expect(screen.queryByText(/not found/i)).not.toBeInTheDocument()
    
    // Should render some settings content
    const main = document.querySelector('main')
    expect(main).toBeTruthy()
  })

  it('should render /admin route with content', () => {
    renderApp('/admin')
    
    // Should show admin portal heading
    expect(screen.getByText(/admin portal/i)).toBeInTheDocument()
  })
})

describe('Empty Page Detector', () => {
  const routes = ['/dashboard', '/tickets', '/kb', '/ai', '/billing', '/admin']
  
  routes.forEach(route => {
    it(`should not render empty content for ${route}`, () => {
      renderApp(route)
      
      const main = document.querySelector('main')
      expect(main).toBeTruthy()
      expect(main?.textContent).not.toBe('')
    })
  })
})
