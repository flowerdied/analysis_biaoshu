export default function Dashboard() {
  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
      <div className="lg:col-span-2">
        <h2 className="text-lg font-semibold text-gray-800 mb-4">📋 分析历史</h2>
        <p className="text-sm text-gray-400">加载中...</p>
      </div>
      <div>
        <div className="bg-white rounded-lg border p-4">
          <h2 className="text-lg font-semibold mb-4">🗂️ 维度规则库</h2>
          <p className="text-sm text-gray-400">加载中...</p>
        </div>
      </div>
    </div>
  );
}
