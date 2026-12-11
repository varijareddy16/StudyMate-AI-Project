import { useEffect, useState } from 'react';
import { Calendar, Check, Plus, Sparkles, Trash2 } from 'lucide-react';
import toast from 'react-hot-toast';
import { plannerApi } from '../services/api';
import type { Task, Priority } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import ErrorMessage from '../components/ui/ErrorMessage';
import EmptyState from '../components/ui/EmptyState';

const priorityColors: Record<Priority, string> = {
  high: 'bg-red-100 text-red-700',
  medium: 'bg-amber-100 text-amber-700',
  low: 'bg-green-100 text-green-700',
};

export default function PlannerPage() {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showForm, setShowForm] = useState(false);
  const [nlInput, setNlInput] = useState('');
  const [creating, setCreating] = useState(false);
  const [filterCompleted, setFilterCompleted] = useState<boolean | undefined>(false);

  const fetchTasks = () => {
    setLoading(true);
    plannerApi.listTasks({ completed: filterCompleted })
      .then((res) => setTasks(res.data.tasks))
      .catch((err) => setError(err.response?.data?.detail || 'Failed to load tasks'))
      .finally(() => setLoading(false));
  };

  useEffect(() => { fetchTasks(); }, [filterCompleted]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!nlInput.trim()) return;
    setCreating(true);
    try {
      const res = await plannerApi.createTask({ natural_language: nlInput });
      setTasks((prev) => [res.data.task, ...prev]);
      setNlInput('');
      setShowForm(false);
      toast.success('Task created!');
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to create task');
    } finally {
      setCreating(false);
    }
  };

  const handleToggle = async (task: Task) => {
    try {
      await plannerApi.updateTask(task.id, { completed: !task.completed });
      setTasks((prev) => prev.map((t) => t.id === task.id ? { ...t, completed: !t.completed } : t));
    } catch {
      toast.error('Failed to update task');
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await plannerApi.deleteTask(id);
      setTasks((prev) => prev.filter((t) => t.id !== id));
      toast.success('Task deleted');
    } catch {
      toast.error('Failed to delete task');
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Study Planner</h1>
          <p className="text-gray-500 mt-1">Manage your tasks and deadlines</p>
        </div>
        <button onClick={() => setShowForm(!showForm)} className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" />
          Add Task
        </button>
      </div>

      {showForm && (
        <div className="card">
          <div className="flex items-center gap-2 mb-3">
            <Sparkles className="w-4 h-4 text-primary-600" />
            <h2 className="font-semibold text-gray-900">Add with AI</h2>
          </div>
          <p className="text-sm text-gray-500 mb-3">Describe your task in plain English — AI will parse the details.</p>
          <form onSubmit={handleCreate} className="flex gap-3">
            <input
              className="input flex-1"
              value={nlInput}
              onChange={(e) => setNlInput(e.target.value)}
              placeholder='e.g. "Study for Physics exam next Friday, high priority"'
              disabled={creating}
            />
            <button type="submit" className="btn-primary flex items-center gap-2 whitespace-nowrap" disabled={creating || !nlInput.trim()}>
              {creating ? <LoadingSpinner size="sm" /> : null}
              {creating ? 'Creating...' : 'Create'}
            </button>
          </form>
        </div>
      )}

      {/* Filter */}
      <div className="flex gap-2">
        {[
          { label: 'Pending', value: false },
          { label: 'Completed', value: true },
          { label: 'All', value: undefined },
        ].map(({ label, value }) => (
          <button
            key={label}
            onClick={() => setFilterCompleted(value)}
            className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
              filterCompleted === value ? 'bg-primary-600 text-white' : 'bg-white text-gray-600 border border-gray-200 hover:bg-gray-50'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && <ErrorMessage message={error} onDismiss={() => setError('')} />}

      {loading ? (
        <div className="flex justify-center py-16"><LoadingSpinner size="lg" /></div>
      ) : tasks.length === 0 ? (
        <EmptyState
          icon={Calendar}
          title="No tasks yet"
          description='Add a task above using natural language like "Review Chapter 5 by Thursday"'
        />
      ) : (
        <div className="space-y-3">
          {tasks.map((task) => (
            <div key={task.id} className={`card flex items-start gap-4 ${task.completed ? 'opacity-60' : ''}`}>
              <button
                onClick={() => handleToggle(task)}
                className={`w-5 h-5 rounded-full border-2 flex items-center justify-center flex-shrink-0 mt-0.5 transition-colors ${
                  task.completed ? 'bg-green-500 border-green-500 text-white' : 'border-gray-300 hover:border-primary-500'
                }`}
              >
                {task.completed && <Check className="w-3 h-3" />}
              </button>
              <div className="flex-1 min-w-0">
                <p className={`font-medium text-gray-900 ${task.completed ? 'line-through' : ''}`}>{task.task}</p>
                {task.subject && <p className="text-sm text-gray-500 mt-0.5">{task.subject}</p>}
                {task.due_date && (
                  <p className="text-xs text-gray-400 mt-1">
                    Due: {new Date(task.due_date).toLocaleString()}
                  </p>
                )}
              </div>
              <div className="flex items-center gap-2">
                <span className={`badge ${priorityColors[task.priority]}`}>{task.priority}</span>
                <button onClick={() => handleDelete(task.id)} className="text-gray-300 hover:text-red-500 transition-colors">
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
