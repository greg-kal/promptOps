# Blinded semantic review

Rubric: [review-rubric.md](../research/review-rubric.md), frozen 2026-11-24. Run everything from the repository root; only the Python standard library is needed. Current review folder: `data/review/compress-prefix-59/`, a stratified sample of 59 of the 307 `compress_prefix_v1` rewrites. The earlier `compress-prefix-census/` folder is not being labeled.

## Label (each reviewer, on your own)

```bash
python3 -m scripts.review_sheet serve --dir data/review/compress-prefix-59 --reviewer Max   # or Greg
```

Open http://127.0.0.1:8766. Pick a label (keys 1–5) to save and move on. Add a note or affected fields first if you want them. Progress saves after every item, so you can stop and resume. Time is counted only while the tab is visible; close or switch tabs when you take a break.

Until **both** of you have finished: do not open the other person's `labels-*.jsonl`, do not push your own, do not open `key.json`, and do not discuss items.

## Compare, adjudicate, merge

```bash
python3 -m scripts.review_sheet agree --dir data/review/compress-prefix-59
python3 -m scripts.review_sheet serve --dir data/review/compress-prefix-59 --reviewer joint   # together; shows both earlier labels
python3 -m scripts.review_sheet merge --dir data/review/compress-prefix-59
```

`agree` writes `agreement.json` (raw agreement and Cohen's κ on the independent labels; κ is empty if both of you used a single identical label throughout) and `disagreements.jsonl`. `merge` writes `final.jsonl` and `summary.json`: label counts, the 5% bound per method and review minutes. Outputs are never overwritten.

## Export a new sheet

```bash
python3 -m scripts.review_sheet export --originals ORIGINALS.jsonl --variants VARIANTS.jsonl \
  --methods METHOD [METHOD ...] --dataset mbpp_plus --n-per-method 59 --seed 0 --dir data/review/NAME
```

Omit `--n-per-method` to review every changed prompt.
