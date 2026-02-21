import { AdminUsers } from '@/components/organisms/AdminUsers';
import { AdminSettings } from '@/components/organisms/AdminSettings';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/atoms/Tabs';

export default function Admin() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold">Admin Portal</h1>
      <Tabs defaultValue="users" className="w-full">
        <TabsList>
          <TabsTrigger value="users">User Management</TabsTrigger>
          <TabsTrigger value="settings">Settings</TabsTrigger>
        </TabsList>
        <TabsContent value="users">
          <AdminUsers />
        </TabsContent>
        <TabsContent value="settings">
          <AdminSettings />
        </TabsContent>
      </Tabs>
    </div>
  );
}
