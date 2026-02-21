import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer
} from 'recharts'
import { Skeleton } from '@/components/atoms/Skeleton'

type TrendChartProps = {
  data: {
    date: string
    count: number
  }[]
}

export function TrendChart({ data }: TrendChartProps) {
  if (!data?.length) return <Skeleton className="h-80 w-full" />

  return (
    <ResponsiveContainer width="100%" height={320}>
      <LineChart data={data} margin={{ top: 5, right: 30, left: 20, bottom: 5 }}>
        <CartesianGrid strokeDasharray="3 3" />
        <XAxis 
          dataKey="date" 
          tickFormatter={(value) => new Date(value).toLocaleDateString('en-US', { month: 'short', day: 'numeric' })}
        />
        <YAxis />
        <Tooltip 
          formatter={(value) => [value, 'Tickets']}
          labelFormatter={(value) => `Date: ${new Date(value).toLocaleDateString()}`}
        />
        <Legend />
        <Line 
          type="monotone" 
          dataKey="count" 
          stroke="#3b82f6" 
          strokeWidth={2} 
          dot={false} 
          activeDot={{ r: 6 }}
        />
      </LineChart>
    </ResponsiveContainer>
  )
}