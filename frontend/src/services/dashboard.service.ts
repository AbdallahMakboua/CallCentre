import api from './api'
import { useQuery } from '@tanstack/react-query'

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

export const useDashboardSummary = () => {
  return useQuery<DashboardSummary>({
    queryKey: ['dashboard', 'summary'],
    queryFn: () => api.get('/dashboard/summary').then(res => res.data),
    refetchInterval: 60_000
  })
}

export const useTrendData = () => {
  return useQuery<TrendData>({
    queryKey: ['dashboard', 'trends'],
    queryFn: () => api.get('/dashboard/trends').then(res => res.data),
    refetchInterval: 60_000
  })
}

export const useAgentPerformance = () => {
  return useQuery<AgentPerformance>({
    queryKey: ['dashboard', 'agents'],
    queryFn: () => api.get('/dashboard/agents').then(res => res.data),
    refetchInterval: 60_000
  })
}
