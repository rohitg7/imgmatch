import { useState, useEffect, useCallback } from 'react';
import client from '../api/client';
import BackdropCard from '../components/BackdropCard';
import type { BackdropListResponse, BackdropDetailResponse } from '../types';

export default function BrowsePage() {
  const [data, setData] = useState<BackdropListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<BackdropDetailResponse | null>(null);
  const pageSize = 12;

  const fetchBackdrops = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params: Record<string, string | number> = { page, page_size: pageSize };
      if (status) params.status = status;
      const res = await client.get<BackdropListResponse>('/backdrops', { params });
      setData(res.data);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Failed to load backdrops';
      setError(msg);
    } finally {
      setLoading(false);
    }
  }, [page, status]);

  useEffect(() => {
    fetchBackdrops();
  }, [fetchBackdrops]);

  const totalPages = data ? Math.ceil(data.total / pageSize) : 0;

  const showDetail = async (id: string) => {
    try {
      const res = await client.get<BackdropDetailResponse>(`/backdrops/${id}`);
      setDetail(res.data);
    } catch {
      /* ignore */
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Delete this backdrop?')) return;
    try {
      await client.delete(`/backdrops/${id}`);
      fetchBackdrops();
    } catch {
      alert('Failed to delete backdrop');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold">Browse Backdrops</h2>
        <div className="flex items-center gap-3">
          <select
            value={status}
            onChange={(e) => {
              setStatus(e.target.value);
              setPage(1);
            }}
            className="border rounded-lg px-3 py-2 text-sm bg-white"
          >
            <option value="">All Status</option>
            <option value="completed">Completed</option>
            <option value="pending">Pending</option>
            <option value="processing">Processing</option>
            <option value="failed">Failed</option>
          </select>
          {data && (
            <span className="text-sm text-gray-500">{data.total} total</span>
          )}
        </div>
      </div>

      {loading && <p className="text-gray-400">Loading…</p>}
      {error && <p className="text-red-600 text-sm">{error}</p>}

      {data && data.items.length === 0 && (
        <div className="text-center py-12 text-gray-400">
          <p className="text-4xl mb-2">🖼️</p>
          <p>No backdrops found</p>
        </div>
      )}

      {data && data.items.length > 0 && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {data.items.map((item) => (
              <BackdropCard
                key={item.id}
                id={item.id}
                filename={item.original_filename}
                status={item.status}
                metadata={item.metadata}
                onClick={() => showDetail(item.id)}
                onDelete={() => handleDelete(item.id)}
              />
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div className="flex justify-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="px-3 py-1 rounded border text-sm disabled:opacity-30 hover:bg-gray-100"
              >
                ← Prev
              </button>
              {Array.from({ length: Math.min(totalPages, 7) }, (_, i) => {
                let pageNum: number;
                if (totalPages <= 7) {
                  pageNum = i + 1;
                } else if (page <= 4) {
                  pageNum = i + 1;
                } else if (page >= totalPages - 3) {
                  pageNum = totalPages - 6 + i;
                } else {
                  pageNum = page - 3 + i;
                }
                return (
                  <button
                    key={pageNum}
                    onClick={() => setPage(pageNum)}
                    className={`px-3 py-1 rounded border text-sm ${
                      page === pageNum ? 'bg-indigo-600 text-white border-indigo-600' : 'hover:bg-gray-100'
                    }`}
                  >
                    {pageNum}
                  </button>
                );
              })}
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="px-3 py-1 rounded border text-sm disabled:opacity-30 hover:bg-gray-100"
              >
                Next →
              </button>
            </div>
          )}
        </>
      )}

      {/* Detail modal */}
      {detail && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4" onClick={() => setDetail(null)}>
          <div className="bg-white rounded-xl max-w-lg w-full max-h-[80vh] overflow-y-auto p-6" onClick={(e) => e.stopPropagation()}>
            <div className="flex justify-between items-start mb-4">
              <h3 className="font-bold text-lg">{detail.original_filename}</h3>
              <button onClick={() => setDetail(null)} className="text-gray-400 hover:text-gray-600 text-xl">&times;</button>
            </div>
            <img
              src={`/api/v1/backdrops/${detail.id}/image`}
              alt={detail.original_filename}
              className="w-full rounded-lg mb-4"
            />
            <div className="text-sm space-y-1">
              <p><strong>Status:</strong> {detail.status}</p>
              {detail.room_type && <p><strong>Room:</strong> {detail.room_type}</p>}
              {detail.wall_color && <p><strong>Wall Color:</strong> {detail.wall_color}</p>}
              {detail.wall_texture && <p><strong>Texture:</strong> {detail.wall_texture}</p>}
              {detail.lighting && <p><strong>Lighting:</strong> {detail.lighting}</p>}
              {detail.interior_style && <p><strong>Style:</strong> {detail.interior_style}</p>}
              {detail.mood && <p><strong>Mood:</strong> {detail.mood}</p>}
              {detail.room_size && <p><strong>Size:</strong> {detail.room_size}</p>}
              {detail.dominant_colors && (
                <p><strong>Colors:</strong> {detail.dominant_colors.join(', ')}</p>
              )}
              {detail.furniture && detail.furniture.length > 0 && (
                <p><strong>Furniture:</strong> {detail.furniture.join(', ')}</p>
              )}
              {detail.suggested_painting_styles && (
                <p><strong>Suggested Styles:</strong> {detail.suggested_painting_styles.join(', ')}</p>
              )}
              <p className="text-gray-400 text-xs mt-2">Created: {new Date(detail.created_at).toLocaleString()}</p>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
