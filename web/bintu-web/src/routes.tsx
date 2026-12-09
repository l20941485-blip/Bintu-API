import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { ResearchPage } from './pages/ResearchPage';
import { SourceDetailPage } from './pages/SourceDetailPage';
import { SettingsPage } from './pages/SettingsPage';

export const router = createBrowserRouter([
  {
    element: <AppShell />,
    children: [
      {
        path: '/',
        element: <ResearchPage />,
      },
      {
        path: '/sources/:sourceId',
        element: <SourceDetailPage />,
      },
      {
        path: '/settings',
        element: <SettingsPage />,
      },
    ],
  },
]);
