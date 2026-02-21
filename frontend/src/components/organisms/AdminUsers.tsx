import { useState } from 'react';
import { Button } from '../atoms/Button';
import { Card } from '../atoms/Card';
import { Table } from '../atoms/Table';
import { Tooltip } from '../atoms/Tooltip';

type User = {
  id: string;
  name: string;
  email: string;
  role: string;
  lastActive: string;
};

export function AdminUsers() {
  const [isInviteModalOpen, setIsInviteModalOpen] = useState(false);
  const [users, setUsers] = useState<User[]>([
    {
      id: '1',
      name: 'Admin User',
      email: 'admin@example.com',
      role: 'Admin',
      lastActive: '2026-02-20',
    },
    {
      id: '2',
      name: 'Agent One',
      email: 'agent1@example.com',
      role: 'Agent',
      lastActive: '2026-02-19',
    },
  ]);

  const handleInviteUser = (email: string, role: string) => {
    // TODO: Connect to API
    const newUser: User = {
      id: Date.now().toString(),
      name: email.split('@')[0],
      email,
      role,
      lastActive: 'Never',
    };
    setUsers([...users, newUser]);
    setIsInviteModalOpen(false);
  };

  return (
    <Card className="p-4">
      <div className="flex justify-between items-center mb-4">
        <h2 className="text-xl font-semibold">User Management</h2>
        <Button onClick={() => setIsInviteModalOpen(true)}>Invite User</Button>
      </div>

      <Table
        columns={[
          { key: 'name', header: 'Name' },
          { key: 'email', header: 'Email' },
          { key: 'role', header: 'Role' },
          { key: 'lastActive', header: 'Last Active' },
          {
            key: 'actions',
            header: '',
            render: (user: User) => (
              <div className="flex gap-2">
                <Tooltip content="Edit user">
                  <Button variant="ghost" size="sm">
                    Edit
                  </Button>
                </Tooltip>
                <Tooltip content="Delete user">
                  <Button variant="ghost" size="sm" className="text-red-500">
                    Delete
                  </Button>
                </Tooltip>
              </div>
            ),
          },
        ]}
        data={users}
        aria-label="User management table"
      />

      {isInviteModalOpen && (
        <InviteUserModal
          onClose={() => setIsInviteModalOpen(false)}
          onSubmit={handleInviteUser}
        />
      )}
    </Card>
  );
}

function InviteUserModal({
  onClose,
  onSubmit,
}: {
  onClose: () => void;
  onSubmit: (email: string, role: string) => void;
}) {
  const [email, setEmail] = useState('');
  const [role, setRole] = useState('Agent');

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
      <Card className="p-6 w-full max-w-md">
        <h3 className="text-lg font-semibold mb-4">Invite New User</h3>
        <div className="space-y-4">
          <div>
            <label htmlFor="email" className="block text-sm font-medium mb-1">
              Email
            </label>
            <input
              id="email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full p-2 border rounded"
              aria-required="true"
            />
          </div>
          <div>
            <label htmlFor="role" className="block text-sm font-medium mb-1">
              Role
            </label>
            <select
              id="role"
              value={role}
              onChange={(e) => setRole(e.target.value)}
              className="w-full p-2 border rounded"
              aria-required="true"
            >
              <option value="Admin">Admin</option>
              <option value="Agent">Agent</option>
              <option value="Viewer">Viewer</option>
            </select>
          </div>
        </div>
        <div className="flex justify-end gap-2 mt-6">
          <Button variant="ghost" onClick={onClose}>
            Cancel
          </Button>
          <Button
            onClick={() => {
              onSubmit(email, role);
            }}
            disabled={!email}
          >
            Send Invite
          </Button>
        </div>
      </Card>
    </div>
  );
}