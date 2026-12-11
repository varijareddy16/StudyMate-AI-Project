import { useState } from 'react';
import { ExternalLink, Globe, Search } from 'lucide-react';
import { browserApi } from '../services/api';
import type { BrowserResponse, SearchResult } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import ErrorMessage from '../components/ui/ErrorMessage';

export default function BrowserPage() {
  const [query, setQuery] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BrowserResponse | null>(null);
  const [error, setError] = useState('');

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setError('');
    setLoading(true);
    setResult(null);
    try {
      const res = await browserApi.search(query);
      setResult(res.data);
      if (!res.data.success) {
        setError(res.data.error || 'Search failed');
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Search failed');
    } finally {
      setLoading(false);
    }
  };

  const data = result?.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Learning Resources</h1>
        <p className="text-gray-500 mt-1">Search the web or scrape a URL for study material</p>
      </div>

      <form onSubmit={handleSearch} className="flex gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-400" />
          <input
            className="input pl-10"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search topic or paste a URL to scrape..."
            disabled={loading}
          />
        </div>
        <button type="submit" className="btn-primary flex items-center gap-2 whitespace-nowrap" disabled={loading || !query.trim()}>
          {loading ? <LoadingSpinner size="sm" /> : <Globe className="w-4 h-4" />}
          {loading ? 'Searching...' : 'Search'}
        </button>
      </form>

      {error && <ErrorMessage message={error} onDismiss={() => setError('')} />}

      {/* Search results */}
      {data?.type === 'search' && (
        <div className="space-y-3">
          <p className="text-sm text-gray-500">Results for: <strong>{data.query}</strong></p>
          {(data.results || []).map((item: SearchResult, i: number) => (
            <div key={i} className="card">
              <div className="flex items-start justify-between gap-3">
                <div className="flex-1 min-w-0">
                  <h3 className="font-semibold text-gray-900 mb-1">{item.title || 'Untitled'}</h3>
                  <p className="text-sm text-gray-600 mb-2">{item.snippet}</p>
                  <a href={item.url} target="_blank" rel="noopener noreferrer"
                    className="text-xs text-primary-600 hover:underline truncate block">
                    {item.url}
                  </a>
                </div>
                <a href={item.url} target="_blank" rel="noopener noreferrer"
                  className="text-gray-300 hover:text-primary-600 flex-shrink-0">
                  <ExternalLink className="w-4 h-4" />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Scraped page */}
      {data?.type === 'scrape' && (
        <div className="card">
          <div className="flex items-center justify-between mb-3">
            <h3 className="font-semibold text-gray-900">Scraped Content</h3>
            <a href={data.url} target="_blank" rel="noopener noreferrer" className="text-primary-600 hover:underline text-sm flex items-center gap-1">
              View original <ExternalLink className="w-3 h-3" />
            </a>
          </div>
          <div className="prose prose-sm max-w-none text-gray-700 whitespace-pre-wrap text-sm leading-relaxed max-h-96 overflow-y-auto">
            {data.content}
          </div>
        </div>
      )}

      {/* Empty / hint */}
      {!loading && !result && !error && (
        <div className="text-center py-16">
          <Globe className="w-12 h-12 text-gray-200 mx-auto mb-3" />
          <p className="text-sm text-gray-400">Enter a search query or paste a URL above</p>
          <p className="text-xs text-gray-300 mt-1">Powered by Firecrawl</p>
        </div>
      )}
    </div>
  );
}
