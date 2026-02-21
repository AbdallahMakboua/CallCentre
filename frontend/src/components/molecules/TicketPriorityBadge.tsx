import { cn } from '@/lib/utils';

type PriorityBadgeProps = {
  priority: string;
  className?: string;
};

export const TicketPriorityBadge = ({ priority, className }: PriorityBadgeProps) => {
  const priorityConfig = {
    low: {
      text: 'Low',
      color: 'bg-green-500 text-white',
    },
    medium: {
      text: 'Medium',
      color: 'bg-yellow-500 text-white',
    },
    high: {
      text: 'High',
      color: 'bg-red-500 text-white',
    },
  };

  const config = priorityConfig[priority as keyof typeof priorityConfig] || {
    text: priority,
    color: 'bg-gray-200 text-gray-800',
  };

  return (
    <span
      className={cn(
        'inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium',
        config.color,
        className
      )}
    >
      {config.text}
    </span>
  );
};
