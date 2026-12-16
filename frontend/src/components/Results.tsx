import { useState } from "react";
import type { Mode } from "../api";
import type { Search } from "../App";
import { downloadCsv } from "../csv";
import CandidateCard from "./CandidateCard";

const MODES: { value: Mode; label: string; hint: string }[] = [
  { value: "non_domain", label: "I'm new to this field", hint: "Plain language" },
  { value: "domain", label: "I know this field", hint: "Technical depth" },
];

export default function Results({ search, onSignedOut }: { search: Search; onSignedOut: () => void }) {
  const [mode, setMode] = useState<Mode>("non_domain");
  const { candidates, duplicates, jobDescription } = search;

  return (
    <section aria-label="Ranked candidates" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold">
          {candidates.length} candidate{candidates.length === 1 ? "" : "s"} ranked
        </h2>
        <button className="btn-secondary" onClick={() => downloadCsv(candidates)}>
          Download CSV
        </button>
      </div>

      {duplicates.length > 0 && (
        <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900">
          <p className="font-medium">Removed {duplicates.length} duplicate(s)</p>
          <ul className="mt-1 list-inside list-disc">
            {duplicates.map((d, i) => (
              <li key={i}>
                {d.name}: {d.reason}
              </li>
            ))}
          </ul>
        </div>
      )}

      <fieldset className="card">
        <legend className="sr-only">Interview question style</legend>
        <p className="text-sm font-semibold">Interview questions for someone who says…</p>
        <div className="mt-2 flex flex-wrap gap-2">
          {MODES.map((m) => (
            <label
              key={m.value}
              className={`cursor-pointer rounded-lg border px-3 py-2 text-sm focus-within:ring-2 focus-within:ring-indigo-300 ${
                mode === m.value ? "border-indigo-600 bg-indigo-50" : "border-slate-300"
              }`}
            >
              <input
                type="radio"
                name="mode"
                className="sr-only"
                checked={mode === m.value}
                onChange={() => setMode(m.value)}
              />
              <span className="font-medium">{m.label}</span>
              <span className="block text-xs text-slate-500">{m.hint}</span>
            </label>
          ))}
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Questions are written by Google Gemini. It receives the job description and that resume, with email
          addresses and phone numbers removed.
        </p>
      </fieldset>

      <p className="text-xs text-slate-500">
        Ranked by keyword match and semantic similarity combined. The score shows semantic similarity only, so it
        may not fall in rank order.
      </p>

      <ol className="space-y-4">
        {candidates.map((candidate) => (
          <CandidateCard
            key={candidate.candidate_id}
            candidate={candidate}
            jobDescription={jobDescription}
            mode={mode}
            onSignedOut={onSignedOut}
          />
        ))}
      </ol>
    </section>
  );
}
