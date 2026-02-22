interface AgentPerformance {
  agent_id: string
  name: string
  assigned: number
  resolved: number
  avg_time: number
}

interface AgentLeaderboardProps {
  data: AgentPerformance[]
}

export function AgentLeaderboard({ data }: AgentLeaderboardProps) {
  if (!data || data.length === 0) {
    return (
      <div className="h-80 flex items-center justify-center text-gray-400">
        No agents data available
      </div>
    )
  }

  return (
    <div className="h-80 overflow-y-auto">
      <table className="w-full">
        <thead className="bg-gray-50 dark:bg-gray-800 sticky top-0">
          <tr>
            <th className="px-4 py-2 text-left text-xs font-medium text-gray-500 uppercase">Agent</th>
            <th className="px-4 py-2 text-right text-xs font-medium text-gray-500 uppercase">Assigned</th>
            <th className="px-4 py-2 text-right text-xs font-medium text-gray-500 uppercase">Resolved</th>
            <th className="px-4 py-2 text-right text-xs font-medium text-gray-500 uppercase">Avg Time</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
          {data.map((agent) => {
            const resolveRate = agent.assigned > 0 
              ? Math.round((agent.resolved / agent.assigned) * 100) 
              : 0
            
            return (
              <tr key={agent.agent_id} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                <td className="px-4 py-3 text-sm font-medium text-gray-900 dark:text-gray-100">
                  {agent.name}
                </td>
                <td className="px-4 py-3 text-sm text-right text-gray-500">
                  {agent.assigned}
                </td>
                <td className="px-4 py-3 text-sm text-right">
                  <span className={resolveRate >= 80 ? 'text-success' : 'text-gray-500'}>
                    {agent.resolved} ({resolveRate}%)
                  </span>
                </td>
                <td className="px-4 py-3 text-sm text-right text-gray-500">
                  {Math.round(agent.avg_time)}m
                </td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
