import { useQuery } from '@tanstack/react-query';
import { Button } from '@/components/atoms/Button';
import { Table } from '@/components/atoms/Table';
import { Input } from '@/components/atoms/Input';
import { Select } from '@/components/atoms/Select';
import { Skeleton } from '@/components/atoms/Skeleton';
import { Pagination } from '@/components/molecules/Pagination';
import { ticketsService } from '@/services/tickets.service';
import { TicketStatusBadge } from '@/components/molecules/TicketStatusBadge';
import { TicketPriorityBadge } from '@/components/molecules/TicketPriorityBadge';

type TicketListProps = {
  filters?: {
    status?: string;
    priority?: string;
    assignee?: string;
    search?: string;
  };
};

export const TicketList = ({ filters = {} }: TicketListProps) => {
  const { data, isLoading, isError } = useQuery({
    queryKey: ['tickets', filters],
    queryFn: () => ticketsService.getTickets(filters),
  });

  if (isError) return <div>Error loading tickets</div>;

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Tickets</h1>
        <Button>New Ticket</Button>
      </div>

      <div className="flex gap-4">
        <Input placeholder="Search tickets..." />
        <Select placeholder="Status">
          <option value="">All</option>
          <option value="new">New</option>
          <option value="in_progress">In Progress</option>
          <option value="resolved">Resolved</option>
        </Select>
        <Select placeholder="Priority">
          <option value="">All</option>
          <option value="low">Low</option>
          <option value="medium">Medium</option>
          <option value="high">High</option>
        </Select>
        <Select placeholder="Assignee">
          <option value="">All</option>
          <option value="me">Me</option>
          <option value="unassigned">Unassigned</option>
        </Select>
      </div>

      {isLoading ? (
        <div className="space-y-2">
          {[...Array(5)].map((_, i) => (
            <Skeleton key={i} className="h-12 w-full" />
          ))}
        </div>
      ) : (
        <Table>
          <Table.Header>
            <Table.Row>
              <Table.Head>ID</Table.Head>
              <Table.Head>Subject</Table.Head>
              <Table.Head>Status</Table.Head>
              <Table.Head>Priority</Table.Head>
              <Table.Head>Assignee</Table.Head>
              <Table.Head>Created</Table.Head>
            </Table.Row>
          </Table.Header>
          <Table.Body>
            {data?.tickets.map((ticket) => (
              <Table.Row key={ticket.id}>
                <Table.Cell>{ticket.id}</Table.Cell>
                <Table.Cell>{ticket.subject}</Table.Cell>
                <Table.Cell>
                  <TicketStatusBadge status={ticket.status} />
                </Table.Cell>
                <Table.Cell>
                  <TicketPriorityBadge priority={ticket.priority} />
                </Table.Cell>
                <Table.Cell>
                  {ticket.assignee?.name || 'Unassigned'}
                </Table.Cell>
                <Table.Cell>
                  {new Date(ticket.created_at).toLocaleDateString()}
                </Table.Cell>
              </Table.Row>
            ))}
          </Table.Body>
        </Table>
      )}

      {data && (
        <Pagination
          currentPage={data.meta.current_page}
          totalPages={data.meta.total_pages}
          onPageChange={(page) => console.log('Page changed:', page)}
        />
      )}
    </div>
  );
};
