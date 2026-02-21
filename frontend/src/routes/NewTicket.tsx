import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button } from '@/components/atoms/Button';
import { Input } from '@/components/atoms/Input';
import { Select } from '@/components/atoms/Select';
import { Textarea } from '@/components/atoms/Textarea';
import { FileUpload } from '@/components/molecules/FileUpload';
import { ticketsService } from '@/services/tickets.service';
import { MarkdownEditor } from '@/components/organisms/MarkdownEditor';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { zodResolver } from '@hookform/resolvers/zod';

const ticketSchema = z.object({
  subject: z.string().min(1, 'Subject is required').max(100),
  description: z.string().min(1, 'Description is required'),
  priority: z.enum(['low', 'medium', 'high']),
  category: z.string().min(1, 'Category is required'),
});

type TicketFormData = z.infer<typeof ticketSchema>;

export const NewTicket = () => {
  const navigate = useNavigate();
  const [files, setFiles] = useState<File[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<TicketFormData>({
    resolver: zodResolver(ticketSchema),
  });

  const onSubmit = async (data: TicketFormData) => {
    setIsSubmitting(true);
    try {
      const formData = new FormData();
      formData.append('subject', data.subject);
      formData.append('description', data.description);
      formData.append('priority', data.priority);
      formData.append('category', data.category);
      
      files.forEach((file) => {
        formData.append('attachments', file);
      });

      await ticketsService.createTicket(formData);
      navigate('/tickets');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold mb-6">New Ticket</h1>
      
      <form onSubmit={handleSubmit(onSubmit)} className="space-y-6">
        <div>
          <Input
            label="Subject"
            placeholder="Briefly describe your issue"
            error={errors.subject?.message}
            {...register('subject')}
          />
        </div>

        <div>
          <label className="block text-sm font-medium mb-1">Description</label>
          <MarkdownEditor 
            onChange={(value) => register('description').onChange({ target: { value } })}
            error={errors.description?.message}
          />
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <Select
              label="Priority"
              options={[
                { value: 'low', label: 'Low' },
                { value: 'medium', label: 'Medium' },
                { value: 'high', label: 'High' },
              ]}
              error={errors.priority?.message}
              {...register('priority')}
            />
          </div>
          <div>
            <Select
              label="Category"
              options={[
                { value: 'general', label: 'General' },
                { value: 'technical', label: 'Technical' },
                { value: 'billing', label: 'Billing' },
              ]}
              error={errors.category?.message}
              {...register('category')}
            />
          </div>
        </div>

        <div>
          <FileUpload 
            label="Attachments"
            onFilesChange={setFiles}
            maxFiles={5}
            maxSize={5 * 1024 * 1024} // 5MB
          />
        </div>

        <div className="flex justify-end gap-2">
          <Button 
            type="button" 
            variant="secondary" 
            onClick={() => navigate('/tickets')}
          >
            Cancel
          </Button>
          <Button 
            type="submit" 
            disabled={isSubmitting}
          >
            {isSubmitting ? 'Creating...' : 'Create Ticket'}
          </Button>
        </div>
      </form>
    </div>
  );
};
