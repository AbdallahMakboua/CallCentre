import api from './api';

type Ticket = {
  id: string;
  subject: string;
  description: string;
  status: string;
  priority: string;
  created_at: string;
  updated_at: string;
  created_by: {
    id: string;
    name: string;
  };
  assignee?: {
    id: string;
    name: string;
  };
};

type PaginatedResponse<T> = {
  tickets: T[];
  meta: {
    current_page: number;
    total_pages: number;
    total_count: number;
  };
};

type TicketFilters = {
  status?: string;
  priority?: string;
  assignee?: string;
  search?: string;
  page?: number;
};

export const ticketsService = {
  getTickets: (filters: TicketFilters = {}) => {
    return api.get<PaginatedResponse<Ticket>>('/tickets', { params: filters })
      .then(res => res.data);
  },
  
  getTicket: (id: string) => {
    return api.get<Ticket>(`/tickets/${id}`)
      .then(res => res.data);
  },
  
  createTicket: (data: FormData) => {
    return api.post<Ticket>('/tickets', data, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    }).then(res => res.data);
  },
  
  updateTicket: (id: string, data: Partial<Ticket>) => {
    return api.patch<Ticket>(`/tickets/${id}`, data)
      .then(res => res.data);
  },
  
  assignTicket: (id: string, assigneeId: string) => {
    return api.patch<Ticket>(`/tickets/${id}/assign`, { assignee_id: assigneeId })
      .then(res => res.data);
  },
  
  changeStatus: (id: string, status: string) => {
    return api.patch<Ticket>(`/tickets/${id}/status`, { status })
      .then(res => res.data);
  }
};
