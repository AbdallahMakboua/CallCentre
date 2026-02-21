import { render, screen, waitFor } from '@testing-library/react';
import { Dashboard } from './Dashboard';
import { useDashboardSummary, useTrendData, useAgentPerformance } from '@/services/dashboard.service';

// Mock the dashboard service hooks
jest.mock('@/services/dashboard.service', () => ({
  useDashboardSummary: jest.fn(),
  useTrendData: jest.fn(),
  useAgentPerformance: jest.fn(),
}));

describe('Dashboard', () => {
  beforeEach(() => {
    (useDashboardSummary as jest.Mock).mockReturnValue({
      data: {
        open_tickets: 42,
        avg_response_time: 35,
        sla_compliance: 92.5,
        unassigned_count: 7,
      },
      isLoading: false,
    });

    (useTrendData as jest.Mock).mockReturnValue({
      data: Array(30).fill(0).map((_, i) => ({
        date: new Date(Date.now() - i * 24 * 60 * 60 * 1000).toISOString(),
        count: Math.floor(Math.random() * 20) + 5,
      })),
      isLoading: false,
    });

    (useAgentPerformance as jest.Mock).mockReturnValue({
      data: [
        { agent_id: '1', name: 'John Doe', assigned: 15, resolved: 12, avg_time: 45 },
        { agent_id: '2', name: 'Jane Smith', assigned: 10, resolved: 8, avg_time: 60 },
      ],
      isLoading: false,
    });
  });

  it('renders all stat cards with data', () => {
    render(<Dashboard />);
    
    expect(screen.getByText('Open Tickets')).toBeInTheDocument();
    expect(screen.getByText('42')).toBeInTheDocument();
    
    expect(screen.getByText('Avg Response Time')).toBeInTheDocument();
    expect(screen.getByText('35m')).toBeInTheDocument();
    
    expect(screen.getByText('SLA Compliance')).toBeInTheDocument();
    expect(screen.getByText('92.5%')).toBeInTheDocument();
    
    expect(screen.getByText('Unassigned Tickets')).toBeInTheDocument();
    expect(screen.getByText('7')).toBeInTheDocument();
  });

  it('shows loading skeletons when data is loading', () => {
    (useDashboardSummary as jest.Mock).mockReturnValue({ isLoading: true });
    (useTrendData as jest.Mock).mockReturnValue({ isLoading: true });
    (useAgentPerformance as jest.Mock).mockReturnValue({ isLoading: true });

    render(<Dashboard />);
    
    expect(screen.getAllByTestId('skeleton')).toHaveLength(6); // 4 stat cards + 2 charts
  });

  it('renders the trend chart with data', () => {
    render(<Dashboard />);
    
    expect(screen.getByText('Ticket Volume (30 days)')).toBeInTheDocument();
  });

  it('renders the agent leaderboard with data', () => {
    render(<Dashboard />);
    
    expect(screen.getByText('Agent Performance')).toBeInTheDocument();
    expect(screen.getByText('John Doe')).toBeInTheDocument();
    expect(screen.getByText('Jane Smith')).toBeInTheDocument();
  });
});