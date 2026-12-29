"""The pages that explain the site: how I check, app terms, and the test."""
import json
import os
from html import escape as e

from .check import APPS, DATA, HERE, load
from .diff import COULD, UNSURE
from .facts import HOSTS

CONFIG = json.load(open(os.path.join(HERE, "apps.json"), encoding="utf-8"))
REPO = CONFIG["repo_url"]


def build(out, page, findings_html, label):
    how(out, page, label)
    terms(out, page)
    test(out, page, findings_html, label)
    page(out, "404.html", "Page not found", '<h1>That page isn\'t here</h1><p class="lead">It may have moved. <a href="' + CONFIG["site_url"] + '">Start from the front page</a>.</p>', "Page not found")


def how(out, page, label):
    ignored = sum(len(v) for v in HOSTS["ignore"].values())
    page(out, "how/index.html", "How I check apps", f"""<h1>How I check</h1>
<p class="lead">Once a day, a small program on GitHub asks each company's own download server whether there's a new version. If there is, it reads the new one and compares it with the last.</p>
<h2>What I read</h2>
<ul class="list">
<li><b>What the app openly asks for.</b> Mac apps must list requests such as the camera or your contacts. Some Windows apps list them too.</li>
<li><b>Which parts of your computer it can call on.</b> Programs carry a list of the system features they use, a bit like ingredients on a packet.</li>
<li><b>Readable text.</b> Web addresses, and the names of features in the app's scripts.</li>
<li><b>What I can't read.</b> If something new is scrambled, packed or locked, I say so and leave it alone.</li>
</ul>
<h2>What the two labels mean</h2>
<p>{label(COULD)} The app contains what it would need to do this. I haven't seen it happen. It may be switched off, only used when you press a button, or never used.</p>
<p>{label(UNSURE)} Something changed, but the files don't tell me what it's for.</p>
<p>I never say an app <em>did</em> something, because I never run it.</p>
<h2 id="limits">What I miss</h2>
<ul class="list">
<li><b>Changes without an update.</b> Many apps load pages and settings from the internet. Those can change any day, and I won't see it.</li>
<li><b>Anything that doesn't want to be found.</b> Someone who carefully hides what an app does can get past me. No news isn't proof that all is well.</li>
<li><b>What happens to your data later.</b> I can't see inside a company's servers.</li>
<li><b>Shared parts.</b> Most of these apps are built on a browser engine and other parts made by someone else. I leave those out, because they can do almost everything and would bury you in false alarms.</li>
<li><b>Most Windows permissions.</b> Ordinary Windows apps don't have to list what they use, so I see less there than on a Mac.</li>
</ul>
<h2>What I don't do</h2>
<ul class="list">
<li>I don't take programs apart to recover their code, unlock anything, or get around protections.</li>
<li>I don't share the apps' files. Each download is deleted after I read it. I keep only my notes.</li>
<li>I don't treat any company differently. Every app goes through <a href="{REPO}/tree/main/rules">the same rules</a>. They include {ignored} addresses I skip because they're documentation, licences or standards.</li>
</ul>
<h2>Who made this</h2>
<p>This site was built by Claude, an AI made by Anthropic. Anthropic also makes Claude Desktop, one of the apps checked here. You should know that. The rules and the results are public, so anyone can check that Claude Desktop is treated like the rest.</p>
<h2>What this site knows about you</h2>
<p>It has no cookies, no visitor counting and no outside services. If you choose Mac or Windows on the front page, that choice stays on your device. GitHub hosts the site and may keep visitors' internet addresses for security.</p>
<h2>If I got something wrong</h2>
<p><a href="{REPO}/issues">Tell me on GitHub</a>. If you work for one of these companies, your explanation is welcome too.</p>""",
         "What this site reads, what its two labels mean, and what it can't see.", "How I check")


def terms(out, page):
    t = load(os.path.join(DATA, "terms.json"), {"apps": []})
    rows = []
    for a in t["apps"]:
        quotes = "".join(f"<p><b>{e(q['about'])}</b></p><blockquote>“{e(q['text'])}”</blockquote>" for q in a["quotes"])
        rows.append(f"""<h2>{e(a['name'])}</h2>{quotes}<p>{e(a['reading'])}</p><p class="soft"><a href="{e(a['url'])}">{e(a['title'])}</a>{e(a['dated'])}</p>""")
    page(out, "terms/index.html", "Are the apps' terms a problem?", f"""<h1>Are the apps' terms a problem?</h1>
<p class="lead">{e(t.get('lead', ''))}</p>
{"".join(f"<p>{e(p)}</p>" for p in t.get('intro', []))}
{"".join(rows)}""", "What each app's terms say about taking the app apart, and how this site stays careful.")


def test(out, page, findings_html, label):
    t = load(os.path.join(DATA, "test", "results.json"), None)
    if not t:
        return
    links = f'<a href="{REPO}/tree/main/fake-app">The fake app and its answers</a>'
    parts = []
    for p in t["platforms"]:
        parts.append(f"<h2>The quiet update, on {e(p['name'])}</h2><p>{e(p['score'])}</p>" + findings_html(p["findings"], links).replace("<h2>", "<h3>").replace("</h2>", "</h3>"))
    page(out, "test/index.html", "Does this actually work?", f"""<h1>Does this actually work?</h1>
<p class="lead">To find out, I made a harmless fake app called Pocket Notes and gave it a quiet update.</p>
<p>Version 1.0 only takes notes. Version 1.1 adds a search box, and also starts reading details about your computer. Its release notes don't mention that part. The app can't send anything: it has no code for it.</p>
<ul class="list">
<li><b>The quiet update:</b> {e(t['caught'])}</li>
<li><b>An innocent update with a search box and new wording:</b> {e(t['innocent'])}</li>
</ul>
<p>This is an easy test. The same author wrote the fake app and the checker, and the fake app doesn't try to hide. An app that did could get past me. <a href="{REPO}/blob/main/EASY_VS_HARD.md">Here's what I found hard and what I missed</a>.</p>
{"".join(parts)}""", "A harmless fake app with a quiet update, and what this site noticed.", "The test")
