"""Build matched solver inputs from cached extractions. The transformation sees only the raw text."""
import io
import json
import re
import sys
import tarfile
from decimal import Decimal
from pathlib import Path

from compare import endpoints, series
from prepare import ROOT, sha
from score import extract_format, read

# Leave indentation, Markdown fences, duplicate keys and every non-target byte untouched.
FIELD = re.compile(r'("trend_summary"\s*:\s*)"(?:\\.|[^"\\])*"')
ARMS = ("control", "null", "calc")


def transform(raw):
    doc = extract_format(raw)[0]
    versions = {a: raw for a in ARMS}
    first, last, signal, _ = endpoints(doc)
    info = dict(point=signal, fields=0, formula="")
    if doc is None:
        return versions, info
    clean, count = FIELD.subn(lambda m: m[1] + "null", raw)
    info["fields"] = count
    if not count:
        return versions, info
    versions["null"] = clean
    if first is not None and last is not None:
        points = next(series(doc))[0]
        x0, x1 = points[0]["x"], points[-1]["x"]
        a, b = Decimal(str(first)), Decimal(str(last))
        formula = (f"First ({x0}): {a:f}. Last ({x1}): {b:f}. "
                   f"Net change (last - first): ({b:f}) - ({a:f}) = {b-a:+f}.")
        versions["calc"] = FIELD.sub(lambda m: m[1] + json.dumps(formula, ensure_ascii=False), raw)
        info["formula"] = formula
        assert FIELD.sub(lambda m: m[1] + "null", versions["calc"]) == clean
    for arm in ("null", "calc"):
        changed = extract_format(versions[arm])[0]
        assert changed is not None and endpoints(changed)[:3] == (first, last, signal)
    return versions, info


def pack(path):
    items = [json.loads(row) for row in (ROOT/"inputs.jsonl").read_text("utf8").splitlines()]
    counts = dict.fromkeys(ARMS, 0)
    with tarfile.open(path, "w:gz") as archive:
        for task in items:
            name = Path(task["image"]).stem + ".json"
            record = read(ROOT/"run"/"extract"/name)
            assert record["image_sha256"] == task["sha256"] and record["stage"] == "extract"
            variants, _ = transform(record["text"])
            for arm, content in variants.items():
                counts[arm] += int(content != record["text"])
                if arm == "control":
                    continue
                item = dict(stage="extract", image_sha256=task["sha256"], text=content,
                            original_text_sha256=sha(record["text"].encode()), intervention=arm)
                buf = json.dumps(item, ensure_ascii=False).encode()
                member = tarfile.TarInfo(f"{arm}/vis_repro/run/extract/{name}")
                member.size, member.mode = len(buf), 0o600
                archive.addfile(member, io.BytesIO(buf))
    print("images", len(items), "changed inputs", counts, "archive", sha(path.read_bytes()))


if __name__ == "__main__":
    pack(Path(sys.argv[1]))

