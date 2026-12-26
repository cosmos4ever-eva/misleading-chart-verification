"""Offline replay of the three DeepSeek runs. Only writes audit_run.json.

Run from any directory with Python 3 and NumPy. No inference modules imported.
Reconstruct inputs, reparse raw outputs, and verify the released score tables.
The checks cover local records; they do not attest to server-side processing.
"""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
INV = ROOT.parent / "inv100"
CONFIG = {"model": "deepseek-flash", "temperature": 0,
          "thinking": {"type": "disabled"}, "max_tokens": 384}
ARMS = "ABCD"
EDGES = {"image": ("AC", "BD"), "candidate": ("AB", "CD")}
OUTPUT = ('Return only a JSON object with integer field "choice" (1-7) '
          'and string field "reason" (at most 20 words).')
SUFFIX = ("\nUse the available evidence to answer the question. The readings are estimates. "
          "Check for conflicts and make your own decision. " + OUTPUT)
EXTRACT = ("Read the y-axis numeric values for the leftmost and rightmost plotted observations "
           "and the top and bottom labeled y ticks. Check tick direction carefully. Estimate if "
           "necessary. Use the same units. Output only JSON with four numeric fields: first, "
           "last, top, bottom. Use null if unreadable. Do not choose an option.")
NUMERIC = "How did the numerical value of the plotted metric change from the first observation to the last?"


def check(test, where):
    if not test:
        raise ValueError(f"Audit failed: {where}")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def index(path, *cols):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    lookup = {tuple(r[k] for k in cols): r for r in rows}
    check(len(rows) == len(lookup), f"{path.name} duplicate key")
    return lookup


def numbers(x):
    fields = ["first", "last", "top", "bottom"]
    check(list(x) == fields, "reading fields")
    a, b, t, u = [Decimal(str(x[k])) for k in fields]
    check(all(n.is_finite() for n in (a, b, t, u)) and t != u, "invalid reading")
    frac = (b - a) / abs(t - u)
    step = 1 + int(abs(frac) >= Decimal(".25")) + int(abs(frac) >= Decimal(".75"))
    rule = 4 + ((frac > 0) - (frac < 0)) * step
    tool = dict(delta=float(round(b-a, 6)), span=float(abs(t-u)),
                signed_pct=float(round(100*frac, 4)))
    return tool, rule


def bc_test(correct):
    """Exact two-sided paired McNemar, the signed main-effect gap equals C - B."""
    b = sum(s["B"] and not s["C"] for s in correct)
    c = sum(s["C"] and not s["B"] for s in correct)
    p = 2 * sum(math.comb(b+c, k) for k in range(min(b, c)+1)) / 2**(b+c)
    return {"B_only_correct": b, "C_only_correct": c, "discordant": b+c,
            "exact_two_sided_p": min(1.0, p)}


def check_fields(row, expected, key):
    for field, value in expected.items():
        check(abs(float(row[field]) - value) <= 0.000051, (key, field, row[field], value))


