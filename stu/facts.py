"""Turn one release into a small list of facts. The facts are what we publish, never the files."""
import codecs
import collections
import json
import math
import os
import plistlib
import re
import zlib

from . import binaries as B
from .unpack import unpack, walk, is_container

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAPS = json.load(open(os.path.join(HERE, "rules", "capabilities.json"), encoding="utf-8"))
HOSTS = json.load(open(os.path.join(HERE, "rules", "hosts.json"), encoding="utf-8"))
RULES_VERSION = 1



MAC_ONLY = re.compile(r"IOPlatform|ioreg|system_profiler|scutil|hw\\\.|Library/Application|ps\\s|LOGNAME")
WIN_ONLY = re.compile(r"MachineGuid|wmic|Win32_|tasklist|Get-Process|COMPUTERNAME|User Data|CurrentVersion")


def works_on(pattern):
    """Apps often ship the same script everywhere. A Mac-only command inside the Windows app can't do anything."""
    return "mac" if MAC_ONLY.search(pattern) else "win" if WIN_ONLY.search(pattern) else None


def _hint(pattern):
    """The longest plain word a rule must contain. Looking for it first skips most files quickly."""
    best = run = ""
    for op, arg in re._parser.parse(pattern):
        if str(op) == "LITERAL":
            run += chr(arg)
            best = max(best, run, key=len)
        else:
            run = ""
    return best


for _c in CAPS:
    _c["_code"] = [(re.compile(p), False, _hint(p), works_on(p)) for p in _c["match"].get("code", [])]
    _c["_code"] += [(re.compile(p), True, _hint(p), works_on(p)) for p in _c["match"].get("code_with_os", [])]
    _c["_binary"] = [(re.compile(p.encode()), works_on(p)) for p in _c["match"].get("binary", [])]
LOADS_OS = re.compile(r"(?:require\w*\(|from|import)\s*\(?\s*[\"'`](?:node:)?os[\"'`]")
SYMBOLS = {s: c["id"] for c in CAPS for s in c["match"].get("symbols", [])}
PLIST = {s: c["id"] for c in CAPS for s in c["match"].get("plist", [])}
ENTS = {s: c["id"] for c in CAPS for s in c["match"].get("entitlements", [])}
APPX = {s: c["id"] for c in CAPS for s in c["match"].get("appx", [])}

# ---------------------------------------------------------------- names and paths

ENGINE_NAMES = re.compile(
    r"(Electron Framework|Chromium Framework|Chromium Embedded Framework|Squirrel\.framework|ReactiveObjC|Mantle\.framework"
    r"|lib(EGL|GLESv2|vk_swiftshader|ffmpeg|cef)\b|(^|/)(ffmpeg|libcef|d3dcompiler_\d+|dxcompiler|dxil|vk_swiftshader|vulkan-1|chrome_elf)\.dll"
    r"|(^|/)(icudtl\.dat|v8_context_snapshot[^/]*|snapshot_blob\.bin|resources\.pak|chrome_\d+_percent\.pak)$"
    r"|(^|/)locales/[^/]+\.pak$|LICENSES?\.chromium\.html|(^|/)(msvcp|vcruntime|ucrtbase|concrt|vcomp|mfc|api-ms-win-)[^/]*\.dll"
    r"|Microsoft\.Web\.WebView2|WebView2Loader\.dll|(^|/)Squirrel\.exe$|(^|/)Update\.exe$|_ExecutionStub\.exe$|chrome_crashpad_handler|crashpad_handler"
    r"|(^|/)(OpenConsole\.exe|conpty\.dll|winpty[^/]*|node(\.exe)?|msalruntime\.dll|_?Foundation\w*\.dll|swift\w*\.dll)$"
    r"|Sparkle\.framework|(^|/)(Microsoft\.(WindowsAppRuntime|UI|InputStateManager|Graphics|Windows|WindowsAppSDK)[^/]*|CoreMessagingXP|dcompi|dwmcorei|wuceffectsi|DwmSceneI|WinUI\w*)\.dll$)", re.I)
