import { useQuery } from '@tanstack/react-query'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/atoms/Card'
import { Skeleton } from '@/components/atoms/Skeleton'
import { StatCard } from '@/components/molecules/StatCard'
import { TrendChart } from '@/components/molecules/TrendChart'
import { AgentLeaderboard } from '@/components/molecules/AgentLeaderboard'
import api from '@/services/api'

type DashboardSummary = {
  open_tickets: number
  avg_response_time: number
  sla_compliance: number
  unassigned_count: number
}

type TrendData = {
  date: string
  count: number
}[]

type AgentPerformance = {
  agent_id: string
  name: string
  assigned: number
  resolved: number
  avg_time: number
}[]

export default function Dashboard() {
  const summaryQuery = useQuery({
    queryKey: ['dashboard', 'summary'],
    queryFn: () => api.get<DashboardSummary>('/dashboard/summary').then(res => res.data),
    refetchInterval: 60_000
  })

  const trendsQuery = useQuery({
    queryKey: ['dashboard', 'trends'],
    queryFn: () => api.get<TrendData>('/dashboard/trends').then(res => res.data),
    refetchInterval: 60_000
  })

  const agentsQuery = useQuery({
    queryKey: ['dashboard', 'agents'],
    queryFn: () => api.get<AgentPerformance>('/dashboard/agents').then(res => res.data),
    refetchInterval: 60_000
  })

  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-4">
        {/* Stat Cards */}
        {summaryQuery.isLoading ? (
          Array(4).fill(0).map((_, i) => (
            <Card key={`stat-skeleton-${i}`}>
              <CardHeader>
                <CardTitle><Skeleton className="h-6 w-24" /></CardTitle>
              </CardHeader>
              <CardContent>
                <Skeleton className="h-8 w-full" />
              </CardContent>
            </Card>
          ))
        ) : summaryQuery.data ? (
          <>
            <StatCard 
              title="Open Tickets" 
              value={summaryQuery.data.open_tickets} 
              tooltip="Breakdown by priority" 
            />
            <StatCard 
              title="Avg Response Time" 
              value={formatTime(summaryQuery.data.avg_response_time)} 
              trend="down" 
            />
            <StatCard 
              title="SLA Compliance" 
              value={`${summaryQuery.data.sla_compliance}%`} 
              warning={summaryQuery.data.sla_compliance < 90}
            />
            <StatCard 
              title="Unassigned Tickets" 
              value={summaryQuery.data.unassigned_count} 
              link="/tickets?assigned=none"
            />
          </>
        ) : null}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {/* Trend Chart */}
        <Card>
          <CardHeader>
            <CardTitle>Ticket Volume (30 days)</CardTitle>
          </CardHeader>
          <CardContent>
            {trendsQuery.isLoading ? (
              <Skeleton className="h-80 w-full" />
            ) : trendsQuery.data ? (
              <TrendChart data={trendsQuery.data} />
            ) : null}
          </CardContent>
        </Card>

        {/* Agent Leaderboard */}
        <Card>
          <CardHeader>
            <CardTitle>Agent Performance</CardTitle>
          </CardHeader>
          <CardContent>
            {agentsQuery.isLoading ? (
              <Skeleton className="h-80 w-full" />
            ) : agentsQuery.data ? (
              <AgentLeaderboard data={agentsQuery.data} />
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function formatTime(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  return hours > 0 ? `${hours}h ${mins}m` : `${mins}m`
}
