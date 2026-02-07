import { useState } from 'react';
import client from '../api/client';

export default function ExportPage() {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);

  const handleExport = async () => {
    setLoading(true);
    setError(null);
    setSuccess(false);
    try {
      const res = await client.get('/backdrops/export', { responseType: 'blob' });
      const url = URL.createObjectURL(res.data);
      const a = document.createElement('a');
      a.href = url;
      const disposition = res.headers['content-disposition'];
      const filename = disposition
        ? disposition.split('filename=')[1]?.replace(/"/g, '') || 'backdrops-export.zip'
        : 'backdrops-export.zip';
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setSuccess(true);
    } catch {
      setError('Export failed. There may be no completed backdrops to export.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-md mx-auto text-center space-y-6">
      <h2 className="text-2xl font-bold">Export Backdrops</h2>
      <p className="text-gray-600">
        Download a ZIP archive containing all completed backdrop images and a JSON manifest with metadata.
      </p>

      <button
        onClick={handleExport}
        disabled={loading}
        className="w-full bg-indigo-600 text-white px-6 py-4 rounded-xl font-medium disabled:opacity-50 hover:bg-indigo-700 transition-colors text-lg"
      >
        {loading ? '⏳ Preparing export…' : '💾 Download Export ZIP'}
      </button>

      {success && (
        <div className="bg-green-50 border border-green-200 rounded-lg p-4 text-green-700 text-sm">
          ✅ Export downloaded successfully!
        </div>
      )}

      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700 text-sm">
          {error}
        </div>
      )}
    </div>
  );
}
