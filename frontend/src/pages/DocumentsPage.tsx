import { useEffect, useRef, useState } from 'react';
import { FileText, Trash2, Upload } from 'lucide-react';
import toast from 'react-hot-toast';
import { pdfApi } from '../services/api';
import type { Document } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import EmptyState from '../components/ui/EmptyState';
import ErrorMessage from '../components/ui/ErrorMessage';

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / 1048576).toFixed(1)} MB`;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const fileRef = useRef<HTMLInputElement>(null);

  const fetchDocs = () => {
    setLoading(true);
    pdfApi.listDocuments()
      .then((res) => setDocuments(res.data.documents || []))
      .catch((err) => setError(err.response?.data?.detail || 'Failed to load documents'))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchDocs(); }, []);

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.endsWith('.pdf')) {
      toast.error('Only PDF files are supported');
      return;
    }
    setUploading(true);
    setError('');
    try {
      const res = await pdfApi.upload(file);
      toast.success(`${res.data.message}`);
      fetchDocs();
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Upload failed';
      setError(msg);
      toast.error(msg);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = '';
    }
  };

  const handleDelete = async (id: string, filename: string) => {
    if (!confirm(`Delete "${filename}"? This removes all associated chunks.`)) return;
    try {
      await pdfApi.deleteDocument(id);
      setDocuments((prev) => prev.filter((d) => d.id !== id));
      toast.success('Document deleted');
    } catch {
      toast.error('Failed to delete document');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Documents</h1>
          <p className="text-gray-500 mt-1">Upload PDFs to enable document-based Q&A and quizzes</p>
        </div>
        <label className="btn-primary flex items-center gap-2 cursor-pointer">
          {uploading ? <LoadingSpinner size="sm" /> : <Upload className="w-4 h-4" />}
          {uploading ? 'Uploading...' : 'Upload PDF'}
          <input ref={fileRef} type="file" accept=".pdf" className="hidden" onChange={handleUpload} disabled={uploading} />
        </label>
      </div>

      {error && <ErrorMessage message={error} onDismiss={() => setError('')} />}

      {/* Upload drop zone hint */}
      <div className="border-2 border-dashed border-gray-200 rounded-xl p-8 text-center bg-gray-50">
        <FileText className="w-8 h-8 text-gray-300 mx-auto mb-2" />
        <p className="text-sm text-gray-500">Drag and drop or click <strong>Upload PDF</strong> above</p>
        <p className="text-xs text-gray-400 mt-1">Text-based PDFs only · Max 50 MB</p>
      </div>

      {loading ? (
        <div className="flex justify-center py-8"><LoadingSpinner size="lg" /></div>
      ) : documents.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="No documents yet"
          description="Upload a PDF to start asking questions about your study material."
        />
      ) : (
        <div className="space-y-3">
          {documents.map((doc) => (
            <div key={doc.id} className="card flex items-center gap-4">
              <div className="w-10 h-10 bg-red-50 rounded-lg flex items-center justify-center flex-shrink-0">
                <FileText className="w-5 h-5 text-red-500" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-gray-900 truncate">{doc.filename}</p>
                <p className="text-xs text-gray-400 mt-0.5">
                  {formatBytes(doc.file_size)} · {doc.page_count ?? '?'} pages ·
                  Uploaded {new Date(doc.uploaded_at).toLocaleDateString()}
                </p>
              </div>
              <button onClick={() => handleDelete(doc.id, doc.filename)} className="text-gray-300 hover:text-red-500 transition-colors">
                <Trash2 className="w-4 h-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