PAPERWORK = re.compile(r"(^|/|\.)(licen[cs]es?|copying|notices?|third[-_ ]?party[^/]*|changelog|readme|authors|contributors|history|security)([-_.][^/]*)?$"
                       r"|\.(md|markdown|map|d\.ts|flow|rst|po|pot)$|(^|/)package(-lock)?\.json$|(^|/)yarn\.lock$|\.css$|\.svg$", re.I)
CODE_EXT = (".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".html", ".htm", ".ps1", ".vbs", ".sh", ".bat", ".cmd", ".py", ".applescript", ".command")
TEXT_EXT = CODE_EXT + (".json", ".yml", ".yaml", ".xml", ".ini", ".cfg", ".conf", ".toml", ".plist", ".strings", ".txt", ".env", ".properties", ".config", ".manifest", ".xhtml")

VERSION_BIT = re.compile(r"\d+(?:\.\d+){1,3}")
# Build tools add a short random code to file names, such as chunk-BxTuI-fC.js.
BUILD_CODE = re.compile(r"(?<=[-._])(?=[A-Za-z0-9_-]*[a-z])(?=[A-Za-z0-9_-]*[A-Z])[A-Za-z0-9_-]{8}(?=\.(?:js|mjs|cjs|css|json|wasm|html)\b)")
HASH_BIT = re.compile(r"(?<=[-._/])(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{7,}(?=\.[A-Za-z0-9]{1,16}(?:$|\.))")


def steady_name(path):
    """A name that survives a version bump, so renamed files don't look new."""
    path = path.replace(".unpacked", "")
    return HASH_BIT.sub("*", BUILD_CODE.sub("*", VERSION_BIT.sub("*", path)))


# ---------------------------------------------------------------- web addresses

TLDS = set("""com net org io ai app dev co us uk eu de fr jp cn in au ca br ru nl se no es it ch at be dk fi pl cz ie nz sg hk tw kr
me tv cc gg ly sh so to xyz info biz cloud tech online site store shop chat email support services systems tools network team world live
media news video audio games game studio design digital agency company business solutions software space website page link click zone
run build codes engineering science health group global one pro plus life today works social community events academy
gov edu mil int name mobi goog google microsoft apple amazon aws ms fm im is la li lu my pe ph pt ro rs si sk sx tk ua vc ws za il tr mx ar cl id th vn
example invalid""".split())
_LABEL = rb"(?:\$\{[^{}\s]{1,80}\}|[A-Za-z0-9_-]{1,63})"
URL = re.compile(rb"(?::\\/\\/|:\\u002[fF]\\u002[fF]|://)(" + _LABEL + rb"(?:\." + _LABEL + rb"){1,8})")
IP = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}$")
SERVICE = [(m, s["name"], s["kind"]) for s in HOSTS["services"] for m in s["match"]]


CODE_OF = {s["code"].encode(): s["name"] for s in HOSTS["services"] if "code" in s}
TEST_SERVER = re.compile(r"(^|[.-])(dev|devel|develop|development|staging|stage|stg|qa|uat|local|sandbox|dogfood|canary|test|testing|preprod|internal)[a-z]?\d*(?=[.-])|(^|\.)[a-z-]*(dev|devs)\.[a-z]+$")


def _ends(host, tail):
    if tail.endswith("."):
        return host.startswith(tail)
    return host == tail or host.endswith("." + tail)


def host_kind(host, own=()):
    for tail, name, kind in SERVICE:
        if _ends(host, tail):
            return kind, name
    for tail in own:
        if _ends(host, tail):
            return ("ignored", "test servers") if TEST_SERVER.search(host) else ("own", None)
    for why, tails in HOSTS["ignore"].items():
        if any(_ends(host, t) for t in tails):
            return "ignored", why
    return "unknown", None


