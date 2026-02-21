import { useQuery } from '@tanstack/react-query';
import { useParams } from 'react-router-dom';
import { Button } from '@/components/atoms/Button';
import { Card } from '@/components/atoms/Card';
import { Skeleton } from '@/components/atoms/Skeleton';
import { TicketStatusBadge } from '@/components/molecules/TicketStatusBadge';
import { TicketPriorityBadge } from '@/components/molecules/TicketPriorityBadge';
import { ticketsService } from '@/services/tickets.service';
import { Markdown } from '@/components/molecules/Markdown';
import { CommentList } from '@/components/organisms/CommentList';
import { CommentForm } from '@/components/organisms/CommentForm';
import { ActivityTimeline } from '@/components/organisms/ActivityTimeline';

export const TicketDetail = () => {
  const { id } = useParams();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['ticket', id],
    queryFn: () => ticketsService.getTicket(id!),
  });

  if (isError) return <div>Error loading ticket</div>;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2 space-y-6">
        <Card>
          <div className="flex items-start justify-between">
            <div>
              <h1 className="text-2xl font-bold">{data?.subject}</h1>
              <div className="flex items-center gap-4 mt-2">
                <TicketStatusBadge status={data?.status} />
                <TicketPriorityBadge priority={data?.priority} />
              </div>
            </div>
            <div className="flex gap-2">
              <Button variant="secondary">Assign</Button>
              <Button variant="secondary">Change Status</Button>
              <Button variant="danger">Close</Button>
            </div>
          </div>

          <div className="mt-6">
            {isLoading ? (
              <div className="space-y-2">
                <Skeleton className="h-4 w-full" />
                <Skeleton className="h-4 w-3/4" />
                <Skeleton className="h-4 w-1/2" />
              </div>
            ) : (
              <Markdown content={data?.description || ''} />
            )}
          </div>
        </Card>

        <Card>
          <h2 className="text-xl font-semibold mb-4">Comments</h2>
          <CommentList ticketId={id!} />
          <CommentForm ticketId={id!} />
        </Card>
      </div>

      <div className="space-y-6">
        <Card>
          <h2 className="text-xl font-semibold mb-4">Details</h2>
          <div className="space-y-4">
            <div>
              <p className="text-sm text-gray-500">Created By</p>
              <p>{data?.created_by.name}</p>
            </div>
            <div>
              <p className="text-sm text-gray-500">Assignee</p>
              <p>{data?.assignee?.name || 'Unassigned'}</p>
            </div>
            <div>
              <p className="text-sm text-gray-500">Created At</p>
              <p>{new Date(data?.created_at || '').toLocaleString()}</p>
            </div>
            <div>
              <p className="text-sm text-gray-500">Last Updated</p>
              <p>{new Date(data?.updated_at || '').toLocaleString()}</p>
            </div>
          </div>
        </Card>

        <Card>
          <h2 className="text-xl font-semibold mb-4">Activity</h2>
          <ActivityTimeline ticketId={id!} />
        </Card>
      </div>
    </div>
  );
};
