"""shaded-jar-audit JAR... [--json] [--no-versions] [--unrelocated]: the relocated (shaded) copies of well-known
libraries in jars and the jars nested in them, whether their Maven metadata is still there, their versions by class
fingerprints (releases from Maven Central, cached) and their OSV advisories. --unrelocated also reports libraries
embedded at their own package names (Gradle shadow -all jars; a library's own jar then reports itself). Exit status:
0 nothing found, 1 copies without metadata or with advisories, 2 a file could not be read, a lookup failed, or wrong
usage."""

from __future__ import annotations

import json
import sys
from typing import Any
from dataclasses import asdict

from . import __version__
from .jars import MAX_CLASS, read_jars, safe_read
from .classfile import ClassFormatError, fingerprint
from .identify import Fetcher, default_fetcher, identify_any, release_prints
from .osv import advisories
from .relocated import ALTERNATIVES, SHARED_VERSION, modules, relocated
import zipfile

HELP = __doc__ or ""
#: Highest compression ratio of a class entry over 64 KB that is read.
MAX_RATIO = 50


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
    unknown = [a for a in args if a.startswith("-") and a not in ("--json", "--no-versions", "--unrelocated")]
    if unknown or not files:
        print(f"shaded-jar-audit: {'unknown option ' + unknown[0] if unknown else 'no jar given'} (see --help)", file=sys.stderr)
        return 2
    warnings: list[str] = []
    errors: list[str] = []
    results = []
    copies: list[dict[str, object]] = []
    fetch = default_fetcher(errors=errors)
    cache: dict[str, dict[str, str]] = {}
    for f in files:
        for jar in read_jars(f, warnings=warnings):
            found = relocated(jar, unrelocated="--unrelocated" in args)
            results.extend(found)
            # Every relocation prefix of the jar: copies refer to each other under their own prefixes. Other copies'
            # prefixes only with two or more segments (a one-segment prefix such as "com/" would mangle real names).
            prefixes = tuple(sorted({r.prefix for r in found if r.prefix.count("/") >= 2}, key=len, reverse=True))
            if "--no-versions" in args:
                continue
            for r in found:
                group, artifact = r.library.split(":")
                copy = _copy_prints(jar.data if jar.data is not None else jar.path, (r.prefix, *[p for p in prefixes if p != r.prefix]), set(r.names), warnings)
                if artifact != "*":
                    ga, ident = identify_any(copy, [r.library, *ALTERNATIVES.get(r.library, [])], fetch, cache)
                    entry: dict[str, object] = {"jar": r.jar, "library": r.library, "prefix": r.prefix, "version": ident.version, "scores": ident.scores[:3]}
                    if ident.candidates:
                        entry["candidates"] = ident.candidates
                    _prefer_metadata(entry, copy, ga, r.metadata_versions, fetch, cache)
                    if ga != r.library:
                        entry["artifact"] = ga
                    copies.append(entry)
                    continue
                # Several artifacts (Netty, Jetty, gRPC, ...): each module identified on its own.
                mods = []
                mod_prints: list[dict[str, str]] = []
                for module, names in sorted(modules(r.library, list(copy)).items()):
                    mod_prints.append({n: copy[n] for n in names})
                    ga, ident = identify_any(mod_prints[-1], [module, *ALTERNATIVES.get(module, [])], fetch, cache)
                    mods.append({"library": ga, "version": ident.version, "classes": len(names), "scores": ident.scores[:3]}
                                | ({"module": module} if ga != module else {}) | ({"candidates": ident.candidates} if ident.candidates else {}))
                    _prefer_metadata(mods[-1], mod_prints[-1], ga, r.metadata_versions, fetch, cache)
                # Modules released together: the version most modules were identified as, for the others too.
                if r.library in SHARED_VERSION:
                    # Each artifact once (Netty 4.1's compression and protobuf classes are both netty-codec's).
                    found_v = [v for _, v in dict.fromkeys((m["library"], m["version"]) for m in mods if m["version"] is not None)]
                    # Only a strict majority of the identified modules gives the others their version (ties: none).
                    counts = {v: found_v.count(v) for v in set(found_v)}
                    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
                    if ranked and ranked[0][1] * 2 > len(found_v) and (len(ranked) == 1 or ranked[0][1] > ranked[1][1]):
                        common = ranked[0][0]
                        for m, prints in zip(mods, mod_prints):
                            if m["version"] is not None or not m.get("candidates"):
                                continue
                            # Only modules whose own classes match it as well as any release compared (a tie that
                            # includes it; ties list only the releases compared, so the common version is scored too).
                            g, a = str(m["library"]).split(":")
                            rp = release_prints(g, a, str(common), fetch, cache)
                            scores: list[tuple[str, int]] = m["scores"]  # type: ignore[assignment]
                            best = scores[0][1] if scores else 0
                            if rp is not None and sum(1 for k, h in prints.items() if rp.get(k) == h) >= best:
                                m["version"] = common
                                m["from"] = "the library's other modules"
                copies.append({"jar": r.jar, "library": r.library, "prefix": r.prefix, "version": None, "modules": mods})
    # Advisories: for the artifact matched and the one it stands in for (OSV may list a fix under either, e.g. okhttp
    # and okhttp-jvm, netty-codec and netty-codec-compression); the union of both.
    def advisory_keys(entry: dict[str, object], own: str, other: str) -> list[tuple[str, str]]:
        return [(str(n), str(entry["version"])) for n in dict.fromkeys([entry[own], entry.get(other, entry[own])])]

    entries: list[tuple[dict[str, object], list[tuple[str, str]]]] = []
    for c in copies:
        entries.append((c, advisory_keys(c, "library", "artifact") if c["version"] is not None else []))
        for m in c.get("modules", []):  # type: ignore[attr-defined]
            entries.append((m, advisory_keys(m, "library", "module") if m["version"] is not None else []))
    found_versions = list(dict.fromkeys(k for _, keys in entries for k in keys))
    adv: dict[tuple[str, str], list[str] | None] = {}
    if found_versions:
        adv = advisories(found_versions, errors)
    for entry, keys in entries:
        lists = [adv.get(k) for k in keys]
        entry["advisories"] = None if not keys or any(x is None for x in lists) else sorted({i for x in lists for i in x or []})
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for e in errors:
        print(f"warning: {e}", file=sys.stderr)
    by_key = {(c["jar"], c["library"], c["prefix"]): c for c in copies}
    if as_json:
        print(json.dumps([{**{k: v for k, v in asdict(r).items() if k != "names"}, **{k: v for k, v in by_key.get((r.jar, r.library, r.prefix), {}).items() if k in ("version", "artifact", "candidates", "from", "advisories", "scores", "modules")}} for r in results], indent=1))
    else:
        for r in results:
            c = by_key.get((r.jar, r.library, r.prefix), {})
            version = f" {c['version']}" if c.get("version") else (" (modules below)" if c.get("modules") else _undecided(c) if c else "")
            if c.get("version") and c.get("from"):
                version += f" (from {c['from']})"
            ids = c.get("advisories")
            # Metadata: none, or naming other versions than the copy's (it then describes another copy).
            meta = ", no Maven metadata" if not r.metadata else (f", the jar's Maven metadata names {'/'.join(r.metadata_versions)} only" if c.get("version") and c["version"] not in r.metadata_versions else "")
            where = f"relocated under {r.prefix}" if r.prefix else "not relocated"
            print(f"{r.jar}: {r.library}{version} {where} ({r.classes} classes){meta}{': ' + ', '.join(ids) if isinstance(ids, list) and ids else ''}")
            for m in c.get("modules", []):  # type: ignore[attr-defined]
                mids = m.get("advisories")
                mmeta = f", the jar's Maven metadata names {'/'.join(r.metadata_versions)} only" if r.metadata and m["version"] and m["version"] not in r.metadata_versions else ""
                shown = f"{m['module'].split(':')[1]} (as {m['library']})" if m.get("module") else m["library"]
                print(f"  {shown} {m['version'] or _undecided(m).strip()}{' (from ' + m['from'] + ')' if m.get('from') else ''} ({m['classes']} classes){mmeta}{': ' + ', '.join(mids) if isinstance(mids, list) and mids else ''}")
        with_adv = len([c for c in copies if _has_advisories(c)])
        print(f"{len(results)} {'copies' if '--unrelocated' in args else 'relocated copies'}; {sum(1 for r in results if not r.metadata)} without Maven metadata; {with_adv} with advisories.")
    if warnings or errors:
        return 2
    return 1 if any(not r.metadata for r in results) or any(_has_advisories(c) for c in copies) else 0