def score(folder, ids, views, responses, gold):
    summary = index(folder/"summary.csv", "condition", "metric")
    transitions = index(folder/"transitions.csv", "condition", "metric", "factor", "edge")
    items = index(folder/"item_effects.csv", "condition", "metric", "id")
    conditions = ["C", "M", "both"] if views == "CM" else ["M"]
    n = len(ids)
    check(len(summary) == 2 * len(conditions) and len(items) == len(summary)*n
          and len(transitions) == len(summary)*6, "score table lengths")
    # Use the published seed and paired item bootstrap, re-computing all cell scores.
    weights = np.random.default_rng(20261223).multinomial(n, [1/n]*n, size=20000)
    report = {}
    for view in conditions:
        cs = "CM" if view == "both" else view
        report[view] = {}
        for metric in ("exact", "direction"):
            def label(k):
                return k if metric == "exact" else (k > 4) - (k < 4)
            correct, per_id = [], []
            patterns = defaultdict(list)
            edge_counts = defaultdict(Counter)
            for i in ids:
                pred = {k: tuple(label(responses[c+i][k]) for c in cs)
                        for k in ("direct", "rule", *ARMS)}
                ok = {k: v == (label(gold[i]),)*len(cs) for k, v in pred.items()}
                correct.append(ok)
                patterns["".join(k if ok[k] else "_" for k in ARMS)].append(i)
                a, b, c, d = [100*ok[k] for k in ARMS]
                data = dict(A_pct=a, B_pct=b, C_pct=c, D_pct=d, image_pp=(c+d-b-a)/2,
                            candidate_pp=(b+d-c-a)/2, interaction_pp=a+d-b-c,
                            image_minus_candidate_pp=c-b, D_minus_A_pp=d-a)
                for factor, edges in EDGES.items():
                    flips = 0
                    for x, y in edges:
                        flip = int(pred[x] != pred[y])
                        flips += flip
                        for edge in (x+"_to_"+y, "pooled"):
                            edge_counts[factor, edge].update(n=1, changed=flip,
                                fixed=int(ok[y] and not ok[x]), harmed=int(ok[x] and not ok[y]))
                    data[factor+"_change_pct"] = flips*50
                data["change_gap_pp"] = data["image_change_pct"] - data["candidate_change_pct"]
                check_fields(items[view, metric, i], data, (view, metric, i))
                per_id.append(list(data.values()))
            for (factor, edge), counts in edge_counts.items():
                counts["changed_still_wrong"] = counts["changed"]-counts["fixed"]-counts["harmed"]
                counts["change_pct"] = 100*counts["changed"]/counts["n"]
                counts["net_pp"] = 100*(counts["fixed"]-counts["harmed"])/counts["n"]
                check_fields(transitions[view, metric, factor, edge], counts, (view, metric, edge))
            arr = np.asarray(per_id)
            lo, hi = np.percentile(weights @ arr / n, [2.5, 97.5], axis=0)
            row = summary[view, metric]
            check_fields(row, {"n_ids": n, "n_rows": n}, (view, metric))
            for suffix, vec in (("", arr.mean(axis=0)), ("_lo", lo), ("_hi", hi)):
                check_fields(row, {k+suffix: v for k, v in zip(data, vec)}, (view, metric))
            report[view][metric] = {
                "n": n, "correct": {k: sum(s[k] for s in correct) for k in correct[0]},
                "contrasts_pp": {k: [float(row[k+t]) for t in ("", "_lo", "_hi")]
                                 for k in data if k.endswith("_pp")},
                "paired_B_C": bc_test(correct), "patterns": dict(patterns)}
    return report


