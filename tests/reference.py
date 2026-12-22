from pathlib import Path
import json
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def invoke(*args, fail=False, binary=False):
    result = subprocess.run(["transfusion", "run", "--", *map(str, args)], cwd=ROOT, timeout=60, capture_output=True)
    if fail:
        if result.returncode != 2 or result.stdout or not result.stderr.startswith(b"daybook:"):
            raise AssertionError((args, result.returncode, result.stdout[:200], result.stderr[:300]))
        return result.stderr.decode()
    if result.returncode or result.stderr:
        raise AssertionError((args, result.returncode, result.stdout[:200], result.stderr[:300]))
    return result.stdout if binary else result.stdout.decode()


def query(*args):
    return json.loads(invoke(*args, "--json"))
