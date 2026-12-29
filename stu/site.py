"""Build the whole site as plain pages. No trackers, no outside requests. Usage: python -m stu.site OUT"""
import datetime
import json
import os
import shutil
import sys
from email.utils import parsedate_to_datetime
from html import escape as e

from .check import APPS, DATA, HERE, history_path, load
from .diff import CAP, COULD, UNSURE, is_expected
from .facts import HOSTS

CONFIG = json.load(open(os.path.join(HERE, "apps.json"), encoding="utf-8"))
SITE, REPO = CONFIG["site_url"], CONFIG["repo_url"]
ON = {"mac": "Mac", "win": "Windows"}
FLAG = '<span class="flag">Worth a look</span>'
GROUPS = [("look", "What it can look at"), ("talk", "Who it might talk to"), ("hidden", "Hidden or scrambled")]


def day(iso):
    d = datetime.datetime.strptime(iso[:10], "%Y-%m-%d")
    return f"{d.day} {d.strftime('%B %Y')}"


def dated(r):
    """The date on the company's own file, if its server gives one."""
    if not r.get("modified"):
        return ""
    d = parsedate_to_datetime(r["modified"])
    return f"{d.day} {d.strftime('%B %Y')}"


def join(words):
    words = list(words)
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1] if words else ""


def small(f):
    t = f["title"]
    return t if f["id"].startswith(("host:", "gone:host")) and f["id"].count(":") > 1 else t[0].lower() + t[1:]


def mb(n):
    return f"{n / 1e6:.0f} MB" if n >= 1e6 else f"{max(1, n // 1000)} KB"


