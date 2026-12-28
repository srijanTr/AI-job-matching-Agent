/** Interview Preparation: questions, answer evaluation, voice practice. */
import { useEffect, useRef, useState } from 'react';
import { Mic, MessageSquare, Play } from 'lucide-react';
import api, { errorMessage } from '../services/api';

const CATEGORIES = ['mixed', 'technical', 'hr', 'database', 'fundamentals'];

export default function Interview() {
  const [role, setRole] = useState('');
  const [category, setCategory] = useState('mixed');
  const [questions, setQuestions] = useState([]);
  const [answers, setAnswers] = useState({});
  const [evaluations, setEvaluations] = useState({});
  const [history, setHistory] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [listeningTo, setListeningTo] = useState(null); // index of the question
  const [recognition, setRecognition] = useState(null);
  const voiceTargetRef = useRef(null);  // which question index voice input targets

  // Browser Web Speech API (voice-based practice).  Gracefully absent in
  // some browsers - the typed input always works as a fallback.
  useEffect(() => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) return;
    const rec = new SpeechRecognition();
    rec.continuous = false;
    rec.interimResults = false;
    rec.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      const target = voiceTargetRef.current;
      if (target !== null) {
        setAnswers((prev) => ({ ...prev, [target]: [prev[target], transcript].filter(Boolean).join(' ') }));
      }
    };
    rec.onend = () => setListeningTo(null);
    rec.onerror = ({ error: reason }) => {
      if (reason === 'aborted') return;
      setError(reason === 'not-allowed'
        ? 'Allow microphone access to speak your answer, or type it.'
        : 'Voice input did not work. Try again or type your answer.');
    };
    setRecognition(rec);
    return () => rec.abort?.();
  }, []);

  useEffect(() => {
    api.get('/interview/history').then(({ data }) => setHistory(data)).catch(() => {});
  }, []);

  const getQuestions = async () => {
    setLoading(true);
    setError('');
    try {
      const { data } = await api.post('/interview/questions', {
        role, category, count: 5,
      });
      setQuestions(data.questions);
      setAnswers({});
      setEvaluations({});
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const evaluate = async (index) => {
    const question = questions[index];
    const userAnswer = (answers[index] || '').trim();
    if (!userAnswer) {
      setError('Write or dictate an answer first.');
      return;
    }
    setError('');
    try {
      const { data } = await api.post('/interview/evaluate', {
        question: question.question,
        sample_answer: question.sample_answer,
        category: question.category,
        user_answer: userAnswer,
        role,
      });
      setEvaluations((prev) => ({ ...prev, [index]: data }));
      api.get('/interview/history').then(({ data: h }) => setHistory(h)).catch(() => {});
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  const startVoice = (index) => {
    if (!recognition) {
      setError('Voice input is not supported in this browser. Use typed answers.');
      return;
    }
    if (listeningTo !== null) {
      recognition.stop();
      return;
    }
    setError('');
    voiceTargetRef.current = index;
    setListeningTo(index);
    recognition.start();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Interview Preparation</h1>
        <p className="text-sm text-slate-500">
          Practice role-specific questions. Answers are evaluated for relevance, concept coverage
          and detail - with sample answers as reference.
        </p>
      </div>

      {/* Controls */}
      <div className="card flex flex-wrap items-end gap-3">
        <div className="min-w-52 flex-1">
          <label className="mb-1 block text-sm font-medium">Target role</label>
          <input className="input" placeholder="e.g. Python Backend Developer"
                 value={role} onChange={(e) => setRole(e.target.value)} />
        </div>
        <div>
          <label className="mb-1 block text-sm font-medium">Category</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c === 'hr' ? 'HR' : c[0].toUpperCase() + c.slice(1)}</option>)}
          </select>
        </div>
        <button className="btn-primary" onClick={getQuestions} disabled={loading}>
          <Play size={15} /> {loading ? 'Loading...' : 'Get Questions'}
        </button>
      </div>

      {error && <p className="rounded-xl bg-red-50 px-4 py-3 text-sm text-red-600">{error}</p>}

      {/* Questions */}
      {questions.map((q, index) => {
        const evaluation = evaluations[index];
        return (
          <div key={index} className="card space-y-3">
            <div className="flex items-start justify-between gap-3">
              <p className="font-medium">
                <span className="mr-2 text-slate-400">Q{index + 1}.</span>{q.question}
              </p>
              <span className={`badge shrink-0 bg-slate-100 text-slate-500 ${q.category === 'hr' ? 'uppercase' : 'capitalize'}`}>{q.category}</span>
            </div>

            <textarea
              className="input min-h-24"
              placeholder="Type (or dictate) your answer..."
              value={answers[index] || ''}
              onChange={(e) => setAnswers({ ...answers, [index]: e.target.value })}
            />

            <div className="flex flex-wrap gap-2">
              <button className="btn-secondary" onClick={() => startVoice(index)}
                      disabled={listeningTo !== null && listeningTo !== index}>
                <Mic size={15} className={listeningTo === index ? 'text-red-500' : ''} />
                {listeningTo === index ? 'Listening... (stop)' : 'Speak answer'}
              </button>
              <button className="btn-primary" onClick={() => evaluate(index)}>Evaluate Answer</button>
            </div>

            {evaluation && (
              <div className="rounded-xl bg-slate-50 p-4 text-sm">
                <p className="font-semibold">
                  Score: {evaluation.score}/100
                  {evaluation.score >= 70
                    ? <span className="ml-2 text-emerald-600">Strong</span>
                    : <span className="ml-2 text-amber-600">Needs work</span>}
                </p>
                <p className="mt-1 text-slate-600">{evaluation.feedback}</p>
                {evaluation.weak_topics?.length > 0 && (
                  <p className="mt-1 text-xs text-red-500">
                    Weak topic: {evaluation.weak_topics.map((t) => (t === 'hr' ? 'HR' : t)).join(', ')} - practice more questions in this area.
                  </p>
                )}
                <details className="mt-2">
                  <summary className="cursor-pointer text-xs font-semibold text-brand-600">
                    View sample answer
                  </summary>
                  <p className="mt-1 text-xs text-slate-500">{q.sample_answer}</p>
                </details>
              </div>
            )}
          </div>
        );
      })}

      {/* History */}
      {history.length > 0 && (
        <div className="card">
          <h2 className="mb-3 flex items-center gap-2 font-semibold">
            <MessageSquare size={17} className="text-brand-600" /> Recent Sessions
          </h2>
          <ul className="divide-y divide-slate-100 text-sm">
            {history.slice(0, 8).map((s) => (
              <li key={s.id} className="flex items-center justify-between py-2">
                <span className="text-slate-600">
                  {s.target_role === 'hr' ? 'HR' : s.target_role[0].toUpperCase() + s.target_role.slice(1)} ({s.mode})
                </span>
                <span className="flex items-center gap-3">
                  <span className="text-slate-400">{new Date(s.created_at).toLocaleDateString()}</span>
                  <span className={`badge ${s.score >= 70 ? 'bg-emerald-100 text-emerald-700' : 'bg-amber-100 text-amber-700'}`}>
                    {Math.round(s.score)}/100
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}