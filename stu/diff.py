"""Compare two lists of facts and write findings. Only two labels exist: COULD and UNSURE."""
from .facts import CAPS, HOSTS

COULD = "it could do this"
UNSURE = "I can't tell"
CAP = {c["id"]: c for c in CAPS}
# Declaring a wish to do something is a stronger sign than containing a piece that can do it.
RANK = {"declared": 2, "calls": 1}

HIDDEN_TEXT = {
    "unreadable-file": ("A new file I can't read", "Its contents look compressed or scrambled, so I can't say what it's for."),
    "locked": ("A new locked package", "It needs a password to open. I don't have one, and I don't try to get in."),
    "compiled-script": ("New code I can't read", "Part of the app's script has been turned into a form meant for computers only."),
    "scrambled-script": ("A script that isn't readable", "It has a script's name, but its contents aren't ordinary text."),
    "packed-program": ("A program I can't see into", "It has been packed, so its contents only appear when it runs."),
    "coded-address": ("A web address written in code form", "The address is there, but spelled in a way that hides it from a plain search. I don't decode it."),
    "escaped-text": ("Words spelled out as codes", "Some text has been written as character codes. Tools sometimes do this automatically."),
    "char-codes": ("Words spelled out as codes", "Some text has been written as character codes. Tools sometimes do this automatically."),
    "renamed-code": ("Code with scrambled names", "The names inside the code look deliberately scrambled, which makes it hard to follow."),
}
HIDDEN_NORMAL = "Often innocent. Companies scramble files to protect their work, to stop cheating, or just to save space."
HIDDEN_DO = "Nothing you need to do today. If it bothers you, ask the company what it's for. I'll keep watching this file."


def best(items):
    return max((RANK.get(i["how"], 0) for i in items), default=0)


def for_platform(text, platform):
    return text[platform] if isinstance(text, dict) else text


def is_expected(cap, kinds):
    return any(k in cap["expected_for"] for k in kinds)


def capability_finding(cid, now, before, platform, kinds):
    cap = CAP[cid]
    fresh = [e for e in now if (e["how"], e["what"]) not in {(b["how"], b["what"]) for b in before}] or now
    expected = is_expected(cap, kinds)
    strong = best(before) == 1 and best(now) == 2
    f = {
        "id": f"cap:{cid}", "group": "look", "label": COULD, "title": cap["title"], "text": cap["could"],
        "means": for_platform(cap["means"], platform), "normal": cap["normal_yes"] if expected else cap["normal_no"],
        "usual": expected or cap["attention"] <= 1, "do": cap["do"][platform],
        "attention": max(1, cap["attention"] - (1 if expected else 0)), "evidence": fresh[:6],
    }
    if strong:
        f["text"] = cap["could"] + " An earlier version had the parts for this. Now the app openly asks for it."
    return f


def service_finding(kind, name, hosts):
    k = HOSTS["kinds"][kind]
    return {
        "id": f"host:{kind}:{name}", "group": "talk", "label": COULD, "title": f"{name} ({k['title']})",
        "text": k["could"].format(name=name), "means": k["means"].format(name=name), "normal": k["normal"].format(name=name),
        "usual": k["attention"] <= 2, "attention": k["attention"],
        "do": "Look in the app's settings for a privacy or usage-data switch. A web browser with tracking protection also limits this if you use the website instead.",
        "evidence": [{"how": "address", "what": h, "where": (v["where"] or ["?"])[0]} for h, v in hosts][:6],
    }


def gone(title, text, evidence, gid, group):
    return {"id": gid, "group": group, "label": UNSURE, "title": title, "text": text, "evidence": evidence[:6], "attention": 0,
            "means": "I can't see this in the new version. It may have been removed, or moved somewhere I can't look.",
            "normal": "Normal. Apps lose parts as well as gain them.", "usual": True, "do": "Nothing to do."}