def clean_host(raw):
    host = re.sub(r"\$\{[^{}]*\}", "*", raw.decode("latin-1")).lower().strip(".-_")
    if IP.match(host):
        parts = [int(p) for p in host.split(".")]
        private = parts[0] in (0, 10, 127, 255) or parts[0] >= 224 or parts[:2] in ([192, 168], [169, 254]) or (parts[0] == 172 and 16 <= parts[1] < 32)
        return None if private or max(parts) > 255 else host
    labels = host.split(".")
    if len(labels) < 2 or labels[-1] not in TLDS or "*" in labels[-2] or len(labels[-2]) < 2 and labels[-1] not in ("com", "co"):
        return None
    return host


NAME_END = re.compile(rb"[A-Za-z0-9_.-]*$")
COMMENT = re.compile(rb"^\s*(?:\*|//|/\*|#|<!--)|(?<![:\"'`\w])//\s|/\*(?!.*\*/)")


def find_hosts(blob, skip_comments=False):
    """Addresses in readable text. A link in a programmer's comment is not somewhere the app can go."""
    found = set()
    for m in URL.finditer(blob):
        if not blob[max(0, m.start() - 5):m.start()].endswith((b"http", b"https", b"ws", b"wss")):
            continue
        if skip_comments:
            line = blob.rfind(b"\n", max(0, m.start() - 400), m.start()) + 1
            if COMMENT.search(blob[max(line, m.start() - 400):m.start()]):
                continue
        found.add(clean_host(m.group(1)))
    for tail, _, _ in SERVICE:  # a data-collection address may be written without https:// in front
        needle, at = tail.encode(), -1
        while (at := blob.find(needle, at + 1)) >= 0:
            end = at + len(needle)
            before = NAME_END.search(blob[max(0, at - 80):at]).group()
            if (not before or before.endswith(b".")) and not blob[end:end + 1].isalnum() and blob[end:end + 1] not in (b"-", b"_"):
                found.add(clean_host(before + needle))
                break
    found.discard(None)
    return found


# ---------------------------------------------------------------- readable or not

KNOWN_MAGIC = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF", b"wOFF", b"wOF2", b"OTTO", b"\0\1\0\0", b"true", b"ttcf", b"\0asm", b"%PDF",
               b"ID3", b"OggS", b"fLaC", b"\xff\xfb", b"\xff\xf3", b"\xff\xf1", b"\x1f\x8b", b"PK", b"BZh", b"\xfd7zXZ", b"\x28\xb5\x2f\xfd", b"7z\xbc\xaf",
               b"MSCF", b"icns", b"\0\0\1\0", b"\0\0\2\0", b"BM", b"BOMStore", b"NIBArchive", b"bplist", b"SQLite format 3", b"II*\0", b"MM\0*", b"\x1aE\xdf\xa3",
               b"FORM", b"caff", b"\xd0\xcf\x11\xe0", b"MZ", b"MTLB", b"TFL3", b"GGUF", b"\x7fELF", b"!<arch>", b"\xde\xad\xbe\xef", b"PMOC", b"Cr24", b"xar!", b"ITSF",
               b"\xfa\xde", b"\x04\x22\x4d\x18", b"\x89HDF", b"\xef\xbb\xbf", b"\x00\x00\x00\x0cJXL", b"\xff\x0a")
KNOWN_EXT = (".br", ".gz", ".zst", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".avif", ".heic", ".mp3", ".mp4", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".webm", ".mov",
             ".woff", ".woff2", ".ttf", ".otf", ".ico", ".icns", ".car", ".nib", ".pak", ".p7x", ".cat", ".cer", ".crt", ".pem", ".p7s", ".p7b", ".sig", ".asc", ".der", ".pri", ".pfx",
             ".metallib", ".onnx", ".tflite", ".mlmodelc", ".wasm", ".pdf", ".lottie", ".riv", ".mo", ".qm", ".tar", ".whl", ".bz2", ".xz", ".pma", ".sqlite", ".db", ".blockmap", ".pcm")
PACKER = re.compile(r"^(UPX\d|\.vmp\d?|\.themida|\.enigma\d?|\.aspack|\.petite|\.mpress\d?|\.winlice)", re.I)


