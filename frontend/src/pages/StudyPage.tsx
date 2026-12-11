import { useState } from 'react';
import { BrainCircuit, Trophy } from 'lucide-react';
import toast from 'react-hot-toast';
import { studyApi, pdfApi } from '../services/api';
import type { Quiz, QuizQuestion, Flashcard, Document } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';
import ErrorMessage from '../components/ui/ErrorMessage';
import { useEffect } from 'react';

function QuizView({ quiz, onFinish }: { quiz: Quiz; onFinish: (score: number, total: number, correct: number) => void }) {
  const [current, setCurrent] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [answered, setAnswered] = useState(false);
  const [correct, setCorrect] = useState(0);
  const [finished, setFinished] = useState(false);

  const q: QuizQuestion = quiz.questions[current];

  const handleAnswer = (opt: string) => {
    if (answered) return;
    setSelected(opt);
    setAnswered(true);
    if (opt.charAt(0) === q.correct_answer) setCorrect((c) => c + 1);
  };

  const next = () => {
    if (current + 1 >= quiz.questions.length) {
      setFinished(true);
      onFinish(Math.round((correct / quiz.questions.length) * 100), quiz.questions.length, correct);
    } else {
      setCurrent((c) => c + 1);
      setSelected(null);
      setAnswered(false);
    }
  };

  if (finished) {
    const score = Math.round((correct / quiz.questions.length) * 100);
    return (
      <div className="card text-center py-10">
        <Trophy className="w-12 h-12 text-amber-500 mx-auto mb-3" />
        <h3 className="text-xl font-bold text-gray-900">Quiz Complete!</h3>
        <p className="text-4xl font-bold text-primary-600 mt-3">{score}%</p>
        <p className="text-gray-500 mt-1">{correct} / {quiz.questions.length} correct</p>
      </div>
    );
  }

  return (
    <div className="card space-y-4">
      <div className="flex justify-between text-sm text-gray-500">
        <span>{quiz.subject} {quiz.topic ? `— ${quiz.topic}` : ''}</span>
        <span>Question {current + 1} of {quiz.questions.length}</span>
      </div>
      <p className="text-lg font-semibold text-gray-900">{q.question}</p>
      <div className="space-y-2">
        {q.options.map((opt) => {
          const letter = opt.charAt(0);
          const isCorrect = letter === q.correct_answer;
          const isSelected = opt === selected;
          let cls = 'w-full text-left px-4 py-3 rounded-lg border text-sm font-medium transition-colors ';
          if (!answered) cls += 'border-gray-200 hover:border-primary-400 hover:bg-primary-50';
          else if (isCorrect) cls += 'border-green-400 bg-green-50 text-green-700';
          else if (isSelected) cls += 'border-red-400 bg-red-50 text-red-700';
          else cls += 'border-gray-200 text-gray-500';
          return (
            <button key={opt} className={cls} onClick={() => handleAnswer(opt)} disabled={answered}>
              {opt}
            </button>
          );
        })}
      </div>
      {answered && (
        <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-sm text-blue-700">
          <strong>Explanation:</strong> {q.explanation}
        </div>
      )}
      {answered && (
        <button className="btn-primary w-full" onClick={next}>
          {current + 1 >= quiz.questions.length ? 'Finish Quiz' : 'Next Question →'}
        </button>
      )}
    </div>
  );
}

function FlashcardView({ cards }: { cards: Flashcard[] }) {
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  if (!cards.length) return <p className="text-gray-400 text-center py-8">No flashcards generated.</p>;

  const card = cards[index];
  return (
    <div className="space-y-4">
      <div
        className="card cursor-pointer select-none min-h-48 flex flex-col items-center justify-center text-center"
        onClick={() => setFlipped(!flipped)}
      >
        <p className="text-xs text-gray-400 mb-3">{flipped ? 'Answer' : 'Question'} — click to flip</p>
        <p className="text-xl font-semibold text-gray-900">{flipped ? card.back : card.front}</p>
        {flipped && card.hint && <p className="text-sm text-gray-400 mt-3">💡 {card.hint}</p>}
      </div>
      <div className="flex items-center justify-between">
        <button className="btn-secondary" onClick={() => { setIndex((i) => Math.max(0, i - 1)); setFlipped(false); }} disabled={index === 0}>← Previous</button>
        <span className="text-sm text-gray-500">{index + 1} / {cards.length}</span>
        <button className="btn-secondary" onClick={() => { setIndex((i) => Math.min(cards.length - 1, i + 1)); setFlipped(false); }} disabled={index === cards.length - 1}>Next →</button>
      </div>
    </div>
  );
}

