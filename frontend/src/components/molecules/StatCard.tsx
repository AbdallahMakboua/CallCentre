import { Card, CardContent, CardHeader, CardTitle } from '@/components/atoms/Card'
import { TrendingDown, TrendingUp, AlertTriangle } from 'lucide-react'
import { Link } from 'react-router-dom'

interface StatCardProps {
  title: string
  value: string | number
  tooltip?: string
  trend?: 'up' | 'down'
  warning?: boolean
  link?: string
}

export function StatCard({ title, value, tooltip, trend, warning, link }: StatCardProps) {
  const content = (
    <Card className={warning ? 'border-warning' : ''}>
      <CardHeader>
        <CardTitle className="text-sm font-medium text-gray-500 dark:text-gray-400">
          {title}
          {tooltip && (
            <span className="ml-2 text-xs text-gray-400" title={tooltip}>ⓘ</span>
          )}
        </CardTitle>
      </CardHeader>
      <CardContent>
        <div className="flex items-center justify-between">
          <p className="text-2xl font-bold text-gray-900 dark:text-gray-100">{value}</p>
          {trend === 'up' && <TrendingUp className="text-success" size={20} />}
          {trend === 'down' && <TrendingDown className="text-success" size={20} />}
          {warning && <AlertTriangle className="text-warning" size={20} />}
        </div>
      </CardContent>
    </Card>
  )

  if (link) {
    return <Link to={link}>{content}</Link>
  }

  return content
}