def looks_text(blob):
    sample = blob[:65536]
    if not sample:
        return True
    if sample[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return True
    odd = sum(1 for b in sample if b < 9 or 13 < b < 32)
    if odd / len(sample) > 0.02:
        return False
    try:  # the sample may stop halfway through a letter, which is fine
        codecs.getincrementaldecoder("utf-8")().decode(bytes(sample), final=len(blob) <= 65536)
        return True
    except UnicodeDecodeError:
        return False


def looks_random(blob):
    """Data that cannot be squeezed at all is compressed, encrypted or scrambled."""
    if len(blob) < 256:
        return False
    mid = len(blob) // 2
    sample = blob[:262144] if len(blob) <= 524288 else blob[:131072] + blob[mid:mid + 131072]
    return len(zlib.compress(bytes(sample), 6)) / len(sample) > 0.97


def entropy(blob):
    n = min(len(blob), 1 << 20)
    return -sum(c / n * math.log2(c / n) for c in collections.Counter(blob[:n]).values()) if n else 0.0


CODED = [
    ("coded-address", "a web address written in code form", re.compile(rb"[\"'`](?:aHR0c[A-Za-z0-9+/=]{8,}|d3Nz?Oi8v[A-Za-z0-9+/=]{8,}|68747470[0-9a-fA-F]{12,})[\"'`]"), 1),
    ("escaped-text", "words spelled out as character codes", re.compile(rb"(?:\\x[2-7][0-9a-fA-F]){10,}"), 1),
    ("char-codes", "words spelled out as character codes", re.compile(rb"fromCharCode\((?:\s*(?:0x[0-9a-f]+|\d{2,3})\s*,){7,}"), 1),
    ("renamed-code", "code whose names were deliberately scrambled", re.compile(rb"\b_0x[0-9a-f]{4,6}\b"), 40),
]


def strongest(items):
    """At most 12 pieces of evidence, always the same 12. What the app openly lists comes first, so it's never crowded out."""
    first = sorted(items, key=lambda e: (e["how"] != "declared", e["how"], e["what"], e["where"]))
    return sorted(first[:12], key=lambda e: (e["how"], e["what"], e["where"]))


class Scan:
    def __init__(self, own, platform=None):
        self.own, self.platform = tuple(own), platform
        self.caps, self.hosts, self.hidden, self.engine = {}, {}, {}, {}
        self.teams, self.versions = set(), []
        self.scripts, self.caches, self.code_of = set(), [], {}
        self.cover = {"files": 0, "bytes": 0, "engine_bytes": 0, "code_files": 0, "programs": 0}

    def cap(self, cid, how, what, where, says=None):
        items = self.caps.setdefault(cid, [])
        entry = {"how": how, "what": what, "where": steady_name(where)}
        if says:
            entry["says"] = " ".join(str(says).split())[:240]
        if not any(e["how"] == how and e["what"] == what and e["where"] == entry["where"] for e in items):
            items.append(entry)

    def host(self, name, where, in_code):
        kind, detail = host_kind(name, self.own)
        if detail and kind != "ignored" and not in_code:
            # A settings file can list hundreds of sites the app merely allows. That isn't a sign it contacts them.
            kind, detail = "unknown", None
        rec = self.hosts.setdefault(name, {"kind": kind, "where": []})
        if detail and "name" not in rec:
            rec.update(kind=kind, where=[])
        if detail:
            rec["name"] = detail
        where = steady_name(where)
        if where not in rec["where"] and len(rec["where"]) < 4:
            rec["where"].append(where)

    def hide(self, kind, what, where, **extra):
        key = f"{kind}:{steady_name(where)}"
        self.hidden.setdefault(key, {"kind": kind, "what": what, "where": steady_name(where), **extra})

    # ------------------------------------------------------------ one file
    def file(self, path, blob):
        self.cover["files"] += 1
        self.cover["bytes"] += len(blob)
        low = path.lower()
        base = os.path.basename(path)
        if self._is_engine(path, blob):
            self.cover["engine_bytes"] += len(blob)
            return
        if base == "Info.plist":
            return self._plist(path, blob)
        if base == "AppxManifest.xml":
            return self._appx(path, blob)
        if B.is_macho(blob[:8]):
            return self._program(path, blob, B.read_macho(blob), "mac")
        if B.is_pe(blob):
            return self._program(path, blob, B.read_pe(blob), "win")
        if PAPERWORK.search(path):
            return
        if looks_text(blob):
            if low.endswith(TEXT_EXT) or "." not in base:
                self._text(path, blob, low.endswith(CODE_EXT))
            return
        if low.endswith((".jsc", ".cjsc", ".bytecode")) or blob[2:4] == b"\xde\xc0":
            self.caches.append((path, len(blob)))
            return
        if low.endswith(CODE_EXT):
            return self.hide("scrambled-script", "a script that isn't readable text", path, size=len(blob))
        if low.endswith(KNOWN_EXT) or blob.startswith(KNOWN_MAGIC) or blob[4:8] == b"ftyp" or "/_CodeSignature/" in path:
            return
        if looks_random(blob):
            self.hide("unreadable-file", "a file I can't read", path, size=len(blob))

    def _is_engine(self, path, blob):
        if ENGINE_NAMES.search(path):
            self._engine_version(blob)
            return True
        # Some makers rename the browser engine, so recognise it by what it is, not only by its name.
        if len(blob) > 40_000_000 and b"Chrome/" in blob and (b"Electron/" in blob or b"blink::" in blob and b"chrome://gpu" in blob):
            self._engine_version(blob)
            return True
        return False

    def _engine_version(self, blob):
        if len(blob) < 5_000_000:
            return
        for key, pat in (("Electron", rb"Electron/(\d+\.\d+\.\d+)"), ("Chromium", rb"Chrome/(\d+\.\d+\.\d+\.\d+)")):
            m = re.search(pat, blob)
            if m:
                self.engine.setdefault(key, m.group(1).decode())

    def _plist(self, path, blob):
        try:
            info = plistlib.loads(blob)
        except Exception:
            return
        if not isinstance(info, dict):
            return
        if re.search(r"\.app/Contents/Info\.plist$", path):
            self.versions.append((path.count("/"), str(info.get("CFBundleShortVersionString", ""))))
        if ".framework/" in path and not re.search(r"\.(app|appex|xpc)/Contents/Info\.plist$", path):
            return
        for key, value in info.items():
            if key in PLIST and value:
                self.cap(PLIST[key], "declared", key, path, value if isinstance(value, str) else None)

    def _appx(self, path, blob):
        text = blob.decode("utf-8", "replace")
        for name in re.findall(r"<(?:\w+:)?(?:Device)?Capability\b[^>]*\bName=\"([^\"]+)\"", text):
            if name in APPX:
                self.cap(APPX[name], "declared", name, path)
        for name in re.findall(r"\bCategory=\"([^\"]+)\"", text):
            if name in APPX:
                self.cap(APPX[name], "declared", name, path)
        m = re.search(r"<Identity\b[^>]*\bVersion=\"([\d.]+)\"", text)
        if m:
            self.versions.append((path.count("/"), m.group(1)))

    def _program(self, path, blob, info, family):
        self.cover["programs"] += 1
        for sym in info["symbols"]:
            if sym in SYMBOLS:
                self.cap(SYMBOLS[sym], "calls", sym.lstrip("_").replace("OBJC_CLASS_$_", ""), path)
        for key, value in info.get("entitlements", {}).items():
            if key in ENTS and value:
                self.cap(ENTS[key], "declared", key, path)
        if info.get("team"):
            self.teams.add(info["team"])
        if info.get("admin"):
            self.cap("deep-helper", "declared", "requireAdministrator", path)
        for name, start, size, is_code in info.get("sections", []):
            if PACKER.match(name) or (is_code and size > 8192 and entropy(blob[start:start + size]) > 7.5):
                self.hide("packed-program", "a program that was packed so its contents can't be read", path, size=len(blob))
        narrow = b"\n".join(m.replace(b"\0", b"") for m in re.findall(rb"(?:[\x20-\x7e]\0){5,}", blob)) if family == "win" else b""
        for c in CAPS:
            for pat, only in c["_binary"]:
                if only and only != family:
                    continue
                if pat.search(blob) or family == "win" and pat.search(narrow):
                    self.cap(c["id"], "calls", "CurrentVersion\\Run" if b"CurrentVersion" in pat.pattern else pat.pattern.decode(), path)
        for h in find_hosts(blob):
            self.host(h, path, True)
        if family == "win":
            for h in find_hosts(narrow):
                self.host(h, path, True)

    def _text(self, path, blob, is_code):
        if blob[:2] in (b"\xff\xfe", b"\xfe\xff"):
            blob = blob.decode("utf-16", "ignore").encode()
        for h in find_hosts(blob, skip_comments=is_code):
            self.host(h, path, is_code and not path.lower().endswith((".html", ".htm")))
        if not is_code:
            return
        self.cover["code_files"] += 1
        for sign, name in CODE_OF.items():
            if sign in blob:
                self.code_of.setdefault(name, {"sign": sign.decode(), "where": steady_name(path)})
        self.scripts.add(os.path.basename(path).lower())
        text = blob.decode("utf-8", "replace")
        loads_os = bool(LOADS_OS.search(text))
        for c in CAPS:
            for pat, needs_os, hint, only in c["_code"]:
                if only and self.platform and only != self.platform:
                    continue
                m = pat.search(text) if hint in text and (loads_os or not needs_os) else None
                if m:
                    self.cap(c["id"], "calls", " ".join(m.group(0).split())[:60], path)
        for kind, what, pat, least in CODED:
            n = 0
            for n, _ in enumerate(pat.finditer(blob), 1):
                if n >= least:
                    break
            if n >= least:
                self.hide(kind, what, path)


def scan_folder(root, own=(), notes=None, platform=None):
    s = Scan(own, platform)
    for path in walk(root):
        rel = os.path.relpath(path, root)
        if is_container(path) and os.path.isdir(path + ".unpacked"):
            continue
        with open(path, "rb") as f:
            blob = f.read()
        if path.lower().endswith(".asar"):
            inner = list(B.asar_files(blob))
            if inner:
                for name, data in inner:
                    s.file(f"{rel}/{name}", data)
            else:
                s.hide("unreadable-file", "an app bundle I can't open", rel, size=len(blob))
            continue
        s.file(rel, blob)
    for p in (notes or {}).get("locked", []):
        s.hide("locked", "a locked package that needs a password", p)
    for p in (notes or {}).get("failed", []):
        s.hide("unreadable-file", "a package I couldn't open", p)
    for path, size in s.caches:
        # A speed-up copy sits next to the readable script it was made from. Without one, it's hidden code.
        plain = re.sub(r"(\.(x64|arm64|ia32|x86_64|universal))?\.(jsc|cjsc|bytecode)$", "", os.path.basename(path).lower())
        if plain not in s.scripts and plain + ".js" not in s.scripts:
            s.hide("compiled-script", "a script turned into a form people can't read", path, size=size)
        else:
            s.cover["speed_copies"] = s.cover.get("speed_copies", 0) + 1
    s.versions.sort()
    return {
        "rules": RULES_VERSION,
        "capabilities": {k: strongest(v) for k, v in sorted(s.caps.items())},
        "hosts": {k: v for k, v in sorted(s.hosts.items()) if v["kind"] != "ignored"},
        "ignored_hosts": sum(1 for v in s.hosts.values() if v["kind"] == "ignored"),
        "service_code": dict(sorted(s.code_of.items())),
        "hidden": dict(sorted(s.hidden.items())),
        "engine": s.engine,
        "signed_by_team": sorted(s.teams),
        "inner_version": s.versions[0][1] if s.versions else None,
        "coverage": s.cover,
    }


def scan_installer(installer, workdir, own=(), platform=None):
    notes = unpack(installer, workdir)
    return scan_folder(workdir, own, notes, platform)