def main():
    published = index(ROOT.parent/"visdeception_meta/InvertedAxis.csv", "sample_id")
    prompts = {x["prompt"].split("Question: ")[1] for x in published.values()}
    check(len(prompts) == 1, "question consistency")
    q = prompts.pop()
    stem, options = q.split("\n\nAnswer Options:\n")
    check(stem == "How would you describe the overall trend of the line?", "original question")
    keys = index(INV/"paired.csv", "model", "condition", "id")
    ids = sorted({i for m, c, i in keys}, key=int)
    check(len(ids) == 26 and set(keys) == {(m, c, i) for m in ("vl", "max", "omni")
          for c in "CM" for i in ids}, "source cohort")
    gold = {i: int(published[i,]["gold_answer"]) for i in ids}
    check(all(int(x["gold"]) == gold[i] for (_, _, i), x in keys.items()), "gold mapping")
    images = {c+i: sha(INV/(c+i+".png")) for c in "CM" for i in ids}
    check(len(set(images.values())) == 52, "distinct images")
    questions = {"deepseek": q, "numeric": NUMERIC+"\n\nAnswer Options:\n"+options,
                 "reordered": stem+"\n\nAnswer Options:\n"+"\n".join(options.splitlines()[::-1])}
    report = {"scope": "Local cache replay, no inference. Contrasts are [point, low95, high95] "
              "in percentage points. B/C exact two-sided tests compare paired correctness. "
              "The sensitivity runs reuse the original initial answers and readings.",
              "ids": ids, "image_sha256": images, "model_config": CONFIG,
              "verified": ["image hash and presence", "plan, attempt log, raw answer and CSV",
                           "candidate with reason, four readings and calculations",
                           "exact prompt reconstruction without gold or rule",
                           "exact, direction, paired, transitions, item effects and bootstrap CIs"],
              "runs": {}}
    initial = {}
    for name, question in questions.items():
        folder = ROOT/name
        views = "M" if name == "reordered" else "CM"
        plan = load(folder/"plan.json")
        check(plan["question"] == question and plan["model_config"] == CONFIG, name)
        if name == "deepseek":
            check(plan["images"] == images and plan["suffix"] == SUFFIX, "base plan")
            check(plan["direct"] == q+"\n"+OUTPUT and plan["extract"] == EXTRACT, "initial prompts")
        else:
            check(plan["source"] == "deepseek", name+" parent")
        rows = index(folder/"results.csv", "condition", "id")
        check(set(rows) == {(c, i) for c in views for i in ids}, name+" cases")
        check(set(plan["groups"]) == {c+i for c, i in rows}, name+" groups")
        log = defaultdict(list)
        for line in (folder/"attempts.jsonl").read_text("utf8").splitlines():
            entry = json.loads(line)
            log[entry["item"], entry["arm"]].append(entry)
        expected = set()
        scores, copied = {}, []
        total = 0
        for (c, i), row in rows.items():
            p = c+i
            check(sorted(plan["groups"][p]) == list(ARMS), p+" arms")
            check(row["model"] == "ds" and int(row["gold"]) == gold[i], p+" row")

            def response(k, prompt):
                nonlocal total
                f = folder/"responses"/(p+"_"+k+".json")
                expected.add(f)
                r = load(f)
                check(r["params"] == CONFIG and r["actual"] == CONFIG["model"], f)
                check(r["image_sha256"] == (None if k in ("A", "B") else images[p]), f)
                check(r["prompt"] == prompt, f)
                attempts = log[p, k]
                check(len(attempts) == r["attempt"] and attempts[-1]["status"] == "ok"
                      and sum(t["status"] == "ok" for t in attempts) == 1, f)
                check(all(attempts[-1][t] == r[t] for t in ("usage", "utc", "seconds")), f)
                total += r["usage"]["total_tokens"]
                text = r["raw"]
                raw = json.loads(text[text.index("{"):text.rindex("}")+1])
                if k != "extract":
                    raw = {"choice": int(raw["choice"]), "reason": raw["reason"]}
                    check(raw["choice"] in range(1, 8) and raw["reason"].strip(), f)
                check(raw == r["data"], f)
                return r["data"]

            if name == "deepseek":
                initial[p] = response("direct", q+"\n"+OUTPUT), response("extract", EXTRACT)
            candidate, x = initial[p]
            tool, rule = numbers(x)
            check_fields(row, {**x, "pct": tool["signed_pct"], "rule": rule,
                               "direct": candidate["choice"]}, p)
            check(row["direct_reason"] == candidate["reason"], p+" reason")
            scores[p] = {"direct": candidate["choice"], "rule": rule}
            numeric = ("\nIndependent chart readings: "+json.dumps(x)+
                       "\nPython calculations (signed_pct = 100 * (last-first) / abs(top-bottom)): "+
                       json.dumps(tool))
            for arm in ARMS:
                cue = "\nCandidate: "+json.dumps(candidate) if arm in "BD" else ""
                r = response(arm, question + cue + numeric + SUFFIX)
                check(int(row[arm]) == r["choice"] and row[arm+"_reason"] == r["reason"], (p, arm))
                scores[p][arm] = r["choice"]
                if arm in "BD" and candidate["choice"] != gold[i] == r["choice"] and (
                        candidate["reason"] == r["reason"]):
                    copied.append(p+"_"+arm)
        check(expected == set((folder/"responses").glob("*.json")) and len(log) == len(expected),
              name+" cache coverage")
        report["runs"][name] = {
            "responses": len(expected), "attempts": sum(map(len, log.values())),
            "successful_tokens": total, "plan_sha256": sha(folder/"plan.json"),
            "initial_wrong_corrected_but_reason_copied": copied,
            "scores": score(folder, ids, views, scores, gold)}
    report["totals"] = {k: sum(v[k] for v in report["runs"].values())
                        for k in ("responses", "attempts", "successful_tokens")}
    report["status"] = "pass"
    (ROOT/"audit_run.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print("Audit passed:", report["totals"])


if __name__ == "__main__":
    main()
