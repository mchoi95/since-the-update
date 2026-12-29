"""Open the installer the way an unzip tool would. If something is locked, we note it and stop there."""
import os
import subprocess

ZIP, CAB, SEVEN, OLE, XAR, GZ, XZ, BZ = (b"PK\x03\x04", b"MSCF", b"7z\xbc\xaf\x27\x1c",
    b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", b"xar!", b"\x1f\x8b", b"\xfd7zXZ\0", b"BZh")
CPIO = (b"070707", b"070701", b"\xc7\x71")
ZIP_BUT_LEAVE = (".xpi", ".crx", ".jar", ".docx", ".xlsx", ".pptx", ".whl", ".ott", ".odt", ".potx", ".dotx")
MAX_TOTAL = 6 * 1024 ** 3
MAX_DEPTH = 6


UNBROTLI = ("const fs=require('fs'),z=require('zlib');require('stream').pipeline(fs.createReadStream(process.argv[1]),"
            "z.createBrotliDecompress(),fs.createWriteStream(process.argv[2]),e=>{if(e){console.error(e.message);process.exit(1)}})")


def head(path, n=64):
    with open(path, "rb") as f:
        return f.read(n)


def is_dmg(path):
    size = os.path.getsize(path)
    if size < 512:
        return False
    with open(path, "rb") as f:
        f.seek(size - 512)
        return f.read(4) == b"koly"


def is_container(path, root=False):
    try:
        h = head(path)
    except OSError:
        return False
    low = path.lower()
    if h.startswith((CAB, SEVEN, OLE, XAR)) or is_dmg(path):
        return True
    if h.startswith(ZIP):
        return not low.endswith(ZIP_BUT_LEAVE)
    if h.startswith(CPIO):
        return True
    if h.startswith((GZ, XZ, BZ)):
        # Only installer payloads. Ordinary compressed data files stay as they are.
        return root or low.endswith((".tgz", ".tar.gz", ".txz", ".tar.xz", ".cpio.gz")) or os.path.basename(low).startswith("payload")
    return root and h[:2] == b"MZ"


def walk(root):
    """Real files only. Links inside a package are never followed."""
    for folder, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not os.path.islink(os.path.join(folder, d)))
        for name in sorted(files):
            path = os.path.join(folder, name)
            if not os.path.islink(path) and os.path.isfile(path):
                yield path


def is_locked(path):
    p = subprocess.run(["7z", "l", "-slt", "-p", path], capture_output=True, text=True, errors="replace", timeout=600)
    return "Encrypted = +" in p.stdout or "Wrong password" in p.stdout + p.stderr


def unpack(installer, dest):
    """Unpack recursively. Returns {'locked': [paths], 'failed': [paths]} relative to dest."""
    notes = {"locked": [], "failed": []}
    total = 0
    queue = [(installer, dest, 0, True)]
    while queue:
        path, out, depth, root = queue.pop(0)
        os.makedirs(out, exist_ok=True)
        shown = "installer" if root else os.path.relpath(path, dest)
        if path.lower().endswith(".distro"):  # a tar file squeezed with Brotli, an open format 7-Zip can't read
            tar = path + ".tar"
            subprocess.run(["node", "-e", UNBROTLI, path, tar], check=True, capture_output=True, timeout=900)
            path = tar
        # A Windows .msi holds many files. Without this hint 7-Zip may open only its icon.
        kind = ["-tcompound"] if head(path, 8) == OLE else []
        run = subprocess.run(["7z", "x", "-y", "-p", "-bd", "-bb0", *kind, f"-o{out}", path],
                             capture_output=True, text=True, errors="replace", timeout=1800)
        got = list(walk(out))
        if run.returncode > 1 and is_locked(path):
            notes["locked"].append(shown)
        elif run.returncode > 1 and not got:
            notes["failed"].append(shown)
            if root:
                raise RuntimeError(f"could not open the installer: {run.stderr[-300:]}")
        total += sum(os.path.getsize(p) for p in got)
        if total > MAX_TOTAL:
            raise RuntimeError("installer unpacks to more than 6 GB, stopping")
        if depth >= MAX_DEPTH:
            continue
        for p in got:
            if is_container(p):
                inner = p + ".unpacked"
                if not os.path.exists(inner):
                    queue.append((p, inner, depth + 1, False))
    return notes