def compare(old, new, platform, kinds):
    """Findings for new against old, most worth knowing first."""
    out, less = [], []
    for cid, now in new["capabilities"].items():
        before = old["capabilities"].get(cid, [])
        if best(now) > best(before):
            out.append(capability_finding(cid, now, before, platform, kinds))
    for cid, before in old["capabilities"].items():
        if cid not in new["capabilities"]:
            less.append(gone(CAP[cid]["title"], f"I no longer see this: {CAP[cid]['title'].lower()}.", before, f"gone:cap:{cid}", "look"))

    def by_service(facts):
        d = {}
        for h, v in facts["hosts"].items():
            if v["kind"] in HOSTS["kinds"]:
                d.setdefault((v["kind"], v["name"]), []).append((h, v))
        return d
    was, now = by_service(old), by_service(new)
    # The code for a service is here, but no address to go with it. Say so, instead of "it's gone".
    names_was, names_now = {n for _, n in was}, {n for _, n in now}
    kind_of = {s["name"]: s["kind"] for s in HOSTS["services"]}
    for name, mark in new.get("service_code", {}).items():
        if name in names_now or (name in old.get("service_code", {}) and name not in names_was):
            continue
        before = "An earlier version spelled out the address. This one doesn't. " if name in names_was else ""
        out.append({
            "id": f"unlisted:{name}", "group": "hidden", "label": UNSURE, "title": f"Where {name} reports would go",
            "text": f"The code for sending {HOSTS['kinds'][kind_of[name]]['title']} to {name} is in the app, but I can't see an address for it. {before}".strip(),
            "means": "Reports may be switched off, sent through the company's own servers, or sent to an address set while the app is running. The files don't tell me which.",
            "normal": "Common. Companies move or switch off reporting all the time.", "usual": True, "attention": 2,
            "do": "Look in the app's settings for a privacy or usage-data switch. If you want a clear answer, ask the company.",
            "evidence": [{"how": "calls", "what": mark["sign"], "where": mark["where"]}]})
    out += [service_finding(k, n, hs) for (k, n), hs in now.items() if (k, n) not in was]
    less += [gone(f"{n} ({HOSTS['kinds'][k]['title']})", f"I no longer see {n}'s address in the app.",
                  [{"how": "address", "what": h, "where": (v["where"] or ["?"])[0]} for h, v in hs], f"gone:host:{k}:{n}", "talk")
             for (k, n), hs in was.items() if (k, n) not in now and n not in new.get("service_code", {})]

    for kind, title, text, means, attention in (
        ("own", "New addresses belonging to the company", "It could contact {n} the company runs itself.",
         "This is usually a new feature or a moved service. It doesn't bring in another company.", 1),
        ("unknown", "Addresses I don't recognise", "I found {n} I haven't seen in this app before. {It} could be a service the app contacts, or just a link you can click.",
         "I can see the address in the app's files. I can't see whether anything is ever sent there.", 2),
    ):
        fresh = [(h, v) for h, v in new["hosts"].items() if v["kind"] == kind and h not in old["hosts"]]
        if fresh:
            n = "one new address" if len(fresh) == 1 else f"{len(fresh)} new addresses"
            out.append({
                "id": f"host:{kind}", "group": "talk", "label": COULD if kind == "own" else UNSURE, "title": title,
                "text": text.format(n=n, It="It" if len(fresh) == 1 else "They"), "means": means,
                "normal": "Normal. Most updates add a few.", "usual": True, "attention": attention,
                "do": "Nothing to do." if kind == "own" else "Nothing you need to do. If you recognise a name you'd rather avoid, ask the company about it.",
                "evidence": [{"how": "address", "what": h, "where": (v["where"] or ["?"])[0]} for h, v in fresh][:40]})

    fresh = {}
    for key, v in new["hidden"].items():
        if key not in old["hidden"]:
            fresh.setdefault(v["kind"], []).append(v)
    for kind, items in fresh.items():
        title, text = HIDDEN_TEXT[kind]
        if len(items) > 1:
            text += f" There are {len(items)} of these."
        out.append({"id": f"hidden:{kind}", "group": "hidden", "label": UNSURE, "title": title, "text": text,
                    "means": "I can only tell you it's there. Hidden doesn't mean harmful.", "normal": HIDDEN_NORMAL, "usual": True,
                    "attention": 2, "do": HIDDEN_DO,
                    "evidence": [{"how": "hidden", "what": v["what"], "where": v["where"], **({"size": v["size"]} if "size" in v else {})} for v in items][:12]})
    out.sort(key=lambda f: (-f["attention"], f["group"], f["id"]))
    return out + sorted(less, key=lambda f: f["id"])


def level(findings):
    """How an update reads at a glance."""
    top = max((f["attention"] for f in findings), default=0)
    return "look" if top >= 3 else "small" if top >= 1 else "quiet"
