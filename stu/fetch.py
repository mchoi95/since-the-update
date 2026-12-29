"""Find and download the current official release. Every hop must be on the maker's own list of hosts."""
import hashlib
import html
import json
import re
import urllib.parse
import urllib.request

AGENT = "release-checker/1.0"
MAX_BYTES = 2 * 1024 ** 3


class NotOfficial(Exception):
    pass


class _Guard(urllib.request.HTTPRedirectHandler):
    def __init__(self, hosts):
        self.hosts = hosts

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        guard(newurl, self.hosts)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def guard(url, hosts):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in hosts:
        raise NotOfficial(f"{parts.scheme}://{parts.hostname} is not on the official list")


def open_url(url, hosts, method="GET"):
    guard(url, hosts)
    opener = urllib.request.build_opener(_Guard(hosts))
    return opener.open(urllib.request.Request(url, method=method, headers={"User-Agent": AGENT}), timeout=90)


def version_key(v):
    return [int(n) for n in re.findall(r"\d+", v)]


def discover(source, hosts):
    """Return {'url', 'version' or None, 'marker'} without downloading the installer."""
    version = None
    if source["type"] == "parts":  # the app arrives as one main package plus pieces it always installs
        with open_url(source["url"], hosts) as r:
            plan = json.load(r)
        urls = [plan["full"]["url"]] + [plan["modules"][m]["full"]["url"] for m in sorted(plan["required_modules"])]
        with open_url(urls[0], hosts, "HEAD") as r:
            modified = r.headers.get("Last-Modified")
        marker = "|".join([plan["full"]["package_sha256"]] + [plan["modules"][m]["full"]["package_sha256"] for m in sorted(plan["required_modules"])])
        return {"url": urls[0], "fetch": urls, "version": ".".join(map(str, plan["full"]["host_version"])), "marker": marker, "modified": modified}
    if source["type"] == "feed":
        with open_url(source["url"], hosts) as r:
            text = html.unescape(r.read(8 * 1024 ** 2).decode("utf-8", "replace"))
        found = re.findall(source["pattern"], text)
        if not found:
            raise RuntimeError("the official page no longer looks the way I expect")
        found = [f if isinstance(f, tuple) else (f,) for f in found]
        pick = max(found, key=lambda f: version_key(f[0]))
        version, url = pick[0], source["template"].format(*pick)
    else:
        url = source["url"]
    with open_url(url, hosts, source.get("method", "HEAD")) as r:
        final = r.geturl()
        marker = "|".join([final.split("?")[0], r.headers.get("ETag", ""), r.headers.get("Content-Length", ""), r.headers.get("Last-Modified", "")])
        modified = r.headers.get("Last-Modified")
    if not version and source.get("version_from"):
        m = re.search(source["version_from"], final)
        version = m.group(1) if m else None
    return {"url": final.split("?")[0], "fetch": [final], "version": version, "marker": marker, "modified": modified}


def download(url, hosts, dest):
    digest, size = hashlib.sha256(), 0
    with open_url(url, hosts) as r, open(dest, "wb") as f:
        expected = r.headers.get("Content-Length")
        while chunk := r.read(1 << 20):
            size += len(chunk)
            if size > MAX_BYTES:
                raise RuntimeError("download is larger than 2 GB, stopping")
            digest.update(chunk)
            f.write(chunk)
    if expected and int(expected) != size:
        raise RuntimeError("download was cut short")
    return digest.hexdigest(), size
