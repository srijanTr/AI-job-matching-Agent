/** AI Career Assistant: conversational UI with history + follow-ups. */
import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, Send, User } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const SUGGESTIONS = [
  'Which jobs are suitable for my profile?',
  'Which skills should I learn next?',
  'How can I improve my resume?',
  'What career path should I choose?',
];

export default function Assistant() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const bottomRef = useRef(null);

  useEffect(() => {
    api.get('/ai/chat/history').then(({ data }) => {
      setMessages(data.map((m) => ({ role: m.role, content: m.content })));
    }).catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const send = async (text) => {
    const message = (text ?? input).trim();
    if (!message || loading) return;
    setInput('');
    setError('');
    setMessages((prev) => [...prev, { role: 'user', content: message }]);
    setLoading(true);
    try {
      const { data } = await api.post('/ai/chat', { message });
      setMessages((prev) => [...prev, {
        role: 'assistant', content: data.reply, mode: data.mode, tools: data.tools_used,
        jobs: data.recommended_jobs, nextSteps: data.next_steps,
      }]);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-3xl flex-col space-y-4">
      <div>
        <h1 className="text-2xl font-bold">AI Career Assistant</h1>
        <p className="text-sm text-slate-500">
          Answers are grounded in your real profile and match data - the assistant never invents details.
        </p>
      </div>

      <div className="card flex h-[28rem] flex-col overflow-hidden !p-0">
        <div className="flex-1 space-y-3 overflow-y-auto p-4">
          {messages.length === 0 && (
            <div className="flex h-full flex-col items-center justify-center gap-3 text-center">
              <Bot size={32} className="text-brand-300" />
              <p className="text-sm text-slate-400">Ask about jobs, skills, resumes or career paths.</p>
            </div>
          )}
          {messages.map((m, i) => (
            <div key={i} className={`flex gap-2.5 ${m.role === 'user' ? 'justify-end' : ''}`}>
              {m.role !== 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 text-brand-600">
                  <Bot size={16} />
                </div>
              )}
              <div className={`max-w-[80%] whitespace-pre-line rounded-2xl px-4 py-2.5 text-sm ${
                m.role === 'user'
                  ? 'bg-brand-600 text-white'
                  : 'bg-slate-100 text-slate-700'
              }`}>
                {m.content}
                {m.nextSteps?.length > 0 && (
                  <ul className="mt-2 list-disc pl-4">
                    {m.nextSteps.map((step) => <li key={step}>{step}</li>)}
                  </ul>
                )}
                {m.jobs?.length > 0 && (
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {m.jobs.map((job) => (
                      <Link key={job.job_id} to={`/jobs/${job.job_id}`}
                            className="rounded-lg bg-white px-2 py-1 text-xs text-brand-600 hover:underline">
                        {job.title}
                      </Link>
                    ))}
                  </div>
                )}
                {m.tools?.length > 0 && (
                  <span className="mt-1 block text-[10px] opacity-60">Tools used: {m.tools.join(', ')}</span>
                )}
                {m.mode === 'demo' && (
                  <span className="mt-1 block text-[10px] uppercase tracking-wide opacity-60">demo mode</span>
                )}
              </div>
              {m.role === 'user' && (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-500/10 text-accent-600">
                  <User size={16} />
                </div>
              )}
            </div>
          ))}
          {loading && <p className="pl-11 text-xs text-slate-400">Assistant is thinking...</p>}
          <div ref={bottomRef} />
        </div>

        <div className="border-t border-slate-100 p-3">
          {error && <p className="mb-2 text-sm text-red-600">{error}</p>}
          <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); send(); }}>
            <input className="input flex-1" placeholder="Type your question..."
                   value={input} onChange={(e) => setInput(e.target.value)} disabled={loading} />
            <button type="submit" className="btn-primary !px-3.5" disabled={loading || !input.trim()}>
              <Send size={16} />
            </button>
          </form>
        </div>
      </div>

      {/* Follow-up suggestions */}
      <div className="flex flex-wrap gap-2">
        {SUGGESTIONS.map((s) => (
          <button key={s} className="btn-secondary !py-1.5 text-xs"
                  onClick={() => send(s)} disabled={loading}>
            {s}
          </button>
        ))}
      </div>
    </div>
  );
}