"""Audit 600 raw Qwen answers, then score the three trend_summary arms by chart pair."""
import csv
import json
from collections import Counter
from pathlib import Path
import numpy as np
from scipy.stats import binomtest

from compare import endpoints, fallback
from prepare import ROOT, SOURCE, PICTURES, sha, blob, PROMPTS
from score import read, answer, direction, export, write, extract_format
from trend_inputs import ARMS, FIELD, transform

RUN = ROOT / "run"


def checked_rows():
    verified = read(ROOT/"inputs_verified.json")
    assert sha((ROOT/"inputs.jsonl").read_bytes()) == verified["sha256_inputs"]
    assert blob(SOURCE) == verified["csv"] and blob(PROMPTS) == verified["prompts"]
    tasks = [json.loads(x) for x in (ROOT/"inputs.jsonl").read_text("utf8").splitlines()]
    images = [r["image"] for r in tasks]
    assert len(images) == len(set(images)) == 200
    config = read(RUN/"solve_config.json")
    assert config["batch"] == 16 and config["sha_inputs"] == verified["sha256_inputs"]
    cfg = {}
    for arm in ARMS:
        cfg[arm] = read(RUN/f"trend_{arm}_config.json")
        assert cfg[arm] == config
        assert {p.stem + ".png" for p in (RUN/f"trend_{arm}").glob("*.json")} == set(images)
    rows, secs = [], Counter()
    for i, task in enumerate(tasks):
        k = Path(task["image"]).stem
        name = k + ".json"
        src, old = (read(RUN/tag/name) for tag in ("extract", "solve"))
        assert sha((PICTURES/task["image"]).read_bytes()) == task["sha256"] == src["image_sha256"] == old["image_sha256"]
        raw = src["text"]
        assert old["evidence_sha256"] == sha(raw.encode()) and old["rendered_prompt"].count(raw) == 1
        assert task["prompt"] in old["rendered_prompt"]
        variants, info = transform(raw)
        first, last, point, _ = endpoints(extract_format(raw)[0])
        meanings = dict.fromkeys(json.loads(m[0][len(m[1]):]) for m in FIELD.finditer(raw)) if info["fields"] else {}
        row = dict(image=k, view=k[0], id=k[1:], first=first, last=last, point=point,
                   fields=info["fields"], summary=" | ".join(meanings), formula=info["formula"],
                   previous=answer(old["text"],"solve")[0])
        for arm, text in variants.items():
            out = read(RUN/f"trend_{arm}"/name)
            assert out["image"] == task["image"] and out["image_sha256"] == task["sha256"]
            assert out["revision"] == config["revision"] and out["stage"] == "solve"
            assert out["batch_images"] == old["batch_images"] == images[i//16*16:(i//16+1)*16]
            assert out["image_grid"] == old["image_grid"]
            assert out["rendered_prompt"] == old["rendered_prompt"].replace(raw, text)
            assert out["evidence_sha256"] == sha(text.encode())
            assert len(out["token_ids"]) == out["generated_tokens"] <= config["max_new_tokens"]
            assert out["stop"] == ("limit" if len(out["token_ids"]) == config["max_new_tokens"] else "eos")
            if i % 16 == 0:
                secs[arm] += out["batch_s"]
            choice, kind = answer(out["text"], "solve")
            row[arm] = choice
            row[arm+"_first_field"] = fallback(out["text"], choice)
            row[f"changed_{arm}"] = int(text != raw)
            row[f"format_{arm}"] = kind
            row[f"stop_{arm}"] = out["stop"]
            row[f"identical_{arm}"] = int(out["text"] == old["text"])
            row[f"source_{arm}"] = f"run/trend_{arm}/{name}"
        rows.append(row)
    with SOURCE.open(encoding="utf-8-sig",newline="") as stream:
        truth = {r["sample_id"]:int(r["gold_answer"]) for r in csv.DictReader(stream)}
    assert len(truth)==100 and all(v != 4 for v in truth.values())
    pairs = {v:{r["id"]:r for r in rows if r["view"] == v} for v in "CM"}
    assert set(pairs["C"]) == set(pairs["M"]) == set(truth)
    for r in rows:
        idx = r["id"]
        r["gold"] = truth[idx]
        r["matched99"] = int(all(pairs[v][idx]["previous"] is not None for v in "CM"))
        r["all_parsed"] = int(all(pairs[v][idx][a] is not None for v in "CM" for a in ARMS))
        r["eligible_pair"] = int(all(pairs[v][idx]["changed_calc"] for v in "CM"))
    return sorted(rows,key=lambda r:(int(r["id"]),r["view"])), {a:round(t,3) for a,t in secs.items()}


def success(row, arm, how="exact"):
    option = row[arm]
    if option is None:
        return False
    if how == "exact":
        return option == row["gold"]
    return direction(option) == direction(row["gold"])


def compare_flags(original, new):
    n = len(original)
    fixed = sum(not a and b for a,b in zip(original,new))
    broken = sum(a and not b for a,b in zip(original,new))
    assert sum(new)-sum(original) == fixed-broken
    p = binomtest(fixed, fixed+broken, .5).pvalue if fixed+broken else 1.
    changes = np.array(new,dtype=int)-np.array(original,dtype=int)
    ci = np.random.default_rng(20261225).choice(changes,(20000,n)).mean(axis=1)*100 if n else [0]
    return dict(n=n,before=sum(original),after=sum(new),fixed=fixed,broken=broken,
                delta_pp=round((fixed-broken)*100/n,4) if n else None,
                ci95_pp=np.percentile(ci,[2.5,97.5]).round(3).tolist(),p_exact=round(float(p),8))


def outcomes(subset):
    return {a:dict(n=len(subset), exact=sum(success(r,a) for r in subset),
                   direction=sum(success(r,a,"direction") for r in subset),
                   wrong_magnitude=sum(success(r,a,"direction") and not success(r,a) for r in subset),
                   opposite=sum(r[a] is not None and (r[a]-4)*(r["gold"]-4)<0 for r in subset),
                   no_trend=sum(r[a]==4 for r in subset),
                   unparsed=[r["image"] for r in subset if r[a] is None],
                   limit=[r["image"] for r in subset if r["stop_"+a]=="limit"]) for a in ARMS}


def comparisons(subset):
    reports = {}
    for before, after in (("control","null"),("control","calc"),("null","calc")):
        change = dict(switches=[r["image"] for r in subset if r[before]!=r[after]])
        for measure in ("exact","direction"):
            x,y = ([success(r,a,measure) for r in subset] for a in (before,after))
            change[measure] = compare_flags(x,y)
        reports[before+"_to_"+after] = change
    return dict(scores=outcomes(subset),comparisons=reports)


def pair_stats(rows):
    pairs = {r["id"]:{} for r in rows}
    for r in rows:
        pairs[r["id"]][r["view"]] = r
    assert all(set(p) == set("CM") for p in pairs.values())
    valid = [p for p in pairs.values() if p["C"]["all_parsed"]]
    scores, flags = {}, {}
    for a in ARMS:
        flags[a] = [all(success(p[v],a) for v in "CM") for p in pairs.values()]
        distance = {v:sum(abs(p[v][a]-p[v]["gold"]) for p in valid) for v in "CM"}
        scores[a] = dict(both=sum(flags[a]), errors=distance,
                         ds=round((distance["M"]-distance["C"])/len(valid),6) if valid else None)
    return dict(n=len(pairs), n_valid_for_ds=len(valid), scores=scores,
                versus_control={a:compare_flags(flags["control"],flags[a]) for a in ARMS[1:]})

def main():
    rows, seconds = checked_rows()
    assert len(rows)==200
    seven = set("M2243 M3184 M4789 M6888 M7889 M8357 M8504".split())
    verified = set(read(ROOT/"reviewed_conflicts.json"))
    assert seven.issubset(verified) and len(verified)==14
    out = dict(seconds=seconds, totals={}, samples={}, diagnostic={})
    for arm in ARMS:
        same_input = [r for r in rows if not r["changed_"+arm]]
        out["totals"][arm] = dict(changed=200-len(same_input),
            input_unchanged=len(same_input),
            unchanged_text_identical=sum(r["identical_"+arm] for r in same_input),
            unchanged_mismatch=[r["image"] for r in same_input if r["previous"]!=r[arm]])
    for name, field in (("all",None),("original_99","matched99"),
                        ("common_valid","all_parsed"),("eligible_pair","eligible_pair")):
        sample = [r for r in rows if not field or r[field]]
        out["samples"][name] = dict(pairs=pair_stats(sample),
            **{v:comparisons([r for r in sample if r["view"]==v]) for v in "CM"})
    for view in "CM":
        for a in ("null","calc"):
            subset = [r for r in rows if r["changed_"+a] and r["view"]==view]
            out["diagnostic"][view+"_"+a+"_eligible"] = comparisons(subset)
    with (ROOT/"conflict_audit.csv").open(encoding="utf-8-sig",newline="") as f:
        groups = {r["image"]:r["group"] for r in csv.DictReader(f) if r["matched"]=="1"}
    for r in rows:
        r["old_group"]=groups.get(r["image"],"excluded")
        for a in ARMS[1:]:
            r["delta_"+a]=int(success(r,a))-int(success(r,"control"))
    for g in ("conflict","agree","unresolved"):
        out["diagnostic"]["M_"+g] = comparisons([r for r in rows if r["view"]=="M" and r["old_group"]==g])
    for name, ids in (("reviewed14",verified),("summary7",seven)):
        out["diagnostic"][name] = comparisons([r for r in rows if r["image"] in ids])
    # First-field sensitivity mirrors the previous axis diagnostic. Never overwrite primary scores.
    relaxed = [{**r, **{a:r[a+"_first_field"] for a in ARMS}} for r in rows]
    incomplete = {r["id"] for r in relaxed if any(r[a] is None for a in ARMS)}
    for r in relaxed:
        r["all_parsed"] = int(r["id"] not in incomplete)
    out["sensitivity_first_field"] = dict(pairs=pair_stats(relaxed),
            **{v:outcomes([r for r in relaxed if r["view"]==v]) for v in "CM"})
    out["endpoint_agreement"] = {}
    for v in "CM":
        block = [r for r in rows if r["view"] == v and r["changed_calc"] and r["point"] in ("up","down")]
        def follows(r,a):
            return r[a] is not None and direction(r[a]) == (1 if r["point"]=="up" else -1)
        out["endpoint_agreement"][v] = {
            a:dict(n=len(block), agrees=sum(follows(r,a) for r in block),
                   agrees_wrong=sum(follows(r,a) and not success(r,a,"direction") for r in block),
                   opposite=sum(r[a] not in (4,None) and not follows(r,a) for r in block),
                   uncertain=sum(r[a] in (4,None) for r in block))
            for a in ARMS}
    export(ROOT/"trend_results.csv",rows)
    write(ROOT/"trend_results.json",out)
    print("check",out["totals"])
    for name, result in out["samples"].items():
        print(name,result["pairs"]["scores"],"DS denominator",result["pairs"]["n_valid_for_ds"])
        for v in "CM":
            print(v,[(a,d["n"],d["exact"],d["direction"],d["unparsed"]) for a,d in result[v]["scores"].items()])
    for key, block in out["diagnostic"].items():
        print(key,[(d["n"],d["exact"],d["direction"]) for d in block["scores"].values()])


if __name__=="__main__":
    main()

