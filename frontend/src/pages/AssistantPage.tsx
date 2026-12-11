import { useEffect, useRef, useState } from 'react';
import { Bot, Send, User } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { chatApi } from '../services/api';
import type { ChatMessage } from '../types';
import LoadingSpinner from '../components/ui/LoadingSpinner';

// Agent label colours
const AGENT_COLOURS: Record<string, string> = {
  qa:           'bg-blue-100 text-blue-700',
  planner:      'bg-purple-100 text-purple-700',
  study:        'bg-green-100 text-green-700',
  browser:      'bg-orange-100 text-orange-700',
  notification: 'bg-red-100 text-red-700',
  pdf:          'bg-pink-100 text-pink-700',
};

function Message({ msg }: { msg: ChatMessage }) {
  const isUser = msg.role === 'user';

  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      {/* Avatar */}
      <div className={`w-8 h-8 rounded-full flex items-center justify-center flex-shrink-0 mt-1 ${
        isUser ? 'bg-primary-600' : 'bg-gray-200'
      }`}>
        {isUser
          ? <User className="w-4 h-4 text-white" />
          : <Bot className="w-4 h-4 text-gray-600" />
        }
      </div>

      {/* Bubble + metadata */}
      <div className={`max-w-2xl flex flex-col gap-1 ${isUser ? 'items-end' : 'items-start'}`}>
        <div className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
          isUser
            ? 'bg-primary-600 text-white rounded-tr-sm'
            : 'bg-white border border-gray-200 text-gray-800 rounded-tl-sm'
        }`}>
          {isUser ? (
            // User messages — plain text
            <p>{msg.content}</p>
          ) : (
            // Assistant messages — render markdown
            <div className="prose prose-sm max-w-none
              prose-headings:font-semibold prose-headings:text-gray-900
              prose-p:my-1 prose-ul:my-1 prose-li:my-0.5
              prose-a:text-primary-600 prose-a:no-underline hover:prose-a:underline
              prose-strong:text-gray-900 prose-code:text-primary-700
              prose-code:bg-primary-50 prose-code:px-1 prose-code:rounded">
              <ReactMarkdown>{msg.content}</ReactMarkdown>
            </div>
          )}
        </div>

        {/* Agent badges */}
        {msg.agents_used && msg.agents_used.length > 0 && (
          <div className="flex gap-1 flex-wrap">
            {msg.agents_used.map((a) => (
              <span
                key={a}
                className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                  AGENT_COLOURS[a] ?? 'bg-gray-100 text-gray-500'
                }`}
              >
                {a}
              </span>
            ))}
          </div>
        )}

        <span className="text-xs text-gray-400">
          {msg.timestamp.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>
    </div>
  );
}

const SUGGESTIONS = [
  'What tasks do I have due this week?',
  'Generate a 5-question quiz on Biology',
  'Show my study dashboard',
  'Search for Python data structures resources',
];

export default function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: '0',
      role: 'assistant',
      content:
        "👋 Hi! I'm your **StudyMate AI** assistant.\n\n" +
        "I can help you:\n" +
        "- 📋 Manage study tasks and deadlines\n" +
        "- 📝 Generate quizzes and flashcards\n" +
        "- ❓ Answer questions from your uploaded PDFs\n" +
        "- 🌐 Search the web for learning resources\n" +
        "- 📊 Review your study progress\n\n" +
        "What would you like to do?",
      timestamp: new Date(),
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const send = async (text: string) => {
    if (!text.trim() || loading) return;

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: text,
      timestamp: new Date(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await chatApi.send(text);
      const assistantMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: res.data.response,
        timestamp: new Date(),
        agents_used: res.data.agents_used,
      };
      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err: any) {
      setMessages((prev) => [
        ...prev,
        {
          id: (Date.now() + 1).toString(),
          role: 'assistant',
          content: `Sorry, something went wrong: ${err.response?.data?.detail || 'Please try again.'}`,
          timestamp: new Date(),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[calc(100vh-7rem)]">
      {/* Header */}
      <div className="mb-4 flex-shrink-0">
        <h1 className="text-2xl font-bold text-gray-900">AI Assistant</h1>
        <p className="text-gray-500 mt-1">Your central hub — routes to the right agent automatically</p>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-4 mb-4 pr-1">
        {messages.map((msg) => (
          <Message key={msg.id} msg={msg} />
        ))}

        {/* Typing indicator */}
        {loading && (
          <div className="flex gap-3">
            <div className="w-8 h-8 rounded-full bg-gray-200 flex items-center justify-center">
              <Bot className="w-4 h-4 text-gray-600" />
            </div>
            <div className="bg-white border border-gray-200 rounded-2xl rounded-tl-sm px-4 py-3 flex items-center gap-2">
              <LoadingSpinner size="sm" />
              <span className="text-sm text-gray-400">Thinking...</span>
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Suggestion chips — only on first load */}
      {messages.length <= 1 && (
        <div className="flex flex-wrap gap-2 mb-3 flex-shrink-0">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => send(s)}
              className="text-xs bg-white border border-gray-200 text-gray-600
                hover:bg-primary-50 hover:border-primary-300 hover:text-primary-700
                px-3 py-1.5 rounded-full transition-colors"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Input bar */}
      <div className="flex gap-2 bg-white border border-gray-200 rounded-xl p-2 flex-shrink-0">
        <input
          className="flex-1 px-3 py-2 text-sm outline-none bg-transparent"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              send(input);
            }
          }}
          placeholder="Ask anything about your studies..."
          disabled={loading}
        />
        <button
          onClick={() => send(input)}
          className="btn-primary flex items-center gap-2 px-4"
          disabled={loading || !input.trim()}
        >
          <Send className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
