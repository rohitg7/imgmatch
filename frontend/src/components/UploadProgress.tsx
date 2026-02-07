import type { BatchStatusResponse } from '../types';

interface Props {
  status: BatchStatusResponse;
}

export default function UploadProgress({ status }: Props) {
  const isComplete = status.status === 'completed' || status.status === 'completed_with_errors';
  const isFailed = status.status === 'failed';

  return (
    <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
      <div className="flex items-center justify-between mb-3">
        <h3 className="font-semibold text-gray-900">Batch: {status.batch_id.slice(0, 8)}…</h3>
        <span
          className={`text-xs px-2 py-1 rounded-full font-medium ${
            isComplete
              ? 'bg-green-100 text-green-800'
              : isFailed
                ? 'bg-red-100 text-red-800'
                : 'bg-blue-100 text-blue-800'
          }`}
        >
          {status.status}
        </span>
      </div>

      <div className="w-full bg-gray-200 rounded-full h-3 mb-3">
        <div
          className={`h-3 rounded-full transition-all duration-500 ${
            isFailed ? 'bg-red-500' : isComplete ? 'bg-green-500' : 'bg-indigo-500'
          }`}
          style={{ width: `${Math.min(status.progress_pct, 100)}%` }}
        />
      </div>

      <div className="grid grid-cols-4 gap-4 text-center text-sm">
        <div>
          <p className="text-gray-500">Total</p>
          <p className="font-semibold">{status.total}</p>
        </div>
        <div>
          <p className="text-gray-500">Completed</p>
          <p className="font-semibold text-green-600">{status.completed}</p>
        </div>
        <div>
          <p className="text-gray-500">Failed</p>
          <p className="font-semibold text-red-600">{status.failed}</p>
        </div>
        <div>
          <p className="text-gray-500">Pending</p>
          <p className="font-semibold text-yellow-600">{status.pending}</p>
        </div>
      </div>

      {status.duration_seconds != null && (
        <p className="text-xs text-gray-400 mt-3">
          Duration: {status.duration_seconds.toFixed(1)}s
        </p>
      )}

      {status.failures.length > 0 && (
        <div className="mt-4">
          <h4 className="text-sm font-medium text-red-700 mb-2">Failures:</h4>
          <ul className="text-xs text-red-600 space-y-1 max-h-32 overflow-y-auto">
            {status.failures.map((f, i) => (
              <li key={i} className="bg-red-50 px-2 py-1 rounded">
                {f.original_filename}: {f.error} ({f.stage})
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
