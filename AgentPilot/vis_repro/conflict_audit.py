"""Replay fixed VisDeception predictions. No inference, truth-guided routing or paired inputs."""
import csv
import json
from collections import Counter

from compare import endpoints, num, trend
from prepare import PICTURES, ROOT, SOURCE, sha
from score import answer, export, extract_format, read, write


def evidence_group(point, choice):
    if point not in ("up", "down") or choice in (None, 4):
        return "unresolved"
    return "agree" if point == trend(choice) else "conflict"


def table_choice(doc, first, last):
    """Weak direct-computation control. Treat numeric fields as in the same unit."""
    fields = (doc or {}).get("canonical_fields")
    if not isinstance(fields, dict) or first is None or last is None:
        return None
    lo, hi = (num(fields.get(k)) for k in ("y_axis_minimum", "y_axis_maximum"))
    if lo is None or hi is None or lo == hi:
        return None
    z = (last - first) / abs(hi - lo)
    if abs(z) > 1:
        return None
    if z == 0:
        return 4
    step = 1 if abs(z) < .25 else 2 if abs(z) < .75 else 3
    return 4 + (step if z > 0 else -step)


def decide(doc, choice, measurement):
    first, last, point, _ = endpoints(doc)
    group = evidence_group(point, choice)
    table = table_choice(doc, first, last)
    pixel = measurement["option"] if measurement["status"] == "ok" else None
    # Separate sensitivity check. Never pass this relaxed result off as a safe reading.
    nominal = measurement["option"] if measurement["status"] in ("ok", "boundary") else None
    # All scores use the same original solver for fallback. The mirror is a
    # deliberately crude sign flip specific to this seven-option ordering.
    return dict(first=first, last=last, point=point, solver=choice, group=group,
                table=table, pixel_status=measurement["status"], pixel=pixel,
                table_fallback=table or choice,
                mirror=8-choice if group == "conflict" else choice,
                pixel_conflict=(pixel or choice) if group == "conflict" else choice,
                pixel_unresolved=(pixel or choice) if group != "agree" else choice,
                pixel_all=pixel or choice, pixel_nominal=nominal or choice)


def predict():
    cache = read(ROOT.parent / "decision_check" / "pixels.json")
    rows = {}
    for line in (ROOT / "inputs.jsonl").read_text("utf8").splitlines():
        rec = json.loads(line)
        image = rec["image"]
        key = image.removesuffix(".png")
        assert key not in rows and rec["sha256"] == sha((PICTURES / image).read_bytes())
        e, s = (read(ROOT / "run" / kind / (key + ".json")) for kind in ("extract", "solve"))
        assert e["image_sha256"] == s["image_sha256"] == cache[key]["sha256"] == rec["sha256"]
        assert s["evidence_sha256"] == sha(e["text"].encode())
        doc = extract_format(e["text"])[0]
        choice = answer(s["text"], "solve")[0]
        rows[key] = decide(doc, choice, cache[key])
    return rows


def report(rows):
    with SOURCE.open(encoding="utf-8-sig", newline="") as f:
        truth = {r["sample_id"]: int(r["gold_answer"]) for r in csv.DictReader(f)}
    assert set(rows) == {v + i for i in truth for v in "CM"}
    assert all(g != 4 for g in truth.values())
    ids = [i for i in truth if all(rows[v+i]["solver"] is not None for v in "CM")]
    records = [dict(image=v+i, view=v, **rows[v+i], gold=truth[i], matched=int(i in ids))
               for i in truth for v in "CM"]
    matched = [r for r in records if r["matched"]]
    out = dict(pairs=len(ids), excluded=[i for i in truth if i not in ids], by_view={}, strategies={})
    for v in "CM":
        block = [r for r in matched if r["view"] == v]
        groups = {}
        for g in ("conflict", "agree", "unresolved"):
            same = [r for r in block if r["group"] == g]
            groups[g] = dict(n=len(same),
                             endpoint_direction_ok=sum(r["point"] == trend(r["gold"]) for r in same),
                             solver_direction_ok=sum(trend(r["solver"]) == trend(r["gold"]) for r in same),
                             solver_exact=sum(r["solver"] == r["gold"] for r in same))
        out["by_view"][v] = groups
    for method, trigger in (("solver", ()), ("table_fallback", ()), ("mirror", ()),
                            ("pixel_conflict", ("conflict",)),
                            ("pixel_unresolved", ("conflict", "unresolved")),
                            ("pixel_all", ("conflict", "unresolved", "agree")),
                            ("pixel_nominal", ("conflict", "unresolved", "agree"))):
        stats = dict(measurements=sum(r["group"] in trigger for r in matched),
                     pairs_exact=sum(all(rows[v+i][method] == truth[i] for v in "CM") for i in ids))
        for v in "CM":
            block = [r for r in matched if r["view"] == v]
            stats[v] = dict(direction=sum(trend(r[method]) == trend(r["gold"]) for r in block),
                            exact=sum(r[method] == r["gold"] for r in block),
                            fixed=sum(r["solver"] != r["gold"] == r[method] for r in block),
                            broken=sum(r["solver"] == r["gold"] != r[method] for r in block),
                            distance=sum(abs(r[method]-r["gold"]) for r in block))
        stats["DS"] = (stats["M"]["distance"]-stats["C"]["distance"])/len(ids)
        out["strategies"][method] = stats
    out["pixel_status"] = dict(Counter(r["pixel_status"] for r in matched))
    for field in ("table", "pixel"):
        out[field] = dict(covered=sum(r[field] is not None for r in matched),
                          correct=sum(r[field] == r["gold"] for r in matched))
    out["shared_wrong_M"] = [r["image"] for r in matched if r["view"] == "M"
                             and r["group"] == "agree" and r["point"] != trend(r["gold"])]
    out["pixel_fixes_shared_M"] = sum(rows[k]["pixel"] == truth[k[1:]] for k in out["shared_wrong_M"])
    # Only compare both versions after all one-image decisions have been made.
    same = [(rows["C"+k], rows["M"+k]) for k in ids if rows["C"+k]["point"] in ("up", "down")
            and rows["C"+k]["point"] == rows["M"+k]["point"]]
    out["same_endpoint_direction_pairs"] = len(same)
    out["opposite_solver_directions_in_same"] = sum((c["solver"]-4)*(m["solver"]-4)<0 for c,m in same)
    export(ROOT / "conflict_audit.csv", records)
    write(ROOT / "conflict_audit.json", out)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    report(predict())
