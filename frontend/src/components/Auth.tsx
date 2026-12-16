import { useState, type FormEvent, type InputHTMLAttributes } from "react";
import { api, type User } from "../api";

function Field({ label, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  return (
    <label className="block text-sm font-medium text-slate-700">
      {label}
      <input className="field mt-1" {...props} />
    </label>
  );
}

export default function Auth({ onSignedIn }: { onSignedIn: (user: User) => void }) {
  const [signingUp, setSigningUp] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const get = (name: string) => String(data.get(name) ?? "");
    setError("");
    if (signingUp && get("password") !== get("confirm")) return setError("Passwords do not match.");
    setBusy(true);
    try {
      onSignedIn(
        signingUp
          ? await api.signup({
              username: get("username"),
              email: get("email"),
              full_name: get("full_name"),
              password: get("password"),
            })
          : await api.login(get("username"), get("password")),
      );
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-sm flex-col justify-center px-4 py-10">
      <h1 className="text-center text-2xl font-semibold">Candidate Recommendation Engine</h1>
      <p className="mt-2 text-center text-sm text-slate-600">
        Rank resumes against a job and get interview questions for the top candidates.
      </p>
      <form key={String(signingUp)} onSubmit={submit} className="card mt-6 space-y-4">
        <Field label="Username" name="username" autoComplete="username" required />
        {signingUp && (
          <>
            <Field label="Email" name="email" type="email" autoComplete="email" required />
            <Field label="Full name (optional)" name="full_name" autoComplete="name" />
          </>
        )}
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete={signingUp ? "new-password" : "current-password"}
          required
        />
        {signingUp && (
          <>
            <Field label="Confirm password" name="confirm" type="password" autoComplete="new-password" required />
            <p className="text-xs text-slate-500">At least 8 characters with upper case, lower case and a number.</p>
          </>
        )}
        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        <button className="btn-primary w-full" disabled={busy}>
          {busy ? "Please wait…" : signingUp ? "Create account" : "Log in"}
        </button>
        {!signingUp && (
          <p className="text-center text-xs text-slate-500">
            Demo account: <code>demo</code> / <code>Demo@123</code>
          </p>
        )}
      </form>
      <button
        className="mt-4 text-sm text-indigo-700 hover:underline"
        onClick={() => {
          setSigningUp(!signingUp);
          setError("");
        }}
      >
        {signingUp ? "Already have an account? Log in" : "New here? Create an account"}
      </button>
    </main>
  );
}
