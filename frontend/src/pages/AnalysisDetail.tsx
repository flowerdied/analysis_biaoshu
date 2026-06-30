import { useParams } from 'react-router-dom';

export default function AnalysisDetail() {
  const { taskId } = useParams<{ taskId: string }>();
  return (
    <div>
      <h1 className="text-xl font-bold mb-4">分析详情</h1>
      <p className="text-sm text-gray-500">任务ID: {taskId}</p>
    </div>
  );
}
