import { Input } from '../components/common/Input';
import { Badge } from '../components/common/Badge';

export function SettingsPage() {
  return (
    <div className="max-w-2xl mx-auto px-4 py-8">
      <h1 className="text-2xl font-bold text-slate-800 mb-6">Settings</h1>

      <div className="space-y-8">
        <section className="p-6 border border-slate-200 rounded-lg">
          <h2 className="text-lg font-semibold text-slate-800 mb-4">API Connection</h2>

          <div className="flex items-center gap-3 mb-6">
            <span className="text-sm font-medium text-slate-600">Status:</span>
            <Badge variant="neutral">Not connected in this demo</Badge>
          </div>

          <div className="space-y-4">
            <Input
              label="API base URL"
              value="https://api.bintu.example.com"
              disabled
              aria-describedby="api-url-help"
            />
            <Input
              label="API key"
              value="••••••••••••••••"
              disabled
              type="password"
              aria-describedby="api-key-help"
            />
          </div>

          <div className="mt-4 p-3 rounded-lg bg-slate-50 border border-slate-200">
            <p id="api-url-help" className="text-sm text-slate-600">
              For security, API credentials are managed server-side and are never stored in the browser.
            </p>
          </div>
        </section>

        <section className="p-6 border border-slate-200 rounded-lg">
          <h2 className="text-lg font-semibold text-slate-800 mb-2">About this demo</h2>
          <p className="text-sm text-slate-600 leading-relaxed">
            This is a demonstration version of Bintu with mock data. All sources and answers are simulated locally.
            In a production deployment, the backend API handles all source processing and question answering.
          </p>
        </section>
      </div>
    </div>
  );
}
