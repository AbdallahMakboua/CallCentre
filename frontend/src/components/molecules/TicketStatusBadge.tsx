import { cn } from '@/lib/utils';

type StatusBadgeProps = {
  status: string;
  className?: string;
};

export const TicketStatusBadge = ({ status, className }: StatusBadgeProps) => {
  const statusConfig = {
    new: {
      text: 'New',
      color: 'bg-purple-500 text-white',
    },
    in_progress: {
      text: 'In Progress',
      color: 'bg-blue-500 text-white',
    },
    resolved: {
      text: 'Resolved',
      color: 'bg-green-500 text-white',
    },
    closed: {
      text: 'Closed',
      color: 'bg-gray-500 text-white',
    },
    reopened: {
      text: 'Reopened',
      color: 'bg-red-500 text-white',
    },
  };

  const config = statusConfig[status as keyof typeof statusConfig] || {
    text: status,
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