export default function StudyPage() {
  const [mode, setMode] = useState<'quiz' | 'flashcards'>('quiz');
  const [subject, setSubject] = useState('');
  const [topic, setTopic] = useState('');
  const [documentId, setDocumentId] = useState('');
  const [numQ, setNumQ] = useState(5);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [quiz, setQuiz] = useState<Quiz | null>(null);
  const [flashcards, setFlashcards] = useState<Flashcard[]>([]);
  const [documents, setDocuments] = useState<Document[]>([]);

  useEffect(() => {
    pdfApi.listDocuments().then((res) => setDocuments(res.data.documents || [])).catch(() => {});
  }, []);

  const handleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim()) return;
    setError('');
    setLoading(true);
    setQuiz(null);
    setFlashcards([]);
    try {
      if (mode === 'quiz') {
        const res = await studyApi.generateQuiz({ subject, topic: topic || undefined, document_id: documentId || undefined, num_questions: numQ });
        if (res.data.message && !res.data.questions?.length) {
          setError(res.data.message);
        } else {
          setQuiz(res.data);
        }
      } else {
        const res = await studyApi.generateFlashcards({ subject, topic: topic || undefined, document_id: documentId || undefined, num_cards: 10 });
        setFlashcards(res.data.flashcards || []);
      }
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Generation failed');
    } finally {
      setLoading(false);
    }
  };

  const handleQuizFinish = async (score: number, total: number, correct: number) => {
    try {
      await studyApi.saveQuizResult({ subject, topic: topic || undefined, score, total_questions: total, correct_questions: correct });
      toast.success(`Quiz saved! Score: ${score}%`);
    } catch { /* non-critical */ }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Study & Quizzes</h1>
        <p className="text-gray-500 mt-1">Generate AI-powered quizzes and flashcards</p>
      </div>

      {/* Mode selector */}
      <div className="flex gap-2">
        {(['quiz', 'flashcards'] as const).map((m) => (
          <button
            key={m}
            onClick={() => { setMode(m); setQuiz(null); setFlashcards([]); }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors capitalize ${
              mode === m ? 'bg-primary-600 text-white' : 'bg-white text-gray-600 border border-gray-200 hover:bg-gray-50'
            }`}
          >
            {m === 'quiz' ? '📝 Quiz' : '🃏 Flashcards'}
          </button>
        ))}
      </div>

      {/* Config form */}
      <form onSubmit={handleGenerate} className="card space-y-4">
        <h2 className="font-semibold text-gray-900 flex items-center gap-2">
          <BrainCircuit className="w-4 h-4 text-primary-600" />
          Generate {mode === 'quiz' ? 'Quiz' : 'Flashcards'}
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Subject *</label>
            <input className="input" value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="e.g. Biology, Python, History" required />
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-700 mb-1">Topic (optional)</label>
            <input className="input" value={topic} onChange={(e) => setTopic(e.target.value)} placeholder="e.g. Photosynthesis" />
          </div>
          {documents.length > 0 && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Source Document (optional)</label>
              <select className="input" value={documentId} onChange={(e) => setDocumentId(e.target.value)}>
                <option value="">None — use AI knowledge</option>
                {documents.map((d) => (
                  <option key={d.id} value={d.id}>{d.filename}</option>
                ))}
              </select>
            </div>
          )}
          {mode === 'quiz' && (
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Number of questions</label>
              <select className="input" value={numQ} onChange={(e) => setNumQ(Number(e.target.value))}>
                {[3, 5, 8, 10].map((n) => <option key={n} value={n}>{n} questions</option>)}
              </select>
            </div>
          )}
        </div>
        {error && <ErrorMessage message={error} onDismiss={() => setError('')} />}
        <button type="submit" className="btn-primary flex items-center gap-2" disabled={loading || !subject.trim()}>
          {loading ? <LoadingSpinner size="sm" /> : null}
          {loading ? 'Generating...' : `Generate ${mode === 'quiz' ? 'Quiz' : 'Flashcards'}`}
        </button>
      </form>

      {/* Results */}
      {quiz && <QuizView quiz={quiz} onFinish={handleQuizFinish} />}
      {flashcards.length > 0 && <FlashcardView cards={flashcards} />}
    </div>
  );
}
