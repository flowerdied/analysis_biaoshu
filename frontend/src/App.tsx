import { Routes, Route } from 'react-router-dom';
import AppShell from '@/components/layout/AppShell';
import Dashboard from '@/pages/Dashboard';
import AnalysisDetail from '@/pages/AnalysisDetail';

export default function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/analysis/:taskId" element={<AnalysisDetail />} />
      </Route>
    </Routes>
  );
}
