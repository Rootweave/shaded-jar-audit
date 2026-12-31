"""Relocation-aware fingerprints of Java class files. maven-shade relocation rewrites class names in the constant pool
(org/apache/hadoop/shaded/com/google/common/... for com/google/common/...); undoing the prefix gives the original
names back. A class's fingerprint: its (normalized) name, the names and descriptors of its fields and methods, and the
length of each method's bytecode - stable across relocation, different across most releases that change the class."""

from __future__ import annotations

import hashlib
import re
import struct


class ClassFormatError(ValueError):
    pass


def _strip(text: str, prefix: str | tuple[str, ...]) -> str:
    """Undoes relocation prefixes in a constant pool string (names "a/b/C", descriptors "(La/b/C;)V"); several prefixes
    (a jar's copies relocated differently refer to each other) are tried longest first."""
    prefixes = sorted({p for p in ((prefix,) if isinstance(prefix, str) else prefix) if p}, key=len, reverse=True)
    if not prefixes:
        return text
    # Only where a class name starts: the whole string, or after "L" of a reference type in a descriptor/array name.
    return re.sub(r"(^|(?:^|[(;\[)BCDFIJSZ])L)(?:" + "|".join(map(re.escape, prefixes)) + ")", r"\1", text)


def fingerprint(data: bytes, prefix: str | tuple[str, ...] = "") -> tuple[str, str]:
    """(normalized class name, hex digest) of a class file; `prefix` is the relocation prefix to undo (e.g.
    "org/apache/hadoop/shaded/"). Raises ClassFormatError on malformed input."""
    try:
        return _fingerprint(data, prefix)
    except (struct.error, IndexError, UnicodeDecodeError) as e:
        raise ClassFormatError(str(e)) from e


def _fingerprint(data: bytes, prefix: str | tuple[str, ...]) -> tuple[str, str]:
    if len(data) < 10 or data[:4] != b"\xca\xfe\xba\xbe":
        raise ClassFormatError("not a class file")
    pos = 8
    (count,) = struct.unpack_from(">H", data, pos)
    pos += 2
    utf8: dict[int, str] = {}
    classes: dict[int, int] = {}
    i = 1
    while i < count:
        tag = data[pos]
        pos += 1
        if tag == 1:  # Utf8 (modified UTF-8; surrogates are rare in names)
            (n,) = struct.unpack_from(">H", data, pos)
            utf8[i] = data[pos + 2:pos + 2 + n].decode("utf-8", "replace")
            pos += 2 + n
        elif tag == 7:  # Class
            (classes[i],) = struct.unpack_from(">H", data, pos)
            pos += 2
        elif tag in (8, 16, 19, 20):  # String, MethodType, Module, Package
            pos += 2
        elif tag == 15:  # MethodHandle
            pos += 3
        elif tag in (3, 4, 9, 10, 11, 12, 17, 18):  # Integer, Float, refs, NameAndType, (Invoke)Dynamic
            pos += 4
        elif tag in (5, 6):  # Long, Double: two slots
            pos += 8
            i += 1
        else:
            raise ClassFormatError(f"constant pool tag {tag}")
        i += 1
    _access, this_class, _super = struct.unpack_from(">HHH", data, pos)
    pos += 6
    name = _strip(utf8.get(classes.get(this_class, 0), ""), prefix)
    (interfaces,) = struct.unpack_from(">H", data, pos)
    pos += 2 + 2 * interfaces
    members: list[str] = []
    for kind in ("F", "M"):
        (n,) = struct.unpack_from(">H", data, pos)
        pos += 2
        for _ in range(n):
            _acc, name_i, desc_i, attrs = struct.unpack_from(">HHHH", data, pos)
            pos += 8
            code_len = -1
            for _ in range(attrs):
                attr_name, length = struct.unpack_from(">HI", data, pos)
                if kind == "M" and utf8.get(attr_name) == "Code":
                    (code_len,) = struct.unpack_from(">I", data, pos + 6 + 4)
                pos += 6 + length
            members.append(f"{kind} {utf8.get(name_i, '')} {_strip(utf8.get(desc_i, ''), prefix)} {code_len}")
    if pos > len(data):
        raise ClassFormatError("truncated class file")
    h = hashlib.sha256((name + "\n" + "\n".join(sorted(members))).encode("utf-8")).hexdigest()[:24]
    return name, h
