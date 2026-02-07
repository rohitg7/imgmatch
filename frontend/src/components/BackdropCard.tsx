import type { BackdropMetadata } from '../types';

interface Props {
  id: string;
  filename: string;
  status: string;
  metadata: BackdropMetadata | null;
  rank?: number;
  score?: number;
  onClick?: () => void;
  onDelete?: () => void;
}

export default function BackdropCard({
  id,
  filename,
  status,
  metadata,
  rank,
  score,
  onClick,
  onDelete,
}: Props) {
  const statusColor: Record<string, string> = {
    completed: 'bg-green-100 text-green-800',
    pending: 'bg-yellow-100 text-yellow-800',
    processing: 'bg-blue-100 text-blue-800',
    failed: 'bg-red-100 text-red-800',
  };

  return (
    <div
      className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden hover:shadow-md transition-shadow cursor-pointer"
      onClick={onClick}
    >
      <div className="aspect-video bg-gray-100 relative">
        <img
          src={`/api/v1/backdrops/${id}/image`}
          alt={filename}
          className="w-full h-full object-cover"
          onError={(e) => {
            (e.target as HTMLImageElement).style.display = 'none';
          }}
        />
        {rank != null && (
          <div className="absolute top-2 left-2 bg-indigo-600 text-white text-xs font-bold px-2 py-1 rounded-full">
            #{rank}
          </div>
        )}
        {score != null && (
          <div className="absolute top-2 right-2 bg-black/70 text-white text-xs font-bold px-2 py-1 rounded-full">
            {(score * 100).toFixed(1)}%
          </div>
        )}
      </div>
      <div className="p-3">
        <div className="flex items-center justify-between mb-1">
          <p className="text-sm font-medium text-gray-900 truncate" title={filename}>
            {filename}
          </p>
          <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${statusColor[status] || 'bg-gray-100 text-gray-800'}`}>
            {status}
          </span>
        </div>
        {metadata && (
          <div className="text-xs text-gray-500 space-y-0.5">
            {metadata.room_type && <p>Room: {metadata.room_type}</p>}
            {metadata.interior_style && <p>Style: {metadata.interior_style}</p>}
            {metadata.mood && <p>Mood: {metadata.mood}</p>}
          </div>
        )}
        {onDelete && (
          <button
            onClick={(e) => {
              e.stopPropagation();
              onDelete();
            }}
            className="mt-2 text-xs text-red-600 hover:text-red-800 font-medium"
          >
            Delete
          </button>
        )}
      </div>
    </div>
  );
}
