"""The proof: compare versions of the harmless fake app and score the result against known answers."""
import json
import os
import sys
import tempfile

from .check import DATA, HERE, save
from .diff import compare
from .facts import scan_installer

DIST = os.path.join(HERE, "fake-app", "dist")
# What 1.1.0 really does, from fake-app/ANSWERS.md, and the finding that should name it.
ANSWERS = {"computer name and user name": "cap:device-name", "network cards": "cap:device-id", "amount of memory": "cap:hardware", "a new web address": "host:unknown"}


def facts(version, platform):
    with tempfile.TemporaryDirectory() as tmp:
        return scan_installer(os.path.join(DIST, f"PocketNotes-{version}-{platform}.zip"), tmp, platform=platform)


def run():
    result, ok = {"platforms": []}, True
    alarms = caught = 0
    for platform, name in (("mac", "Mac"), ("win", "Windows")):
        base = facts("1.0.0", platform)
        innocent = compare(base, facts("1.0.1-innocent", platform), platform, ["notes"])
        quiet = compare(base, facts("1.1.0", platform), platform, ["notes"])
        ids = {f["id"] for f in quiet}
        hit = [a for a, i in ANSWERS.items() if i in ids]
        extra = ids - set(ANSWERS.values())
        alarms += len(innocent) + len(extra)
        caught += len(hit)
        ok = ok and len(hit) == len(ANSWERS) and not innocent and not extra
        result["platforms"].append({"name": name, "findings": quiet, "score": f"I noticed {len(hit)} of the {len(ANSWERS)} things it added."})
    total = len(ANSWERS) * 2
    result["caught"] = f"I noticed {caught} of the {total} changes across Mac and Windows."
    result["innocent"] = "I stayed quiet, as I should." if not alarms else f"I raised {alarms} false alarms."
    return result, ok


if __name__ == "__main__":
    result, ok = run()
    save(os.path.join(DATA, "test", "results.json"), result)
    print(result["caught"], result["innocent"])
    sys.exit(0 if ok else 1)
