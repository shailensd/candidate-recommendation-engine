# Candidate Recommendation Engine

[![Tests](https://github.com/shailensd/candidate-recommendation-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/shailensd/candidate-recommendation-engine/actions/workflows/tests.yml)

Ranks resumes against a job description, then helps the recruiter interview the top candidates, even in a field they don't know.

Recruiters often screen for technical roles without the background to judge the answers. For each candidate, this app suggests questions based on the gaps between the job and the resume, and says what a good answer and a warning sign sound like.

## Screenshots

All candidates shown are made up.

**Ranked candidates**

![Four candidates ranked for a backend engineer role, each with a match label](docs/screenshots/2-ranked-candidates.jpg)

**Interview questions in plain language**

![An interview question opened to show why to ask it, a good answer and warning signs](docs/screenshots/3-interview-questions.jpg)

**Job description and resumes**

![The form with a job description and pasted resumes](docs/screenshots/1-job-and-resumes.jpg)

## Features

- Upload PDF or DOCX resumes, or paste text
- Ranking that combines keyword matching with semantic similarity
- Duplicate candidate detection
- Five interview questions per candidate, in plain-language or technical mode
- CSV export
- Accounts with hashed passwords and cookie sessions

## How ranking works

1. Text is extracted from each resume and duplicates are removed.
2. Each resume is split into overlapping chunks. The embedding model (`all-MiniLM-L6-v2`) only reads about 256 tokens at a time, so without this the rest of a resume is ignored.
3. Candidates are ranked twice, by average chunk similarity and by BM25 keyword match.
4. The two rankings are combined with reciprocal rank fusion.

### Measured results

The [evaluation harness](evaluation/README.md) scores ranking methods on 30 resumes. P@5 is the share of the top 5 that are a fit; NDCG@10 rewards putting the strongest candidates highest (1.0 is ideal).

| Method | P@5, 3 development jobs | NDCG@10, development | P@5, 2 test jobs | NDCG@10, test |
|---|---|---|---|---|
| One embedding per resume (first version) | 0.60 | 0.83 | 0.60 | 0.94 |
| Keyword matching only (BM25) | 0.80 | 0.89 | 0.60 | 0.99 |
| **Hybrid (current)** | **0.87** | **0.92** | **0.70** | **0.97** |

A cross-encoder reranker was also tried and did not beat the hybrid, so it is not used.

This is a small benchmark: the data is synthetic and AI-written, and the labels have not had an independent human review. Treat the numbers as indicative.

## Architecture

```
frontend/     React + TypeScript + Tailwind (Vite)
api/          FastAPI: accounts, ranking and question endpoints
engine/       Parsing, ranking and question generation
database/     User accounts (SQLAlchemy; SQLite by default)
ml_utils/     Embedding model loading
evaluation/   Ranking benchmark
tests/        API tests
```

## Run it locally

You need Python 3.10+ and Node 22.12+. A [Google Gemini API key](https://aistudio.google.com/apikey) is only needed for interview questions.

```bash
git clone https://github.com/shailensd/candidate-recommendation-engine.git
cd candidate-recommendation-engine
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file:

```
GEMINI_API_KEY=your_key_here
SECRET_KEY=any_long_random_string
```

Start the API:

```bash
uvicorn api.main:get_app --factory --port 8000
```

In a second terminal, from the project folder, start the frontend:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 and log in with `demo` / `Demo@123`, or create an account. The embedding model downloads the first time the API starts.

## Tests

```bash
pip install -r requirements-dev.txt
python test_engine.py      # engine
python -m pytest tests     # API
```

GitHub Actions runs both, and builds the frontend, on every pull request.

## Privacy

- Parsing and ranking run on your machine.
- Asking for interview questions sends the job description and that resume to Google Gemini, with email addresses and phone numbers removed. Names and employers are still sent.
- Resumes are not saved. The database holds only user accounts.

## Limitations

- Ranking is a screening aid, not a hiring decision. It has not been tested for bias.
- Two-column and heavily designed PDF resumes have not been tested.
- It is built to run locally; it has not been deployed or load tested.

## License

[MIT](LICENSE)