def page(out, path, title, body, about, current=""):
    up = "../" * path.count("/")
    nav = "".join(f'<a href="{up}{h}"{" aria-current=page" if current == t else ""}>{t}</a>'
                  for h, t in (("#apps", "Apps"), ("how/", "How I check"), ("test/", "The test")))
    url = SITE + path.replace("index.html", "")
    html = f"""<!doctype html>
<html lang="en" class="no-js">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{e(title)}</title>
<meta name="description" content="{e(about)}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(about)}">
<meta property="og:url" content="{e(url)}"><meta property="og:type" content="website"><meta property="og:image" content="{SITE}share.png">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{up}icon.svg" type="image/svg+xml">
<link rel="alternate" type="application/atom+xml" title="Since the Update" href="{up}feed.xml">
<link rel="stylesheet" href="{up}style.css">
<script src="{up}site.js" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to the page</a>
<header class="top"><div class="wrap"><a class="name" href="{up or './'}">Since the Update</a><nav aria-label="Main">{nav}</nav></div></header>
<main id="main"><div class="wrap">
{body}
</div></main>
<footer><div class="wrap">
<p>I read what's in an app's files. I don't watch what it does. Nothing here says a company did something wrong.</p>
<p><a href="{up}terms/">App terms</a> · <a href="{up}how/#limits">What I miss</a> · <a href="{REPO}/issues">Tell me I'm wrong</a> · <a href="{up}feed.xml">Feed</a> · <a href="{REPO}">Everything behind this site</a></p>
</div></footer>
</body>
</html>
"""
    full = os.path.join(out, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as fh:
        fh.write(html)


def label(text):
    return f'<span class="mark {"could" if text == COULD else "unsure"}">{e(text[0].upper() + text[1:])}</span>'


HOW = {"declared": "The app lists this openly in", "calls": "I found the part that can do this in", "address": "I found this address in", "hidden": "Found at"}


def evidence(f, links):
    rows = []
    for x in f["evidence"]:
        what = f"<code>{e(x['what'])}</code> " if x["how"] != "hidden" else f"{e(x['what'][0].upper() + x['what'][1:])}. "
        size = f" ({mb(x['size'])})" if x.get("size") else ""
        says = f"<br>In the app's own words: “{e(x['says'])}”" if x.get("says") else ""
        rows.append(f"<li>{what}{HOW[x['how']]} <code>{e(x['where'])}</code>{size}{says}</li>")
    return f'<details><summary>See the evidence</summary><ul class="fine">{"".join(rows)}</ul><p class="soft">{links}</p></details>'


def finding(f, links):
    return f"""<article class="finding">
<h3>{e(f['title'])}</h3>
{label(f['label'])}
<p class="say">{e(f['text'])}</p>
<dl><dt>What it means</dt><dd>{e(f['means'])}</dd>
<dt>Is it normal?</dt><dd>{e(f['normal'])}</dd>
<dt>What you can do</dt><dd>{e(f['do'])}</dd></dl>
{evidence(f, links)}
</article>"""


def verdict(r):
    if "findings" not in r:
        return ("I changed how I read apps, so I'm starting fresh from this version." if r.get("fresh_start")
                else "This is my first look, so there's nothing to compare it with yet.")
    fresh = [f for f in r["findings"] if not f["id"].startswith("gone:")]
    big = [f for f in fresh if f["attention"] >= 3]
    if big:
        # Uses each finding's own careful sentence, so the summary never sounds surer than the finding.
        told = " ".join(f["text"] for f in big[:2])
        rest = len(fresh) - len(big[:2])
        size = "smaller" if len(big) <= 2 else "other"
        more = "" if not rest else f" There's also one {size} change." if rest == 1 else f" There are also {rest} {size} changes."
        return f"Worth knowing: {told[0].lower() if told.startswith('It ') else told[0]}{told[1:]}{more}"
    if fresh:
        return f"Small changes only, to do with {join(small(f) for f in fresh)}."
    if r["findings"]:
        return "Nothing new that I can see. A few things I saw before are gone."
    return "Nothing new that I can see."


def findings_html(findings, links):
    out = []
    fresh = [f for f in findings if not f["id"].startswith("gone:")]
    for gid, title in GROUPS:
        items = [f for f in fresh if f["group"] == gid]
        out.append(f"<h2>{title}</h2>" + ("".join(finding(f, links) for f in items) or '<p class="none">Nothing new that I can see.</p>'))
    less = [f for f in findings if f["id"].startswith("gone:")]
    if less:
        out.append("<h2>No longer there</h2>" + "".join(finding(f, links) for f in less))
    return "\n".join(out)


def update_path(key, r):
    return f"update/{key}-{r['slug']}/index.html"


def update_page(out, app, platform, key, r):
    up = "../../"
    links = (f'<a href="{up}data/{e(r["facts"])}">Everything I noted about this version</a> · <a href="{e(r["url"])}">The official download</a> · '
             f'<a href="{REPO}/tree/main/rules">The rules I use</a>')
    facts = load(os.path.join(DATA, r["facts"]), {})
    cover = facts.get("coverage", {})
    versus = f"Compared with version {e(r['compared_to'])}. " if r.get("compared_to") else ""
    body = f"""<a class="back" href="{up}app/{app['id']}/">All about {e(app['name'])}</a>
<h1>{e(app['name'])} {e(r['version'])} for {ON[platform]}</h1>
<p class="verdict">{e(verdict(r))}</p>
<p class="soft">{versus}{"The company's file is dated " + dated(r) + ". " if dated(r) else ""}I read it on {day(r['seen'])}.</p>
{findings_html(r['findings'], links) if 'findings' in r else f'<p><a href="{up}app/{app["id"]}/#{platform}">See what it could already do</a></p>'}
<h2>What I checked</h2>
<p>I opened the official {mb(r['size'])} download and looked through {cover.get('files', 0):,} files. {'None' if not cover.get('engine_bytes') else mb(cover['engine_bytes'])} of what was inside is shared parts that many apps are built on, such as a browser engine. I don't report changes in those.</p>
<p>{links}</p>
<details><summary>Fingerprint of the file I read</summary><p class="soft">SHA-256: <code>{e(r['sha256'])}</code><br>{e(r['url'])}</p></details>"""
    page(out, update_path(key, r), f"{app['name']} {r['version']} for {ON[platform]}: what changed", body, verdict(r))


def app_page(out, app, histories):
    parts = [f'<a class="back" href="../../#apps">All apps</a><h1>{e(app["name"])}</h1><p class="lead">{e(app["about"])}{" Made by " + e(app["maker"]) + "." if app["maker"] != app["name"] else ""}</p>']
    if app.get("disclosure"):
        parts.append(f"<p>{e(app['disclosure'])}</p>")
    for platform in app["platforms"]:
        key = f"{app['id']}-{platform}"
        rel = histories[key]["releases"]
        parts.append(f'<h2 id="{platform}">On {ON[platform]}</h2>')
        if not rel:
            parts.append(f'<p class="none">{e(app["platforms"][platform].get("missing", "I have not been able to read this one yet."))}</p>')
            continue
        for r in reversed(rel):
            lv = r.get("level", "first")
            parts.append(f'<a class="line {lv}" href="../../{update_path(key, r).replace("index.html", "")}"><b>Version {e(r["version"])}{FLAG if lv == "look" else ""}</b>{e(verdict(r))}<small>{dated(r) or "Read on " + day(r["seen"])}</small></a>')
        facts = load(os.path.join(DATA, rel[-1]["facts"]), {})
        caps = sorted(facts.get("capabilities", {}), key=lambda c: -CAP[c]["attention"])
        rows = "".join(f"<li><b>{e(CAP[c]['title'])}</b>{e(CAP[c]['could'])} {e(CAP[c]['normal_yes'] if is_expected(CAP[c], app['kinds']) else CAP[c]['normal_no'])}</li>" for c in caps)
        names = sorted({v["name"] for v in facts["hosts"].values() if v["kind"] in HOSTS["kinds"]}, key=str.lower)
        other = sum(v["kind"] == "unknown" for v in facts["hosts"].values())
        talk = f"<p>{label(COULD)} It could contact {e(join(names))}.</p>" if names else "<p>I can't see an address for any outside measuring, advertising or crash-report service I know.</p>"
        quiet = sorted(set(facts.get("service_code", {})) - set(names), key=str.lower)
        talk += f"<p>{label(UNSURE)} It also contains code for sending reports to {e(join(quiet))}, but I can't see an address for {'it' if len(quiet) == 1 else 'them'}.</p>" if quiet else ""
        talk += f"<p>{label(UNSURE)} There are also {other} addresses I don't recognise. Many will be links you can click.</p>" if other else ""
        hid = len(facts["hidden"])
        parts.append(f"""<details><summary>What version {e(rel[-1]['version'])} could already do ({len(caps)})</summary><p>{label(COULD)}</p><ul class="can">{rows}</ul>
{talk}{f'<p>{label(UNSURE)} {hid} {"part is" if hid == 1 else "parts are"} hidden or scrambled.</p>' if hid else ''}
<p><a href="../../data/{e(rel[-1]['facts'])}">Everything I noted</a></p></details>""")
    page(out, f"app/{app['id']}/index.html", f"{app['name']}: what changed", "\n".join(parts), f"What each new version of {app['name']} could newly look at, who it might talk to, and what's hidden.")


def home(out, histories, status):
    rows = []
    for app in APPS:
        lines = []
        for platform in app["platforms"]:
            key = f"{app['id']}-{platform}"
            rel = histories[key]["releases"]
            if rel:
                r = rel[-1]
                late = "" if status.get(key, {}).get("ok", True) else " I couldn't check it last time."
                lines.append(f'<a class="line {r.get("level", "first")}" data-on="{platform}" href="{update_path(key, r).replace("index.html", "")}"><b>{ON[platform]}{FLAG if r.get("level") == "look" else ""}</b>{e(verdict(r))}<small>Version {e(r["version"])}{", " + dated(r) if dated(r) else ""}.{late}</small></a>')
            else:
                lines.append(f'<div class="line" data-on="{platform}"><b>{ON[platform]}</b>{e(app["platforms"][platform].get("missing", "I have not been able to read this one yet."))}</div>')
        rows.append(f'<li class="app"><h3><a href="app/{app["id"]}/">{e(app["name"])}</a>{f'<span>{e(app["maker"])}</span>' if app["maker"] != app["name"] else ""}</h3><div class="pair">{"".join(lines)}</div></li>')
    checks = [s["checked"] for s in status.values() if s.get("checked")]
    good = sum(1 for s in status.values() if s.get("ok"))
    when = f"I last looked on {day(max(checks))}, and could read {good} of {len(status)} downloads." if checks else "I haven't checked yet."
    look = [(app, pl, histories[f"{app['id']}-{pl}"]["releases"][-1]) for app in APPS for pl in app["platforms"]
            if histories[f"{app['id']}-{pl}"]["releases"] and histories[f"{app['id']}-{pl}"]["releases"][-1].get("level") == "look"]
    if look:
        news = "".join(f'<a class="line news" data-on="{pl}" href="{update_path(app["id"] + "-" + pl, r).replace("index.html", "")}"><b>{e(app["name"])} for {ON[pl]}</b>{e(verdict(r))}</a>' for app, pl, r in look)
        news = f"<h2>Worth a look right now</h2>{news}"
    else:
        news = "<h2>Worth a look right now</h2><p>Nothing. The latest updates I've read only have small changes, or none that I can see.</p>"
    body = f"""<h1>What could your apps do after their last update?</h1>
<p class="lead">I open each new version of five popular desktop apps, compare it with an earlier one, and tell you what's new in plain words.</p>
{news}
<h2 id="apps">The latest from each app</h2>
<p class="soft">{when}</p>
<div class="pick" role="group" aria-label="Which computer do you use?"><button value="both" aria-pressed="true">Both</button><button value="mac" aria-pressed="false">Mac</button><button value="win" aria-pressed="false">Windows</button></div>
<ul class="apps">{"".join(rows)}</ul>
<h2>What the labels mean</h2>
<p>Every finding has one of two labels.</p>
<p>{label(COULD)} The app contains what it would need. I don't know whether it ever uses it.</p>
<p>{label(UNSURE)} Something changed, but the files don't tell me what it's for.</p>
<p><a href="how/">How I check, and what I miss</a></p>"""
    page(out, "index.html", "Since the Update: what your apps could do now", body, "A plain-English look at what popular desktop apps could newly see, share or hide after each update.")


def feed(out, histories):
    items = []
    for app in APPS:
        for platform in app["platforms"]:
            key = f"{app['id']}-{platform}"
            items += [(r["seen"], app, platform, key, r) for r in histories[key]["releases"]]
    items.sort(key=lambda t: t[0], reverse=True)
    rows = "".join(f"<entry><title>{e(a['name'])} {e(r['version'])} for {ON[p]}</title><id>{SITE}{update_path(k, r).replace('index.html', '')}</id>"
                   f"<link href=\"{SITE}{update_path(k, r).replace('index.html', '')}\"/><updated>{s}</updated><summary>{e(verdict(r))}</summary></entry>\n"
                   for s, a, p, k, r in items[:40])
    updated = items[0][0] if items else "2026-01-01T00:00:00Z"
    with open(os.path.join(out, "feed.xml"), "w", encoding="utf-8") as fh:
        fh.write(f'<?xml version="1.0" encoding="utf-8"?>\n<feed xmlns="http://www.w3.org/2005/Atom"><title>Since the Update</title><id>{SITE}</id><link href="{SITE}"/>'
                 f'<link rel="self" href="{SITE}feed.xml"/><updated>{updated}</updated><author><name>Since the Update</name></author>\n{rows}</feed>\n')


def build(out):
    from . import pages
    if os.path.isdir(out):
        shutil.rmtree(out)
    shutil.copytree(os.path.join(HERE, "web"), out)
    for part in ("facts", "history", "test"):
        src = os.path.join(DATA, part)
        if os.path.isdir(src):
            shutil.copytree(src, os.path.join(out, "data", part))
    status = load(os.path.join(DATA, "status.json"), {})
    histories = {f"{a['id']}-{p}": load(history_path(f"{a['id']}-{p}"), {"releases": []}) for a in APPS for p in a["platforms"]}
    home(out, histories, status)
    for app in APPS:
        app_page(out, app, histories)
        for platform in app["platforms"]:
            key = f"{app['id']}-{platform}"
            for r in histories[key]["releases"]:
                update_page(out, app, platform, key, r)
    pages.build(out, page, findings_html, label)
    feed(out, histories)
    open(os.path.join(out, ".nojekyll"), "w").close()


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "_site")
