"""Recreate the three separate 200-image solver runs in a fresh directory.

Run after the original extraction. Uses the same infer.py as the original solver.
Linux example: python trend_replay.py /scratch/my-new-run --device 2
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tarfile

from prepare import ROOT, PICTURES, PROMPTS
from trend_inputs import ARMS, pack


def setup(destination):
    destination.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory() as tmp:
        path = Path(tmp)/"trend_inputs.tgz"
        pack(path)
        with tarfile.open(path, mode="r:gz") as archive:
            for member in archive:
                target = (destination/member.name).resolve()
                assert target.is_relative_to(destination) and member.isfile()
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(archive.extractfile(member).read())
    for arm in ARMS:
        directory = destination/arm
        code = directory/"vis_repro"
        (code/"run").mkdir(exist_ok=True,parents=True)
        if arm == "control":
            (code/"run"/"extract").symlink_to(ROOT/"run"/"extract",target_is_directory=True)
        (directory/"inv100").symlink_to(PICTURES, target_is_directory=True)
        (directory/"review").mkdir()
        shutil.copy2(PROMPTS,directory/"review"/PROMPTS.name)
        for f in ("infer.py","prepare.py","fetch_weights.py","inputs.jsonl","inputs_verified.json","weights.json"):
            shutil.copy2(ROOT/f,code/f)
        assert len(list((code/"run"/"extract").glob("*.json"))) == 200


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    parser.add_argument("--device",required=True,help="One free CUDA device, e.g. 2")
    parser.add_argument("--prepare-only",action="store_true")
    args = parser.parse_args()
    dest = args.destination.resolve()
    setup(dest)
    if args.prepare_only:
        return
    env = dict(os.environ,CUDA_VISIBLE_DEVICES=args.device,OMP_NUM_THREADS="4",MKL_NUM_THREADS="4",
               OPENBLAS_NUM_THREADS="1",PYTHONNOUSERSITE="1")
    results = dest/"results"
    results.mkdir()
    for arm in ARMS:
        wd = dest/arm/"vis_repro"
        subprocess.run([sys.executable,"-u","-X","utf8",str(wd/"infer.py"),"--stage","solve",
                        "--pairs","100","--batch","16"],env=env,check=True)
        assert len(list((wd/"run"/"solve").glob("*.json"))) == 200
        config = json.loads((wd/"run"/"solve_config.json").read_text("utf8"))
        assert config == json.loads((ROOT/"run"/"solve_config.json").read_text("utf8"))
        shutil.copytree(wd/"run"/"solve",results/("trend_"+arm))
        shutil.copy2(wd/"run"/"solve_config.json",results/("trend_"+arm+"_config.json"))


if __name__ == "__main__":
    main()
