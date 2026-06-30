export default function ReportSummary({ hit, wrong, missed, conflicts }: {
  hit: number; wrong: number; missed: number; conflicts: number;
}) {
  const items = [
    { label: '✅ 已命中', value: hit, color: 'bg-green-50 text-green-700 border-green-200' },
    { label: '❌ 已标记错误', value: wrong, color: 'bg-red-50 text-red-700 border-red-200' },
    { label: '⚠️ 遗漏待补充', value: missed, color: 'bg-yellow-50 text-yellow-700 border-yellow-200' },
    { label: '⚡ 冲突', value: conflicts, color: 'bg-gray-50 text-gray-700 border-gray-200' },
  ];
  return (
    <div className="grid grid-cols-4 gap-3 mb-6">
      {items.map(item => (
        <div key={item.label} className={`border rounded-lg p-3 text-center ${item.color}`}>
          <div className="text-2xl font-bold">{item.value}</div>
          <div className="text-xs mt-0.5">{item.label}</div>
        </div>
      ))}
    </div>
  );
}
