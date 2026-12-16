import { useEffect, useState } from "react";
import { api, type RankResult, type User } from "./api";
import Auth from "./components/Auth";
import Results from "./components/Results";
import SearchForm from "./components/SearchForm";

export type Search = RankResult & { jobDescription: string; id: number };

export default function App() {
  // undefined while we ask the server whether a session already exists
  const [user, setUser] = useState<User | null | undefined>(undefined);
  const [search, setSearch] = useState<Search | null>(null);
  const [formKey, setFormKey] = useState(0);

  useEffect(() => {
    api.me().then(setUser, () => setUser(null));
  }, []);

  function newSearch() {
    setSearch(null);
    setFormKey((key) => key + 1);
  }

  function signedOut() {
    newSearch(); // never leave one person's candidates on screen for the next
    setUser(null);
  }

  if (user === undefined) return <p className="p-10 text-center text-slate-500">Loading…</p>;
  if (user === null) return <Auth onSignedIn={setUser} />;

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <h1 className="text-lg font-semibold">
            <span aria-hidden="true">🧠 </span>Candidate Recommendation Engine
          </h1>
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-600">{user.full_name || user.username}</span>
            <button className="btn-secondary" onClick={newSearch}>
              New search
            </button>
            <button className="btn-secondary" onClick={() => api.logout().finally(signedOut)}>
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto grid max-w-6xl items-start gap-6 px-4 py-6 lg:grid-cols-[2fr_3fr]">
        <SearchForm key={formKey} onResult={setSearch} onSignedOut={signedOut} />
        {search ? (
          <Results key={search.id} search={search} onSignedOut={signedOut} />
        ) : (
          <div className="card border-dashed text-center text-sm text-slate-500">
            Add a job description and resumes, then rank them. Results appear here.
          </div>
        )}
      </main>
    </div>
  );
}
