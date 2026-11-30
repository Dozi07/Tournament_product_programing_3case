import { Navigate, createBrowserRouter } from 'react-router-dom'
import { AppLayout } from './layout/AppLayout'
import { ImportPage } from '../features/imports/ImportPage'
import { RunPage } from '../features/imports/RunPage'
import { DealsPage } from '../features/deals/DealsPage'
import { DealDetailPage } from '../features/deals/DealDetailPage'
import { SourceRowPage } from '../features/deals/SourceRowPage'
import { AnomaliesPage } from '../features/anomalies/AnomaliesPage'
import { AnomalyDetailPage } from '../features/anomalies/AnomalyDetailPage'
import { ReportPage } from '../features/reports/ReportPage'

export const router = createBrowserRouter([
  {
    element: <AppLayout />,
    children: [
      { index: true, element: <Navigate to="/import" replace /> },
      { path: 'import', element: <ImportPage /> },
      { path: 'runs/:runId', element: <RunPage /> },
      { path: 'runs/:runId/deals', element: <DealsPage /> },
      { path: 'runs/:runId/deals/:dealId', element: <DealDetailPage /> },
      { path: 'runs/:runId/rows/:rowId', element: <SourceRowPage /> },
      { path: 'runs/:runId/anomalies', element: <AnomaliesPage /> },
      { path: 'runs/:runId/anomalies/:anomalyId', element: <AnomalyDetailPage /> },
      { path: 'runs/:runId/report', element: <ReportPage /> },
    ],
  },
])
