import { useState, useRef, useEffect, useCallback } from 'react';
import client from '../api/client';
import UploadProgress from '../components/UploadProgress';
import type { UploadResponse, BatchStatusResponse } from '../types';

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<UploadResponse | null>(null);
  const [batchStatus, setBatchStatus] = useState<BatchStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    const f = e.dataTransfer.files[0];
    if (f) {
      setFile(f);
      setUploadResult(null);
      setBatchStatus(null);
      setError(null);
    }
  };

  const pollStatus = useCallback(async (batchId: string) => {
    try {
      const res = await client.get<BatchStatusResponse>(`/backdrops/upload/${batchId}/status`);
      setBatchStatus(res.data);
      const done = ['completed', 'completed_with_errors', 'failed'].includes(res.data.status);
      if (done && pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    } catch {
      /* ignore poll errors */
    }
  }, []);

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    setError(null);
    setUploadResult(null);
    setBatchStatus(null);

    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await client.post<UploadResponse>('/backdrops/upload', fd, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadResult(res.data);

      // Start polling
      pollStatus(res.data.batch_id);
      pollRef.current = setInterval(() => pollStatus(res.data.batch_id), 2000);
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Upload failed';
      setError(msg);
    } finally {
      setUploading(false);
    }
  };

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  return (
    <div className="space-y-6 max-w-2xl mx-auto">
      <h2 className="text-2xl font-bold">Upload Backdrops</h2>

      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        onClick={() => fileRef.current?.click()}
        className="border-2 border-dashed border-gray-300 rounded-xl p-12 text-center cursor-pointer hover:border-indigo-400 transition-colors bg-white"
      >
        {file ? (
          <div>
            <p className="text-4xl mb-2">📦</p>
            <p className="font-medium text-gray-900">{file.name}</p>
            <p className="text-sm text-gray-500">{(file.size / 1024 / 1024).toFixed(2)} MB</p>
          </div>
        ) : (
          <div className="text-gray-400">
            <p className="text-4xl mb-2">📤</p>
            <p className="font-medium">Drop a ZIP file here</p>
            <p className="text-sm">containing backdrop images (JPG, PNG, WebP)</p>
          </div>
        )}
        <input
          ref={fileRef}
          type="file"
          accept=".zip,application/zip"
          className="hidden"
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) {
              setFile(f);
              setUploadResult(null);
              setBatchStatus(null);
              setError(null);
            }
          }}
        />
      </div>

      <button
        onClick={handleUpload}
        disabled={!file || uploading}
        className="w-full bg-indigo-600 text-white px-6 py-3 rounded-lg font-medium disabled:opacity-50 hover:bg-indigo-700 transition-colors"
      >
        {uploading ? 'Uploading…' : 'Upload ZIP'}
      </button>

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}

      {uploadResult && (
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-sm text-green-800">
          <p>Batch <strong>{uploadResult.batch_id.slice(0, 8)}…</strong> created</p>
          <p>Found {uploadResult.total_images_found} files, queued {uploadResult.queued_for_processing} for processing, skipped {uploadResult.skipped}</p>
        </div>
      )}

      {batchStatus && <UploadProgress status={batchStatus} />}
    </div>
  );
}
