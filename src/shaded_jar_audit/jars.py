"""Reading JARs (and WARs, EARs, Spring Boot jars) without unpacking them: the class files and Maven metadata of a jar
and of the jars nested in it (BOOT-INF/lib/, WEB-INF/lib/, lib/), with limits for untrusted archives."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass, field

#: Nested jars are read into memory up to this size each, and this deep.
MAX_NESTED = 256 * 1024 * 1024
MAX_DEPTH = 4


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


def read_jars(path: str, data: bytes | None = None, depth: int = 0, warnings: list[str] | None = None) -> Iterator[Jar]:
    """The jar at `path` (or `data`) and every jar nested in it."""
    warnings = warnings if warnings is not None else []
    try:
        z = zipfile.ZipFile(io.BytesIO(data) if data is not None else path)
    except (zipfile.BadZipFile, OSError) as e:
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
                if info.file_size <= 64 * 1024:
                    p = _properties(z.read(info).decode("utf-8", "replace"))
                    if p.get("groupId") and p.get("artifactId") and p.get("version"):
                        jar.maven.append((p["groupId"], p["artifactId"], p["version"]))
            elif name.lower().endswith((".jar", ".war", ".ear")) and not info.is_dir():
                nested.append(info)
        yield jar
        if depth >= MAX_DEPTH:
            return
        for info in nested:
            if info.file_size > MAX_NESTED:
                warnings.append(f"{path}!/{info.filename}: larger than {MAX_NESTED} bytes, not read")
                continue
            try:
                inner = z.read(info)
            except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as e:
                warnings.append(f"{path}!/{info.filename}: not readable ({e})")
                continue
            yield from read_jars(f"{path}!/{info.filename}", inner, depth + 1, warnings)
