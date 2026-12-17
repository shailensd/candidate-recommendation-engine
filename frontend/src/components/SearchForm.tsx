import { useState, type FormEvent } from "react";
import { api, ApiError } from "../api";
import type { Search } from "../App";

type Props = { onResult: (search: Search) => void; onSignedOut: () => void };

export default function SearchForm({ onResult, onSignedOut }: Props) {
  const [jobDescription, setJobDescription] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [texts, setTexts] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  function addFiles(list: FileList | null) {
    const added = Array.from(list ?? []).filter((f) => /\.(pdf|docx)$/i.test(f.name));
    setError(added.length < (list?.length ?? 0) ? "Only PDF and DOCX files can be added." : "");
    setFiles((current) => [
      ...current,
      ...added.filter((f) => !current.some((c) => c.name === f.name && c.size === f.size)),
    ]);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const pasted = texts.filter((t) => t.trim());
    if (!jobDescription.trim()) return setError("Please enter a job description.");
    if (!files.length && !pasted.length) return setError("Please add at least one resume.");
    setBusy(true);
    setError("");
    try {
      const result = await api.rank(jobDescription, files, pasted);
      onResult({ ...result, jobDescription, id: Date.now() });
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return onSignedOut();
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} className="card space-y-5">
      <label className="block text-sm font-semibold">
        Job description
        <textarea
          className="field mt-2 h-48 font-normal"
          placeholder="Paste the role, requirements and responsibilities"
          value={jobDescription}
          onChange={(e) => setJobDescription(e.target.value)}
        />
      </label>

      <div>
        <h2 className="text-sm font-semibold">Resumes</h2>
        <label
          className={`mt-2 block cursor-pointer rounded-lg border-2 border-dashed p-5 text-center text-sm focus-within:border-indigo-500 ${
            dragging ? "border-indigo-500 bg-indigo-50" : "border-slate-300"
          }`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            addFiles(e.dataTransfer.files);
          }}
        >
          Drop PDF or DOCX files here, or <span className="text-indigo-700 underline">browse</span>
          <input
            type="file"
            multiple
            accept=".pdf,.docx"
            className="sr-only"
            onChange={(e) => {
              addFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>
        <ul className="mt-2 space-y-1">
          {files.map((file) => (
            <li key={`${file.name}-${file.size}`} className="flex items-center justify-between gap-2 text-sm">
              <span className="truncate">{file.name}</span>
              <button
                type="button"
                className="text-slate-500 hover:text-red-700"
                onClick={() => setFiles(files.filter((f) => f !== file))}
              >
                Remove
              </button>
            </li>
          ))}
        </ul>
      </div>

      {texts.map((text, i) => (
        <div key={i}>
          <div className="flex items-center justify-between text-sm">
            <label htmlFor={`resume-${i}`} className="font-medium">
              Pasted resume {i + 1}
            </label>
            <button
              type="button"
              className="text-slate-500 hover:text-red-700"
              onClick={() => setTexts(texts.filter((_, j) => j !== i))}
            >
              Remove
            </button>
          </div>
          <textarea
            id={`resume-${i}`}
            className="field mt-1 h-32"
            value={text}
            onChange={(e) => setTexts(texts.map((t, j) => (j === i ? e.target.value : t)))}
          />
        </div>
      ))}
      <button type="button" className="btn-secondary w-full" onClick={() => setTexts([...texts, ""])}>
        + Paste a resume
      </button>

      {error && (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      )}
      <button className="btn-primary w-full" disabled={busy}>
        {busy ? "Ranking candidates…" : "Rank candidates"}
      </button>
    </form>
  );
}
