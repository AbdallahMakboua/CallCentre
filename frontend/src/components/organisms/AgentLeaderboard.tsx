import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/atoms/Table'
import { Skeleton } from '@/components/atoms/Skeleton'
import { Button } from '@/components/atoms/Button'
import { ArrowUpDown } from 'lucide-react'
import { useMemo, useState } from 'react'

type AgentPerformance = {
  agent_id: string
  name: string
  assigned: number
  resolved: number
  avg_time: number
}

type SortConfig = {
  key: keyof AgentPerformance
  direction: 'asc' | 'desc'
}

export function AgentLeaderboard({ data }: { data: AgentPerformance[] }) {
  const [sortConfig, setSortConfig] = useState<SortConfig>({ 
    key: 'resolved', 
    direction: 'desc' 
  })

  const sortedData = useMemo(() => {
    return [...data].sort((a, b) => {
      if (a[sortConfig.key] < b[sortConfig.key]) {
        return sortConfig.direction === 'asc' ? -1 : 1
      }
      if (a[sortConfig.key] > b[sortConfig.key]) {
        return sortConfig.direction === 'asc' ? 1 : -1
      }
      return 0
    })
  }, [data, sortConfig])

  const requestSort = (key: keyof AgentPerformance) => {
    let direction: 'asc' | 'desc' = 'asc'
    if (sortConfig.key === key && sortConfig.direction === 'asc') {
      direction = 'desc'
    }
    setSortConfig({ key, direction })
  }

  if (!data.length) return <Skeleton className="h-80 w-full" />

  return (
    <div className="w-full">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Agent</TableHead>
            <TableHead>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => requestSort('assigned')}
                className="px-0"
              >
                Assigned
                <ArrowUpDown className="ml-2 h-4 w-4" />
              </Button>
            </TableHead>
            <TableHead>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => requestSort('resolved')}
                className="px-0"
              >
                Resolved
                <ArrowUpDown className="ml-2 h-4 w-4" />
              </Button>
            </TableHead>
            <TableHead>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => requestSort('avg_time')}
                className="px-0"
              >
                Avg. Time
                <ArrowUpDown className="ml-2 h-4 w-4" />
              </Button>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {sortedData.map((agent) => (
            <TableRow key={agent.agent_id}>
              <TableCell className="font-medium">{agent.name}</TableCell>
              <TableCell>{agent.assigned}</TableCell>
              <TableCell>
                <span className={`${agent.resolved > 20 ? 'text-green-500' : 'text-yellow-500'}`}>
                  {agent.resolved}
                </span>
              </TableCell>
              <TableCell>{formatTime(agent.avg_time)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

function formatTime(minutes: number): string {
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  return hours > 0 ? `${hours}h ${mins}m` : `${mins}m`
}