"""Read the openly declared parts of program files. No disassembly, no decryption.

Mach-O: entitlements inside the code signature, names of system functions asked for, team id.
PE:     import table, section names, version text, requested privilege level.
asar:   Electron's plain (unencrypted) archive format.
Everything here treats the input as hostile: bad offsets give empty results, never a crash.
"""
import json
import plistlib
import re
import struct

FAT = {b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"}
THIN = {b"\xcf\xfa\xed\xfe", b"\xce\xfa\xed\xfe"}


def is_macho(head):
    if head[:4] in THIN:
        return True
    # Java class files share the FAT magic; a real fat header has a small arch count.
    return head[:4] in FAT and len(head) >= 8 and 0 < struct.unpack(">I", head[4:8])[0] < 20


def is_pe(data):
    if data[:2] != b"MZ" or len(data) < 0x40:
        return False
    off = struct.unpack_from("<I", data, 0x3C)[0]
    return data[off:off + 4] == b"PE\0\0"


def _slices(data):
    if data[:4] in THIN:
        return [(0, len(data))]
    wide = data[:4] == b"\xca\xfe\xba\xbf"
    count = struct.unpack_from(">I", data, 4)[0]
    out = []
    for i in range(min(count, 20)):
        if wide:
            _, _, off, size = struct.unpack_from(">IIQQ", data, 8 + i * 32)
        else:
            _, _, off, size = struct.unpack_from(">IIII", data, 8 + i * 20)
        out.append((off, size))
    return out


def _cstr(data, off, limit=2048):
    if off < 0 or off >= len(data):
        return ""
    end = data.find(b"\0", off, off + limit)
    return bytes(data[off:end if end >= 0 else off + limit]).decode("utf-8", "replace")


def read_macho(data):
    """Return {'symbols': set, 'entitlements': dict, 'team': str|None}."""
    result = {"symbols": set(), "entitlements": {}, "team": None}
    try:
        slices = _slices(data)
    except struct.error:
        return result
    for base, size in slices:
        try:
            _read_macho_slice(data, base, size, result)
        except (struct.error, IndexError, ValueError):
            continue
    return result


def _read_macho_slice(data, base, size, result):
    magic = bytes(data[base:base + 4])
    if magic not in THIN:
        return
    is64 = magic == b"\xcf\xfa\xed\xfe"
    ncmds = struct.unpack_from("<I", data, base + 16)[0]
    pos = base + (32 if is64 else 28)
    for _ in range(min(ncmds, 10000)):
        cmd, length = struct.unpack_from("<II", data, pos)
        if length < 8:
            break
        if cmd == 0x2:  # LC_SYMTAB
            symoff, nsyms, stroff, _ = struct.unpack_from("<IIII", data, pos + 8)
            step = 16 if is64 else 12
            for i in range(min(nsyms, 2_000_000)):
                strx, ntype, sect = struct.unpack_from("<IBB", data, base + symoff + i * step)
                if ntype & 0x0E == 0 and ntype & 0x01 and not ntype & 0xE0:  # undefined, external
                    name = _cstr(data, base + stroff + strx, 400)
                    if name:
                        result["symbols"].add(name)
        elif cmd == 0x1D:  # LC_CODE_SIGNATURE
            sigoff, sigsize = struct.unpack_from("<II", data, pos + 8)
            _read_signature(data, base + sigoff, sigsize, result)
        pos += length


def _read_signature(data, off, size, result):
    magic, _, count = struct.unpack_from(">III", data, off)
    if magic != 0xFADE0CC0:
        return
    for i in range(min(count, 64)):
        _, rel = struct.unpack_from(">II", data, off + 12 + i * 8)
        blob = off + rel
        bmagic, blen = struct.unpack_from(">II", data, blob)
        if bmagic == 0xFADE7171:
            try:
                ents = plistlib.loads(bytes(data[blob + 8:blob + blen]))
                if isinstance(ents, dict):
                    result["entitlements"].update(ents)
            except Exception:
                pass
        elif bmagic == 0xFADE0C02:
            version = struct.unpack_from(">I", data, blob + 8)[0]
            if version >= 0x20200:
                teamoff = struct.unpack_from(">I", data, blob + 48)[0]
                if teamoff:
                    result["team"] = _cstr(data, blob + teamoff, 40) or result["team"]


def read_pe(data):
    """Return {'symbols': set of function names, 'dlls': set, 'sections': [(name, start, size, exec)],
    'admin': bool, 'signed': bool}."""
    out = {"symbols": set(), "dlls": set(), "sections": [], "admin": False, "signed": False}
    try:
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        nsec, = struct.unpack_from("<H", data, pe + 6)
        optsize, = struct.unpack_from("<H", data, pe + 20)
        opt = pe + 24
        plus = struct.unpack_from("<H", data, opt)[0] == 0x20B
        dirs = opt + (112 if plus else 96)
        sections = []
        for i in range(min(nsec, 96)):
            s = opt + optsize + i * 40
            name = bytes(data[s:s + 8]).rstrip(b"\0").decode("latin-1")
            vsize, va, rsize, roff = struct.unpack_from("<IIII", data, s + 8)
            flags, = struct.unpack_from("<I", data, s + 36)
            sections.append((va, max(vsize, rsize), roff, rsize, name, bool(flags & 0x20000000)))
        out["sections"] = [(n, ro, rs, ex) for _, _, ro, rs, n, ex in sections]

        def at(rva):
            for va, vs, ro, rs, _, _ in sections:
                if va <= rva < va + vs:
                    return rva - va + ro
            return -1

        def thunks(rva):
            pos, size = at(rva), 8 if plus else 4
            top = 1 << (size * 8 - 1)
            for i in range(20000):
                if pos < 0 or pos + (i + 1) * size > len(data):
                    return
                val = struct.unpack_from("<Q" if plus else "<I", data, pos + i * size)[0]
                if not val:
                    return
                if not val & top:
                    name = _cstr(data, at(val & 0x7FFFFFFF) + 2, 300)
                    if name:
                        out["symbols"].add(name)

        imp, _ = struct.unpack_from("<II", data, dirs + 8)
        if imp:
            pos = at(imp)
            for i in range(2000):
                ilt, _, _, name, iat = struct.unpack_from("<IIIII", data, pos + i * 20)
                if not name:
                    break
                out["dlls"].add(_cstr(data, at(name), 200).lower())
                thunks(ilt or iat)
        out["signed"] = bool(struct.unpack_from("<I", data, dirs + 4 * 8)[0])
        delay, _ = struct.unpack_from("<II", data, dirs + 13 * 8)
        if delay:
            pos = at(delay)
            for i in range(2000):
                attrs, name, _, _, names = struct.unpack_from("<IIIII", data, pos + i * 32)
                if not name:
                    break
                out["dlls"].add(_cstr(data, at(name), 200).lower())
                thunks(names)
    except (struct.error, IndexError, ValueError):
        pass
    out["admin"] = b'level="requireAdministrator"' in data or b"level='requireAdministrator'" in data
    return out


def pe_version(data):
    """ProductVersion/FileVersion text from the version resource, if present."""
    for key in ("ProductVersion", "FileVersion"):
        i = data.rfind(key.encode("utf-16-le"))
        if i < 0:
            continue
        chunk = bytes(data[i + len(key) * 2:i + len(key) * 2 + 120]).decode("utf-16-le", "ignore").lstrip("\0")
        m = re.match(r"\s*(\d+(?:[.,]\s?\d+){1,3})", chunk)
        if m:
            return re.sub(r",\s?", ".", m.group(1))
    return None


def asar_files(data):
    """Yield (path, bytes, integrity_ok) from an Electron asar. Unpacked entries are skipped here
    because they also exist as ordinary files next to the archive."""
    try:
        _, _, _, length = struct.unpack_from("<IIII", data, 0)
        header_size, = struct.unpack_from("<I", data, 4)
        tree = json.loads(bytes(data[16:16 + length]))
    except (struct.error, ValueError):
        return
    base = 8 + header_size

    def walk(node, prefix, depth):
        if depth > 60 or not isinstance(node, dict):
            return
        for name, child in (node.get("files") or {}).items():
            path = f"{prefix}/{name}" if prefix else name
            if not isinstance(child, dict):
                continue
            if "files" in child:
                yield from walk(child, path, depth + 1)
            elif "link" in child or child.get("unpacked"):
                continue
            else:
                try:
                    start = base + int(child["offset"])
                    yield path, data[start:start + int(child["size"])]
                except (KeyError, ValueError, TypeError):
                    continue
    yield from walk(tree, "", 0)
