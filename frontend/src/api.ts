export type User = { id: number; username: string; email: string; full_name: string };

export type Candidate = {
  rank: number;
  candidate_id: string;
  name: string;
  email: string;
  phone: string;
  similarity_score: number;
  status: string;
  level: "excellent" | "good" | "fair" | "poor";
  source: string;
  resume_text: string;
};

export type Duplicate = { type: string; candidate_id: string; name: string; email: string; reason: string };
export type RankResult = { candidates: Candidate[]; duplicates: Duplicate[] };
export type Mode = "non_domain" | "domain";
export type Question = { question: string; why_ask: string; good_answer: string; red_flags: string };

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, options);
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your connection and try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    // FastAPI sends a string for our errors and a list for validation errors.
    const detail = body?.detail;
    const message =
      typeof detail === "string" ? detail : detail?.[0]?.msg ?? `Something went wrong (${response.status}).`;
    throw new ApiError(response.status, message);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

const json = (body: unknown): RequestInit => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  me: () => request<User>("/auth/me"),
  login: (username: string, password: string) => request<User>("/auth/login", json({ username, password })),
  signup: (body: { username: string; email: string; password: string; full_name: string }) =>
    request<User>("/auth/signup", json(body)),
  logout: () => request<void>("/auth/logout", { method: "POST" }),
  rank: (jobDescription: string, files: File[], texts: string[]) => {
    const form = new FormData();
    form.append("job_description", jobDescription);
    files.forEach((file) => form.append("files", file));
    texts.forEach((text) => form.append("manual_texts", text));
    return request<RankResult>("/rank", { method: "POST", body: form });
  },
  questions: (job_description: string, resume_text: string, mode: Mode) =>
    request<Question[]>("/questions", json({ job_description, resume_text, mode })),
};
