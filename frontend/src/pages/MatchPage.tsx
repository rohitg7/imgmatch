import { useState, useRef } from 'react';
import client from '../api/client';
import BackdropCard from '../components/BackdropCard';
import type { MatchResponse, BackdropDetailResponse } from '../types';

export default function MatchPage() {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [topN, setTopN] = useState(5);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<MatchResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<BackdropDetailResponse | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const handleFile = (f: File) => {
    setFile(f);
    setPreview(URL.createObjectURL(f));
    setResult(null);
    setError(null);
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) handleFile(f);
  };

  const handleMatch = async () => {
    if (!file) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const fd = new FormData();
      fd.append('painting_file', file);
      fd.append('top_n', String(topN));
      fd.append('include_metadata', 'true');
      const res = await client.post<MatchResponse>('/match', fd);
      setResult(res.data);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Match request failed';
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  const showDetail = async (id: string) => {
    try {
      const res = await client.get<BackdropDetailResponse>(`/backdrops/${id}`);
      setDetail(res.data);
    } catch {
      /* ignore */
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold">Find Matching Backdrops</h2>

      <div className="grid md:grid-cols-2 gap-6">
        {/* Upload area */}
        <div>
          <div
            onDrop={handleDrop}
            onDragOver={(e) => e.preventDefault()}
            onClick={() => fileRef.current?.click()}
            className="border-2 border-dashed border-gray-300 rounded-xl p-8 text-center cursor-pointer hover:border-indigo-400 transition-colors bg-white"
          >
            {preview ? (
              <img src={preview} alt="Painting preview" className="max-h-64 mx-auto rounded-lg" />
            ) : (
              <div className="text-gray-400">
                <p className="text-4xl mb-2">🖼️</p>
                <p className="font-medium">Drop a painting image here</p>
                <p className="text-sm">or click to select</p>
              </div>
            )}
            <input
              ref={fileRef}
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleFile(f);
              }}
            />
          </div>

          <div className="mt-4 flex items-center gap-4">
            <label className="text-sm text-gray-600">
              Top N:
              <input
                type="number"
                min={1}
                max={50}
                value={topN}
                onChange={(e) => setTopN(Number(e.target.value))}
                className="ml-2 w-16 border rounded px-2 py-1 text-sm"
              />
            </label>
            <button
              onClick={handleMatch}
              disabled={!file || loading}
              className="flex-1 bg-indigo-600 text-white px-6 py-2 rounded-lg font-medium disabled:opacity-50 hover:bg-indigo-700 transition-colors"
            >
              {loading ? 'Matching…' : 'Find Matches'}
            </button>
          </div>
        </div>

        {/* Results summary */}
        <div className="bg-white rounded-xl border border-gray-200 p-6">
          <h3 className="font-semibold text-gray-900 mb-3">Results</h3>
          {loading && <p className="text-gray-400">Searching backdrops…</p>}
          {error && <p className="text-red-600 text-sm">{error}</p>}
          {result && (
            <div className="text-sm text-gray-600 space-y-1">
              <p>Searched <strong>{result.total_backdrops_searched}</strong> backdrops</p>
              <p>Processing time: <strong>{result.processing_time_ms}ms</strong></p>
              <p>Found <strong>{result.results.length}</strong> matches</p>
              <p>Tier: {result.tier} {result.llm_reranked && '(LLM re-ranked)'}</p>
            </div>
          )}
          {!loading && !error && !result && (
            <p className="text-gray-400 text-sm">Upload a painting to see matches</p>
          )}
        </div>
      </div>

      {/* Match results grid */}
      {result && result.results.length > 0 && (
        <div>
          <h3 className="text-lg font-semibold mb-4">Matched Backdrops</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {result.results.map((r) => (
              <BackdropCard
                key={r.backdrop_id}
                id={r.backdrop_id}
                filename={r.backdrop_id.slice(0, 8)}
                status="completed"
                metadata={r.metadata}
                rank={r.rank}
                score={r.score}
                onClick={() => showDetail(r.backdrop_id)}
              />
            ))}
          </div>
        </div>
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
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