#: A version the jar's Maven metadata names wins over the best-matching release when its classes match at least this
#: share as well (the classes then do not contradict the metadata; patch releases and backports differ in few classes).
METADATA_SHARE = 0.9


def _prefer_metadata(entry: dict[str, Any], prints: dict[str, str], ga: str, named: tuple[str, ...], fetch: Fetcher, cache: dict[str, dict[str, str]]) -> None:
    """Uses a version the jar's pom.properties name for this library when the copy's classes match it nearly as well as
    the best release (woodstox-core in hbase-shaded-client 3.0.1: metadata 5.4.0 with 177 of 205 classes identical,
    best 6.0.0 with 196 - reporting 6.0.0 would claim CVE-2022-40152, fixed in 5.4.0). Ties resolve the same way."""
    if not named or not prints or entry.get("version") in named:
        return
    scores: list[tuple[str, int]] = entry.get("scores") or []
    best = scores[0][1] if scores else 0
    g, a = ga.split(":")
    ranked = []
    for v in named:
        p = release_prints(g, a, v, fetch, cache)
        if p is not None:
            ranked.append((sum(1 for k, h in prints.items() if p.get(k) == h), v))
    if not ranked:
        return
    n, v = max(ranked)
    if n * 2 >= len(prints) and n >= METADATA_SHARE * best and n > 0:
        entry["version"] = v
        entry.pop("candidates", None)
        # The chosen version's own evidence first (it may not be among the best three releases).
        entry["scores"] = [(v, n)] + [x for x in scores if x[0] != v][:2]
        entry["from"] = "the jar's Maven metadata (its classes match it nearly as well as any release)"


