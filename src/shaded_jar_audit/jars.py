"""Reading JARs (and WARs, EARs, Spring Boot jars) without unpacking them: the class files and Maven metadata of a jar
and of the jars nested in it (BOOT-INF/lib/, WEB-INF/lib/, lib/), with limits for untrusted archives."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field

#: Nested jars are read into memory up to this size each, this deep, and this much in all (per top-level jar).
MAX_NESTED = 256 * 1024 * 1024
MAX_DEPTH = 4
MAX_TOTAL_NESTED = 1024 * 1024 * 1024
#: Class files larger than this are not read (real ones are far smaller).
MAX_CLASS = 4 * 1024 * 1024


def safe_read(z: zipfile.ZipFile, info: zipfile.ZipInfo, limit: int, warnings: list[str], where: str) -> bytes | None:
    """An entry's bytes, or None with a warning: too large (by its stated size, or once read), encrypted, an
    unsupported compression, corrupt data."""
    if info.file_size > limit:
        warnings.append(f"{where}: larger than {limit} bytes, not read")
        return None
    try:
        with z.open(info) as f:
            data = f.read(limit + 1)
    except Exception as e:  # zlib.error, EOFError, RuntimeError (encrypted), NotImplementedError, BadZipFile, OSError
        warnings.append(f"{where}: not readable ({type(e).__name__}: {e})")
        return None
    if len(data) > limit:
        warnings.append(f"{where}: larger than {limit} bytes, not read")
        return None
    return data


@dataclass
class Jar:
    """One archive: its path (nested ones as outer!/inner), class file names, and its Maven coordinates
    (META-INF/maven/<group>/<artifact>/pom.properties)."""

    path: str
    classes: list[str] = field(default_factory=list)
    maven: list[tuple[str, str, str]] = field(default_factory=list)
    #: The archive's bytes when it was read into memory (nested jars), else None (read from `path`).
    data: bytes | None = None


def _properties(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def read_jars(path: str, data: bytes | None = None, depth: int = 0, warnings: list[str] | None = None, budget: list[int] | None = None) -> Iterator[Jar]:
    """The jar at `path` (or `data`) and every jar nested in it."""
    warnings = warnings if warnings is not None else []
    budget = budget if budget is not None else [MAX_TOTAL_NESTED]
    try:
        z = zipfile.ZipFile(io.BytesIO(data) if data is not None else path)
    except Exception as e:  # BadZipFile, OSError, ValueError on odd archives
        warnings.append(f"{path}: not a readable archive ({e})")
        return
    with z:
        jar = Jar(path, data=data)
        nested: list[zipfile.ZipInfo] = []
        for info in z.infolist():
            name = info.filename
            if name.endswith(".class") and not name.startswith("META-INF/versions/"):
                jar.classes.append(name)
            elif name.startswith("META-INF/maven/") and name.endswith("/pom.properties") and name.count("/") == 4:
                raw = safe_read(z, info, 64 * 1024, warnings, f"{path}!/{name}")
                if raw is not None:
                    p = _properties(raw.decode("utf-8", "replace"))
                    if p.get("groupId") and p.get("artifactId") and p.get("version"):
                        jar.maven.append((p["groupId"], p["artifactId"], p["version"]))
            elif name.lower().endswith((".jar", ".war", ".ear")) and not info.is_dir():
                nested.append(info)
        yield jar
        if depth >= MAX_DEPTH:
            if nested:
                warnings.append(f"{path}: {len(nested)} jars nested deeper than {MAX_DEPTH} levels, not read")
            return
        for info in nested:
            if info.file_size > budget[0]:
                warnings.append(f"{path}!/{info.filename}: nested jars over {MAX_TOTAL_NESTED} bytes in all, not read")
                continue
            inner = safe_read(z, info, MAX_NESTED, warnings, f"{path}!/{info.filename}")
            if inner is None:
                continue
            budget[0] -= len(inner)
            yield from read_jars(f"{path}!/{info.filename}", inner, depth + 1, warnings, budget)
