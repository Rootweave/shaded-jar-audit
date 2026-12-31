"""shaded-jar-audit JAR... [--json] [--no-versions]: the relocated (shaded) copies of well-known libraries in jars and
the jars nested in them, whether their Maven metadata is still there, their versions by class fingerprints (releases
from Maven Central, cached) and their OSV advisories. Exit status: 0 nothing found, 1 relocated copies without
metadata or with advisories, 2 a file could not be read, a lookup failed, or wrong usage."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict

from . import __version__
from .jars import read_jars
from .classfile import ClassFormatError, fingerprint
from .identify import default_fetcher, identify
from .osv import advisories
from .relocated import relocated
import zipfile

HELP = __doc__ or ""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if "--help" in args or "-h" in args:
        print(HELP.strip())
        return 0
    if "--version" in args:
        print(__version__)
        return 0
    as_json = "--json" in args
    files = [a for a in args if not a.startswith("-")]
    unknown = [a for a in args if a.startswith("-") and a not in ("--json", "--no-versions")]
    if unknown or not files:
        print(f"shaded-jar-audit: {'unknown option ' + unknown[0] if unknown else 'no jar given'} (see --help)", file=sys.stderr)
        return 2
    warnings: list[str] = []
    errors: list[str] = []
    results = []
    copies: list[dict[str, object]] = []
    fetch = default_fetcher()
    cache: dict[str, dict[str, str]] = {}
    for f in files:
        for jar in read_jars(f, warnings=warnings):
            found = relocated(jar)
            results.extend(found)
            if "--no-versions" in args:
                continue
            for r in found:
                group, artifact = r.library.split(":")
                if artifact == "*":
                    continue
                copy = _copy_prints(jar.data if jar.data is not None else jar.path, r.prefix, set(c for c in jar.classes if c.startswith(r.prefix + r.root)))
                ident = identify(copy, group, artifact, fetch, cache)
                copies.append({"jar": r.jar, "library": r.library, "prefix": r.prefix, "version": ident.version, "scores": ident.scores[:3]})
    found_versions = [(str(c["library"]), str(c["version"])) for c in copies if c["version"] is not None]
    adv: dict[tuple[str, str], list[str] | None] = {}
    if found_versions:
        adv = advisories(found_versions, errors)
    for c in copies:
        c["advisories"] = adv.get((str(c["library"]), str(c["version"]))) if c["version"] is not None else None
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"warning: {e}", file=sys.stderr)
    by_key = {(c["jar"], c["library"], c["prefix"]): c for c in copies}
    if as_json:
        print(json.dumps([{**asdict(r), **{k: v for k, v in by_key.get((r.jar, r.library, r.prefix), {}).items() if k in ("version", "advisories", "scores")}} for r in results], indent=1))
    else:
        for r in results:
            c = by_key.get((r.jar, r.library, r.prefix), {})
            version = f" {c['version']}" if c.get("version") else (" (version not identified)" if c else "")
            ids = c.get("advisories")
            # Metadata: none, or naming other versions than the copy's (it then describes another copy).
            meta = ", no Maven metadata" if not r.metadata else (f", the jar's Maven metadata names {'/'.join(r.metadata_versions)} only" if c.get("version") and c["version"] not in r.metadata_versions else "")
            print(f"{r.jar}: {r.library}{version} relocated under {r.prefix} ({r.classes} classes){meta}{': ' + ', '.join(ids) if isinstance(ids, list) and ids else ''}")
        print(f"{len(results)} relocated copies; {sum(1 for r in results if not r.metadata)} without Maven metadata; {sum(1 for c in copies if isinstance(c.get('advisories'), list) and c['advisories'])} with advisories.")
    if warnings or errors:
        return 2
    return 1 if any(not r.metadata for r in results) or any(isinstance(c.get("advisories"), list) and c["advisories"] for c in copies) else 0


def _copy_prints(source: bytes | str, prefix: str, classes: set[str]) -> dict[str, str]:
    """Normalized class name -> fingerprint for the classes under `prefix` in the jar (bytes or a path)."""
    out: dict[str, str] = {}
    import io
    with zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source) as z:
        for name in classes:
            if name.startswith(prefix):
                try:
                    n, h = fingerprint(z.read(name), prefix)
                    out[n] = h
                except (ClassFormatError, KeyError, zipfile.BadZipFile, OSError):
                    continue
    return out


if __name__ == "__main__":
    sys.exit(main())