def _undecided(c: dict[str, object]) -> str:
    """The text for a copy without a version: the releases it matches equally well, if any."""
    cands = c.get("candidates")
    if isinstance(cands, list) and cands:
        shown = " or ".join(cands[:4]) + (f" (or {len(cands) - 4} more)" if len(cands) > 4 else "")
        return f" (version not decided: of the releases compared, {shown} match equally)"
    return " (version not identified)"


def _has_advisories(c: dict[str, object]) -> bool:
    """A copy (or one of its modules) with OSV advisories."""
    own = c.get("advisories")
    mods = c.get("modules")
    return (isinstance(own, list) and len(own) > 0) or (isinstance(mods, list) and any(isinstance(m.get("advisories"), list) and len(m["advisories"]) > 0 for m in mods))


def _copy_prints(source: bytes | str, prefix: str | tuple[str, ...], classes: set[str], warnings: list[str]) -> dict[str, str]:
    """Normalized class name -> fingerprint for the classes under `prefix` in the jar (bytes or a path)."""
    out: dict[str, str] = {}
    import io
    with zipfile.ZipFile(io.BytesIO(source) if isinstance(source, bytes) else source) as z:
        for name in classes:
            if name.startswith(prefix):
                try:
                    info = z.getinfo(name)
                except KeyError:
                    continue
                # Class files compress about 2-3:1; far more is padding meant to cost time (a bomb), not a class.
                if info.file_size > 64 * 1024 and info.file_size > MAX_RATIO * max(info.compress_size, 1):
                    warnings.append(f"{name}: compressed {info.file_size // max(info.compress_size, 1)}:1, not read")
                    continue
                data = safe_read(z, info, MAX_CLASS, warnings, name)
                if data is None:
                    continue
                try:
                    n, h = fingerprint(data, prefix)
                except ClassFormatError:
                    continue
                if n:
                    out[n] = h
    return out


def run() -> int:
    """main(), with any unexpected error reported and exit status 2 (never 1, which means findings)."""
    try:
        return main()
    except Exception as e:  # noqa: BLE001 - the last line of defence for untrusted input
        print(f"shaded-jar-audit: {type(e).__name__}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(run())
