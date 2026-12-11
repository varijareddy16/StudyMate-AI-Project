import { useEffect, useState } from 'react';
import { BookOpen, Flame, Target, TrendingUp, AlertTriangle } from 'lucide-react';
import { studyApi } from '../services/api';
import type { DashboardData } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import ErrorMessage from '../components/ui/ErrorMessage';

function StatCard({ icon: Icon, label, value, sub, color }: {
  icon: any; label: string; value: string | number; sub?: string; color: string;
}) {
  return (
    <div className="card">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-gray-500 mb-1">{label}</p>
          <p className="text-2xl font-bold text-gray-900">{value}</p>
          {sub && <p className="text-xs text-gray-400 mt-1">{sub}</p>}
        </div>
        <div className={`w-10 h-10 ${color} rounded-lg flex items-center justify-center`}>
          <Icon className="w-5 h-5 text-white" />
        </div>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    studyApi.getDashboard()
      .then((res) => setData(res.data))
      .catch((err) => setError(err.response?.data?.detail || 'Failed to load dashboard'))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <LoadingSpinner size="lg" />
    </div>
  );

  if (error) return <ErrorMessage message={error} />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <p className="text-gray-500 mt-1">Your learning overview</p>
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          icon={Flame}
          label="Study Streak"
          value={`${data?.study_streak ?? 0} days`}
          sub="Keep it up!"
          color="bg-orange-500"
        />
        <StatCard
          icon={Target}
          label="Quiz Performance"
          value={`${data?.quiz_performance ?? 0}%`}
          sub={`From ${data?.total_quizzes ?? 0} quizzes`}
          color="bg-primary-600"
        />
        <StatCard
          icon={BookOpen}
          label="Study Time Today"
          value={`${data?.daily_learning_time ?? 0} min`}
          sub={`Goal: ${data?.today_goal ?? 120} min`}
          color="bg-green-500"
        />
        <StatCard
          icon={TrendingUp}
          label="Subjects"
          value={data?.subjects?.length ?? 0}
          sub="Active subjects"
          color="bg-purple-500"
        />
      </div>

      {/* Daily goal progress */}
      {(data?.today_goal ?? 0) > 0 && (
        <div className="card">
          <h2 className="font-semibold text-gray-900 mb-3">Today's Goal</h2>
          <div className="flex items-center gap-3">
            <div className="flex-1 bg-gray-100 rounded-full h-3">
              <div
                className="bg-primary-600 h-3 rounded-full transition-all"
                style={{ width: `${Math.min(100, ((data?.daily_learning_time ?? 0) / (data?.today_goal ?? 120)) * 100)}%` }}
              />
            </div>
            <span className="text-sm font-medium text-gray-700">
              {data?.daily_learning_time ?? 0} / {data?.today_goal ?? 120} min
            </span>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Subjects */}
        <div className="card">
          <h2 className="font-semibold text-gray-900 mb-4">Subjects</h2>
          {!data?.subjects?.length ? (
            <p className="text-sm text-gray-400 py-4 text-center">No subjects tracked yet. Take a quiz to get started.</p>
          ) : (
            <div className="space-y-3">
              {data.subjects.map((s) => (
                <div key={s.id}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="font-medium text-gray-700">{s.subject}</span>
                    <span className="text-gray-400">{s.completion_pct}%</span>
                  </div>
                  <div className="bg-gray-100 rounded-full h-2">
                    <div
                      className="bg-primary-500 h-2 rounded-full"
                      style={{ width: `${s.completion_pct}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Weak topics */}
        <div className="card">
          <div className="flex items-center gap-2 mb-4">
            <AlertTriangle className="w-4 h-4 text-amber-500" />
            <h2 className="font-semibold text-gray-900">Weak Topics</h2>
          </div>
          {!data?.weak_topics?.length ? (
            <p className="text-sm text-gray-400 py-4 text-center">No weak topics identified yet. Take more quizzes to track performance.</p>
          ) : (
            <div className="space-y-2">
              {data.weak_topics.map((t, i) => (
                <div key={i} className="flex items-center justify-between p-3 bg-amber-50 rounded-lg border border-amber-100">
                  <span className="text-sm font-medium text-gray-700">{t.topic}</span>
                  <span className="badge bg-amber-100 text-amber-700">{t.avg_score}%</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
