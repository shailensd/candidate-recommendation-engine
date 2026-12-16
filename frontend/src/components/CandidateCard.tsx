import { useState } from "react";
import { api, ApiError, type Candidate, type Mode, type Question } from "../api";

const BADGES: Record<Candidate["level"], string> = {
  excellent: "bg-emerald-100 text-emerald-800",
  good: "bg-sky-100 text-sky-800",
  fair: "bg-amber-100 text-amber-800",
  poor: "bg-rose-100 text-rose-800",
};

type Props = { candidate: Candidate; jobDescription: string; mode: Mode; onSignedOut: () => void };

export default function CandidateCard({ candidate, jobDescription, mode, onSignedOut }: Props) {
  // Kept per mode, so switching back does not spend another Gemini call.
  const [questions, setQuestions] = useState<Partial<Record<Mode, Question[]>>>({});
  const [errors, setErrors] = useState<Partial<Record<Mode, string>>>({});
  const [loading, setLoading] = useState<Partial<Record<Mode, boolean>>>({});

  async function suggest() {
    const asked = mode;
    setLoading((s) => ({ ...s, [asked]: true }));
    setErrors((s) => ({ ...s, [asked]: "" }));
    try {
      const result = await api.questions(jobDescription, candidate.resume_text, asked);
      setQuestions((s) => ({ ...s, [asked]: result }));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return onSignedOut();
      setErrors((s) => ({ ...s, [asked]: (e as Error).message }));
    } finally {
      setLoading((s) => ({ ...s, [asked]: false }));
    }
  }

  const list = questions[mode];

  return (
    <li className="card">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="font-semibold">
            <span className="text-slate-400">#{candidate.rank}</span> {candidate.name}
          </h3>
          <p className="break-words text-sm text-slate-600">
            {candidate.email} · {candidate.phone}
          </p>
        </div>
        <div className="text-right">
          <span className={`rounded-full px-3 py-1 text-xs font-medium ${BADGES[candidate.level]}`}>
            {candidate.status}
          </span>
          <p className="mt-2 text-xs text-slate-500">Similarity {candidate.similarity_score.toFixed(2)}</p>
        </div>
      </div>

      {!list && (
        <button className="btn-secondary mt-3" onClick={suggest} disabled={loading[mode]}>
          {loading[mode] ? "Writing questions…" : "Suggest interview questions"}
        </button>
      )}
      {errors[mode] && (
        <p role="alert" className="mt-2 text-sm text-red-700">
          {errors[mode]}
        </p>
      )}
      {list && (
        <ol className="mt-3 space-y-2">
          {list.map((q, i) => (
            <li key={i}>
              <details className="rounded-lg border border-slate-200 px-3 py-2 text-sm">
                <summary className="cursor-pointer font-medium">
                  {i + 1}. {q.question}
                </summary>
                <dl className="mt-2 space-y-2 text-slate-700">
                  <div>
                    <dt className="font-semibold">Why ask</dt>
                    <dd>{q.why_ask}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-emerald-700">A good answer</dt>
                    <dd>{q.good_answer}</dd>
                  </div>
                  <div>
                    <dt className="font-semibold text-rose-700">Warning signs</dt>
                    <dd>{q.red_flags}</dd>
                  </div>
                </dl>
              </details>
            </li>
          ))}
        </ol>
      )}
    </li>
  );
}
