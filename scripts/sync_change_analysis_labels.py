#!/usr/bin/env python3
"""Synchronize missing change-analysis labels without overwriting existing labels."""
import argparse
import json
import subprocess
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config/change-analysis-labels.json"


def run(*args):
    result = subprocess.run(["gh", *args],capture_output=True,text=True,check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "GitHub CLI failed")
    return result.stdout


def sync(repository, config=DEFAULT_CONFIG, apply=False):
    definitions = json.loads(Path(config).read_text(encoding="utf-8"))["labels"]
    existing = json.loads(run("label","list","--repo",repository,"--limit","1000","--json","name"))
    names = {item["name"] for item in existing}
    missing = [item for item in definitions if item["name"] not in names]
    for item in missing:
        print(("create" if apply else "missing")+": "+item["name"])
        if apply:
            run("label","create",item["name"],"--repo",repository,"--color",item["color"],"--description",item["description"])
    return len(missing)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--repository",required=True)
    parser.add_argument("--config",type=Path,default=DEFAULT_CONFIG)
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    try:
        count=sync(args.repository,args.config,args.apply)
        print(f"missing labels: {count}")
        return 0
    except (OSError,ValueError,KeyError,RuntimeError,json.JSONDecodeError) as error:
        print(f"Unable to synchronize labels: {error}")
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
