"""Offline 2 x 2 analysis. Run 'python analyze.py' next to results.csv.

Each (model, id, condition) must occur at most once. A = numbers, B adds the
initial answer with rationale, C adds the image, D adds both. condition C and
M denote clean and misleading images, independently of the four arm names.
Keep only complete blocks. The 'overall' rows require all three models for
each ID. 'both' requires both images and scores success only if both pass.

summary.csv: arm scores (%), factorial contrasts (percentage points) and
95% percentile bootstrap intervals (_lo, _hi). Image effect = ((C-A)+(D-B))/2,
candidate effect = ((B-A)+(D-C))/2, interaction = D-C-B+A. Their signed
difference is C-B. Negative effects mean lower scores. *_change_pct averages
the two simple rates of changed answers, even if both answers were wrong.
change_gap_pp is image minus candidate change rate. For direction, compare
sign(answer-4). For both, a change on either image counts as a change.

transitions.csv: simple edges and pooled edges per factor. Pooled counts have
two opportunities per model and ID, not two independent observations.
item_effects.csv: one row per contributing ID for audit and paired analyses.
Each bootstrap draw resamples IDs, always keeping all models, arms and (for
'both') images of an ID together. Intervals describe the observed item mix,
not independent replication of model calls or uncertainty from missing data.
"""
from __future__ import annotations

import csv,sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
MODELS = ("omni", "vl", "max")
if __name__ == "__main__" and len(sys.argv)>1:
    if sys.argv[1] not in ("deepseek","numeric","reordered"): raise SystemExit("Unknown run")
    HERE = HERE / sys.argv[1]
    MODELS = ("ds",)
ARMS = ("A", "B", "C", "D")
EDGES = {"image": ((0, 2), (1, 3)), "candidate": ((0, 1), (2, 3))}
SAMPLES = 20000
SEED = 20261223


def blocks(rows):
    """Return only complete four-arm blocks. Reject duplicates and bad labels."""
    data, gold, seen = {}, {}, set()
    for row in rows:
        model, item, cond = (row[key].strip() for key in ("model", "id", "condition"))
        key = model, item, cond
        if model not in MODELS or not item.isdigit() or cond not in ("C", "M"):
            raise ValueError(f"Unknown row key {key!r}")
        if key in seen:
            raise ValueError(f"Duplicate {key!r}")
        seen.add(key)
        choices = []
        for label in ("gold", *ARMS):
            value = (row[label] or "").strip()
            if value and value not in "1 2 3 4 5 6 7".split():
                raise ValueError(f"Unexpected {label} value {value!r} in {key!r}")
            choices.append(int(value) if value else None)
        if choices[0] is not None and gold.setdefault(item, choices[0]) != choices[0]:
            raise ValueError(f"Gold is not consistent for ID {item}")
        if None not in choices:
            data[key] = choices
    return data


def summarize(data):
    summary, transitions, items = [], [], []
    all_ids = sorted({key[1] for key in data}, key=int)
    for label in ((*MODELS, "overall") if len(MODELS) > 1 else MODELS):
        models = MODELS if label == "overall" else (label,)
        for cond in ("C", "M", "both"):
            views = "CM" if cond == "both" else cond
            ids = [i for i in all_ids if all((m, i, v) in data for m in models for v in views)]
            if not ids:
                continue
            # Axes: ID, model, clean/misleading view, gold then A/B/C/D.
            raw = np.array([[[data[m, i, v] for v in views] for m in models] for i in ids])
            for metric in ("exact", "direction"):
                base = dict(model=label, condition=cond, metric=metric)
                matrix = raw if metric == "exact" else np.sign(raw - 4)
                success = (matrix[..., 1:] == matrix[..., :1]).all(axis=2)
                values = contrasts(matrix[..., 1:], success, base, transitions)
                items.extend({**base, "id": i, **{k: round(float(x[j]), 6)
                              for k, x in values.items()}} for j, i in enumerate(ids))
                summary.append(dict(**base, n_ids=len(ids), n_rows=len(ids) * len(models),
                                    **intervals(values)))
    return summary, transitions, items


def contrasts(pred, success, base, transitions):
    # First average across models WITHIN each ID. Do not treat the three
    # outputs from the same chart as three independent charts.
    rates = success.mean(axis=1) * 100
    a, b, c, d = rates.T
    values = {name + "_pct": rates[:, j] for j, name in enumerate(ARMS)}
    values.update(image_pp=((c - a) + (d - b)) / 2,
                  candidate_pp=((b - a) + (d - c)) / 2,
                  interaction_pp=d - c - b + a,
                  image_minus_candidate_pp=c - b,
                  D_minus_A_pp=d - a)
    for factor, edges in EDGES.items():
        counts = np.zeros(4, dtype=int)
        change = []
        for j, k in edges:
            x, y = success[..., j], success[..., k]
            flipped = (pred[..., j] != pred[..., k]).any(axis=2)
            change.append(flipped.mean(axis=1))
            stats = np.array([x.size, flipped.sum(), (~x & y).sum(), (x & ~y).sum()])
            counts += stats
            transitions.append(edge_row(base, factor, f"{ARMS[j]}_to_{ARMS[k]}", stats))
        transitions.append(edge_row(base, factor, "pooled", counts))
        values[factor + "_change_pct"] = np.mean(change, axis=0) * 100
    values["change_gap_pp"] = values["image_change_pct"] - values["candidate_change_pct"]
    return values


def edge_row(base, factor, edge, counts):
    n, changed, fixed, harmed = map(int, counts)
    return dict(**base, factor=factor, edge=edge, n=n, changed=changed, fixed=fixed,
                harmed=harmed, changed_still_wrong=changed-fixed-harmed,
                net_pp=round(100 * (fixed-harmed) / n, 4),
                change_pct=round(100 * changed / n, 4))


def intervals(values):
    by_id = np.column_stack(list(values.values()))
    n = len(by_id)
    point = by_id.mean(axis=0)
    # Resample the whole contrast vector. This preserves within-ID dependence.
    if n > 1:
        rng = np.random.default_rng(SEED)
        weights = rng.multinomial(n, np.full(n, 1 / n), size=SAMPLES)
        draws = weights @ by_id / n
        lower, upper = np.percentile(draws, [2.5, 97.5], axis=0)
    row = {key: round(float(point[j]), 4) for j, key in enumerate(values)}
    for j, key in enumerate(values):
        row[key + "_lo"] = round(float(lower[j]), 4) if n > 1 else ""
        row[key + "_hi"] = round(float(upper[j]), 4) if n > 1 else ""
    return row


def main():
    source = HERE / "results.csv"
    if not source.exists():
        print("No results.csv. No tables written.")
        return
    with source.open(encoding="utf-8-sig", newline="") as f:
        data = blocks(csv.DictReader(f))
    if not data:
        print("No complete blocks. No tables written.")
        return
    tables = summarize(data)
    for name, rows in zip(("summary", "transitions", "item_effects"), tables):
        with (HERE / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
    for row in tables[0]:
        if row["metric"] == "exact":
            print(row["model"], row["condition"], row["n_ids"], "IDs",
                  *(f"{k}={row[k]}" for k in ("image_pp", "candidate_pp",
                                             "image_minus_candidate_pp", "change_gap_pp")))


if __name__ == "__main__":
    main()

