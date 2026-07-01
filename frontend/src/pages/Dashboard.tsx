import TaskList from '@/components/dashboard/TaskList';
import UploadDialog from '@/components/dashboard/UploadDialog';
import DimensionLibrary from '@/components/dimensions/DimensionLibrary';
import ExperiencePanel from '@/components/analysis/ExperiencePanel';

export default function Dashboard() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-800">📋 分析历史</h2>
          <UploadDialog />
        </div>
        <TaskList />
      </div>
      <div className="space-y-6">
        <DimensionLibrary />
        <ExperiencePanel />
      </div>
    </div>
  );
}
