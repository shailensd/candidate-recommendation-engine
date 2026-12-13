# Ranking evaluation

```bash
python -m evaluation.evaluate                 # dev jobs, all methods
python -m evaluation.evaluate --per-job       # per-job scores and top 5
python -m evaluation.evaluate --split test    # held-out jobs, for reporting
```

## Data

- `data/jobs.txt`: 5 job descriptions, marked `dev` (3) or `test` (2)
- `data/resumes.txt`: 30 resumes, every job ranks all of them
- `data/labels.csv`: 2 = strong fit, 1 = partial, unlisted = 0

The jobs, resumes and starter labels are synthetic and AI-drafted. Review the
labels by hand before quoting any number from this harness.

## Metrics

- **P@5**: share of the top 5 that are at least a partial fit
- **MRR**: 1 / position of the first strong fit
- **NDCG@10**: how close the top 10 is to the ideal order

## Rules of use

- Tune on `dev` only. Run `test` when reporting a result.
- The dataset is small, so treat differences of a few points as noise.
- Most resumes are longer than what `all-MiniLM-L6-v2` reads, so methods that
  handle long text can be compared here.

To compare a new approach, add a function to `methods.py` and register it in `METHODS`.
