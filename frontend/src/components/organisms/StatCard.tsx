import { Card, CardContent, CardHeader, CardTitle } from '@/components/atoms/Card'
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/atoms/Tooltip'
import { Link } from 'react-router-dom'
import { ArrowUp, ArrowDown, AlertCircle } from 'lucide-react'

type StatCardProps = {
  title: string
  value: string | number
  tooltip?: string
  trend?: 'up' | 'down'
  warning?: boolean
  link?: string
}

export function StatCard({
  title,
  value,
  tooltip,
  trend,
  warning,
  link
}: StatCardProps) {
  const content = (
    <CardContent className="flex flex-col gap-1">
      <div className="text-3xl font-bold">{value}</div>
      {trend && (
        <div className={`inline-flex items-center text-sm ${trend === 'up' ? 'text-green-500' : 'text-red-500'}`}>
          {trend === 'up' ? <ArrowUp className="h-4 w-4" /> : <ArrowDown className="h-4 w-4" />}
          <span>2.1% from yesterday</span>
        </div>
      )}
      {warning && (
        <div className="inline-flex items-center text-sm text-yellow-500">
          <AlertCircle className="h-4 w-4" />
          <span>SLA below target</span>
        </div>
      )}
    </CardContent>
  )

  const header = (
    <CardHeader className="flex flex-row items-center justify-between pb-2">
      <CardTitle className="text-sm font-medium">{title}</CardTitle>
      {tooltip && (
        <Tooltip>
          <TooltipTrigger>
            <AlertCircle className="h-4 w-4 text-muted-foreground" />
          </TooltipTrigger>
          <TooltipContent>{tooltip}</TooltipContent>
        </Tooltip>
      )}
    </CardHeader>
  )

  return (
    <Card>
      {header}
      {link ? <Link to={link}>{content}</Link> : content}
    </Card>
  )
}