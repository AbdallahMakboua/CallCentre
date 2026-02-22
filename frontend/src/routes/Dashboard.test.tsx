import { describe, it, expect, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import Dashboard from './Dashboard'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'

// Mock API responses
const mockSummary = {
  open_tickets: 42,
  avg_response_time: 125,
  sla_compliance: 95,
  unassigned_count: 5
}

const mockTrends = [
  { date: '2024-01-01', count: 10 },
  { date: '2024-01-02', count: 15 }
]

const mockAgents = [
  { agent_id: '1', name: 'John Doe', assigned: 10, resolved: 8, avg_time: 120 }
]

const server = setupServer(
  http.get('/api/v1/dashboard/summary', () => {
    return HttpResponse.json(mockSummary)
  }),
  http.get('/api/v1/dashboard/trends', () => {
    return HttpResponse.json(mockTrends)
  }),
  http.get('/api/v1/dashboard/agents', () => {
    return HttpResponse.json(mockAgents)
  })
)

beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderDashboard() {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false }
    }
  })
  
  return render(
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Dashboard />
      </BrowserRouter>
    </QueryClientProvider>
  )
}

describe('Dashboard', () => {
  it('should render stat cards with data', async () => {
    renderDashboard()
    
    await waitFor(() => {
      expect(screen.getByText('Open Tickets')).toBeInTheDocument()
      expect(screen.getByText('42')).toBeInTheDocument()
    })
  })

  it('should render Ticket Volume chart section', async () => {
    renderDashboard()
    
    await waitFor(() => {
      expect(screen.getByText('Ticket Volume (30 days)')).toBeInTheDocument()
    })
  })

  it('should render Agent Performance chart section', async () => {
    renderDashboard()
    
    await waitFor(() => {
      expect(screen.getByText('Agent Performance')).toBeInTheDocument()
    })
  })

  it('should not render empty/null content', async () => {
    renderDashboard()
    
    const main = screen.getByRole('main', { hidden: true }) || document.querySelector('div')
    expect(main).not.toBeEmptyDOMElement()
  })
})
