import * as React from 'react';
import { Button } from '@/components/atoms/Button';
import { Card } from '@/components/atoms/Card';
import { Input } from '@/components/atoms/Input';
import { Label } from '@/components/atoms/Label';
import { Switch } from '@/components/atoms/Switch';

type SettingsSectionProps = {
  title: string;
  description: string;
  children: React.ReactNode;
};

const SettingsSection = ({ title, description, children }: SettingsSectionProps) => {
  return (
    <Card className="p-6 mb-6">
      <div className="space-y-4">
        <div>
          <h3 className="text-lg font-medium">{title}</h3>
          <p className="text-sm text-muted-foreground">{description}</p>
        </div>
        {children}
      </div>
    </Card>
  );
};

export function AdminSettings() {
  const [notificationsEnabled, setNotificationsEnabled] = React.useState(true);
  const [darkMode, setDarkMode] = React.useState(false);
  const [apiKey, setApiKey] = React.useState('');

  return (
    <div className="space-y-6">
      <SettingsSection
        title="Notifications"
        description="Configure how you receive notifications"
      >
        <div className="flex items-center justify-between">
          <Label htmlFor="notifications">Enable notifications</Label>
          <Switch
            id="notifications"
            checked={notificationsEnabled}
            onCheckedChange={setNotificationsEnabled}
          />
        </div>
      </SettingsSection>

      <SettingsSection
        title="Appearance"
        description="Customize the look and feel of the application"
      >
        <div className="flex items-center justify-between">
          <Label htmlFor="dark-mode">Dark mode</Label>
          <Switch
            id="dark-mode"
            checked={darkMode}
            onCheckedChange={setDarkMode}
          />
        </div>
      </SettingsSection>

      <SettingsSection
        title="API Keys"
        description="Manage your API keys for integrations"
      >
        <div className="space-y-2">
          <Label htmlFor="api-key">API Key</Label>
          <Input
            id="api-key"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            placeholder="Enter your API key"
          />
          <Button variant="default" className="mt-2">
            Save Changes
          </Button>
        </div>
      </SettingsSection>
    </div>
  );
}
