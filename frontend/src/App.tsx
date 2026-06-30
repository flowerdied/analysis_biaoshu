import { Routes, Route } from 'react-router-dom';
import AppShell from '@/components/layout/AppShell';
import Dashboard from '@/pages/Dashboard';
import AnalysisDetail from '@/pages/AnalysisDetail';
import SelfAudit from '@/pages/SelfAudit';

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analysis/:taskId" element={<AnalysisDetail />} />
        <Route path="/self-audit" element={<SelfAudit />} />
        <Route path="/self-audit/:taskId" element={<SelfAudit />} />
      </Route>
    </Routes>
  );
}
