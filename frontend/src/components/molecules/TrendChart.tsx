interface TrendData {
  date: string
  count: number
}

interface TrendChartProps {
  data: TrendData[]
}

export function TrendChart({ data }: TrendChartProps) {
  if (!data || data.length === 0) {
    return (
      <div className="h-80 flex items-center justify-center text-gray-400">
        No data available
      </div>
    )
  }

  // Simple bar chart visualization
  const maxCount = Math.max(...data.map(d => d.count))
  
  return (
    <div className="h-80 flex items-end gap-2 p-4">
      {data.map((item, index) => {
        const height = (item.count / maxCount) * 100
        return (
          <div key={index} className="flex-1 flex flex-col items-center gap-2">
            <div 
              className="w-full bg-primary-600 rounded-t"
              style={{ height: `${height}%` }}
              title={`${item.date}: ${item.count} tickets`}
            />
            <span className="text-xs text-gray-500 transform -rotate-45 origin-top-left">
              {new Date(item.date).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
            </span>
          </div>
        )
      })}
    </div>
  )
}
