import { Link } from 'react-router-dom';
import TaskList from '@/components/dashboard/TaskList';
import UploadDialog from '@/components/dashboard/UploadDialog';
import DimensionLibrary from '@/components/dimensions/DimensionLibrary';
import { Button } from '@/components/ui/button';

export default function Dashboard() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-800">📋 分析历史</h2>
          <div className="flex items-center gap-2">
            <Link to="/self-audit">
              <Button variant="outline">自资质审验</Button>
            </Link>
            <UploadDialog />
          </div>
        </div>
        <TaskList />
      </div>
      <div>
        <DimensionLibrary />
      </div>
    </div>
  );
}
