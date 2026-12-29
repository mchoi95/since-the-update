"""Daily check. Downloads only what changed, writes facts and findings, then deletes the installer.

  python -m stu.check                         check every app
  python -m stu.check --only slack-mac        check one
  python -m stu.check --add slack-mac URL...  look at one more official release (oldest first)
  python -m stu.check --recompare             rebuild findings from saved facts
  python -m stu.check --alarm                 fail loudly if an app has been unreadable for days
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import tempfile

from . import fetch
from .diff import compare, level
from .facts import RULES_VERSION, HERE, scan_folder
from .unpack import unpack

DATA = os.path.join(HERE, "data")
APPS = json.load(open(os.path.join(HERE, "apps.json"), encoding="utf-8"))["apps"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1, ensure_ascii=False, sort_keys=True)
        f.write("\n")


def history_path(key):
    return os.path.join(DATA, "history", f"{key}.json")


def facts_path(rel):
    return os.path.join(DATA, rel)


def examine(app, platform, urls):
    """Download, read and delete. Returns the main file's fingerprint, the total size and the facts."""
    hosts = app["platforms"][platform]["hosts"]
    with tempfile.TemporaryDirectory(prefix="stu-") as tmp:
        folder, notes, total, first = os.path.join(tmp, "open"), {"locked": [], "failed": []}, 0, None
        for i, url in enumerate(urls):
            name = os.path.basename(url.split("?")[0])
            part = url.split("/")[-3] if len(urls) > 1 and i else "app"
            installer = os.path.join(tmp, f"{i}-{name}")
            sha, size = cached(url, hosts, installer)
            first, total = first or sha, total + size
            got = unpack(installer, os.path.join(folder, part) if len(urls) > 1 else folder)
            os.remove(installer)
            for k in notes:
                notes[k] += got[k]
        facts = scan_folder(folder, app["own"], notes, platform)
    return first, total, facts


def cached(url, hosts, dest):
    """While tuning the rules I keep downloads in STU_CACHE so I don't ask the companies' servers twice."""
    store = os.environ.get("STU_CACHE")
    if not store:
        return fetch.download(url, hosts, dest)
    kept = os.path.join(store, hashlib.sha256(url.encode()).hexdigest()[:20])
    if not os.path.exists(kept):
        fetch.download(url, hosts, kept + ".part")
        os.replace(kept + ".part", kept)
    os.symlink(kept, dest)
    with open(kept, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest(), os.path.getsize(kept)


def kinds_and_platform(key):
    app_id, platform = key.rsplit("-", 1)
    app = next(a for a in APPS if a["id"] == app_id)
    return app, platform


def record(key, found, sha, size, facts, seen=None):
    app, platform = kinds_and_platform(key)
    hist = load(history_path(key), {"key": key, "releases": []})
    version = found.get("version") or facts.get("inner_version") or "unknown"
    slug = re.sub(r"[^0-9A-Za-z.]+", "-", version)
    if any(r["slug"] == slug for r in hist["releases"]):
        slug += "-" + sha[:6]
    rel = f"facts/{key}/{slug}.json"
    release = {"version": version, "slug": slug, "seen": seen or now(), "url": found["url"], "sha256": sha, "size": size,
               "modified": found.get("modified"), "facts": rel, "rules": RULES_VERSION, "fetched": [u.split("?")[0] for u in found["fetch"]]}
    archive = app["platforms"][platform]["source"].get("archive")
    if archive:  # the address always holds the newest version, so point at the numbered copy instead
        release["url"] = archive.format(version=version)
        release["fetched"] = [release["url"]]
    save(facts_path(rel), facts)
    prev = hist["releases"][-1] if hist["releases"] else None
    if prev:
        old = load(facts_path(prev["facts"]), None)
        if old and old["rules"] != RULES_VERSION:
            old = refresh(app, platform, prev)
        if old:
            release["compared_to"] = prev["version"]
            release["findings"] = compare(old, facts, platform, app["kinds"])
            release["level"] = level(release["findings"])
        else:
            release["fresh_start"] = True
    hist["releases"].append(release)
    save(history_path(key), hist)
    return release


def refresh(app, platform, prev):
    """My rules changed since the last look. Reread the old release with the new rules, or start again."""
    try:
        sha, _, facts = examine(app, platform, prev["fetched"])
    except Exception as e:
        print(f"  could not reread {prev['version']}: {e}")
        return None
    if sha != prev["sha256"]:
        return None
    save(facts_path(prev["facts"]), facts)
    prev["rules"] = RULES_VERSION
    return facts


def check(key, status):
    app, platform = kinds_and_platform(key)
    spec = app["platforms"][platform]
    entry = status.setdefault(key, {})
    entry["tried"] = now()
    try:
        found = fetch.discover(spec["source"], spec["hosts"])
        hist = load(history_path(key), {"releases": []})
        last = hist["releases"][-1] if hist["releases"] else None
        if last and entry.get("marker") == found["marker"]:
            result = "unchanged"
        else:
            sha, size, facts = examine(app, platform, found["fetch"])
            if last and last["sha256"] == sha:
                result = "unchanged"
            else:
                release = record(key, found, sha, size, facts)
                result = f"new: {release['version']}, {len(release.get('findings', []))} findings"
        entry.update(ok=True, checked=now(), marker=found["marker"])
        entry.pop("error", None)
    except Exception as e:
        entry.update(ok=False, error=f"{type(e).__name__}: {e}"[:300])
        result = "FAILED " + entry["error"]
    print(f"{key}: {result}", flush=True)
    return entry["ok"]


def recompare():
    for app in APPS:
        for platform in app["platforms"]:
            key = f"{app['id']}-{platform}"
            hist = load(history_path(key), None)
            if not hist:
                continue
            for prev, cur in zip(hist["releases"], hist["releases"][1:]):
                a, b = load(facts_path(prev["facts"]), None), load(facts_path(cur["facts"]), None)
                if a and b and a["rules"] == b["rules"]:
                    cur["findings"] = compare(a, b, platform, app["kinds"])
                    cur["level"] = level(cur["findings"])
            save(history_path(key), hist)


def alarm():
    limit = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    stuck = [k for k, s in load(os.path.join(DATA, "status.json"), {}).items() if not s.get("ok") and s.get("checked", "") < limit]
    if stuck:
        sys.exit("Unreadable for three days or more: " + ", ".join(stuck) + ". The company may have moved its download.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--only", action="append")
    p.add_argument("--add", nargs="+", metavar="KEY URL")
    p.add_argument("--version")
    p.add_argument("--recompare", action="store_true")
    p.add_argument("--alarm", action="store_true")
    a = p.parse_args()
    if a.alarm:
        return alarm()
    if a.recompare:
        return recompare()
    if a.add:
        key, *urls = a.add
        app, platform = kinds_and_platform(key)
        hosts = app["platforms"][platform]["hosts"]
        with fetch.open_url(urls[0], hosts, "HEAD") as r:
            modified = r.headers.get("Last-Modified")
        sha, size, facts = examine(app, platform, urls)
        r = record(key, {"url": urls[0], "fetch": urls, "version": a.version, "modified": modified}, sha, size, facts)
        print(f"{key}: added {r['version']}, {len(r.get('findings', []))} findings")
        return
    path = os.path.join(DATA, "status.json")
    status = load(path, {})
    keys = a.only or [f"{app['id']}-{pl}" for app in APPS for pl in app["platforms"]]
    good = [check(k, status) for k in keys]
    save(path, status)
    if good and not any(good):
        sys.exit("every check failed")


if __name__ == "__main__":
    main()
