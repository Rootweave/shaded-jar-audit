"""The version of a relocated copy: its classes' fingerprints compared with the releases of the Maven artifact (from
Maven Central, cached): first a spread of releases, then the neighbours of the best one. The best release must match
clearly (most identical classes, and at least half of the copy's classes) or no version is claimed."""

from __future__ import annotations

import io
import os
import re
import time
import urllib.error
import urllib.request
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from .classfile import ClassFormatError, fingerprint

#: A fetcher returns the bytes at a URL, or None (not found / not readable).
Fetcher = Callable[[str], bytes | None]

CENTRAL = "https://repo1.maven.org/maven2"
MAX_JAR = 64 * 1024 * 1024


def _retry_after(value: str | None, attempt: int) -> float:
    """Seconds to wait before retrying: the server's Retry-After (seconds), else 10 s, 30 s; at most 120 s."""
    try:
        wait = float(value) if value is not None else (10.0, 30.0)[min(attempt, 1)]
    except ValueError:
        wait = 30.0
    return max(1.0, min(wait, 120.0))


def default_fetcher(cache: Path | None = None, errors: list[str] | None = None) -> Fetcher:
    """Maven Central over HTTPS, with jars cached in `cache` (default ~/.cache/shaded-jar-audit). "Not found" is None;
    other failures (network, HTTP errors) are None too and recorded in `errors` (the result is then incomplete)."""
    base = cache if cache is not None else Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "shaded-jar-audit"

    memo: dict[str, bytes | None] = {}  # maven-metadata.xml once per run

    def fetch(url: str) -> bytes | None:
        if url in memo:
            return memo[url]
        cached = base / re.sub(r"[^\w.-]", "_", url.removeprefix("https://"))[-200:]
        try:
            if url.endswith(".jar") and cached.is_file():
                kept = cached.read_bytes()
                if zipfile.is_zipfile(io.BytesIO(kept)):
                    return kept
                cached.unlink()  # broken (an interrupted download of an older version): fetched again
        except OSError:
            pass
        for attempt in range(3):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "shaded-jar-audit"}), timeout=60) as r:
                    data = r.read(MAX_JAR + 1)
                    expected = r.headers.get("Content-Length")
                break
            except urllib.error.HTTPError as e:
                # Too many requests / unavailable: wait as asked (at most 2 minutes), then try again (twice).
                if e.code in (429, 503) and attempt < 2:
                    time.sleep(_retry_after(e.headers.get("Retry-After"), attempt))
                    continue
                if e.code != 404 and errors is not None:
                    errors.append(f"{url}: HTTP {e.code}")
                return None
            except (OSError, ValueError) as e:
                if errors is not None:
                    errors.append(f"{url}: {e}")
                return None
        else:
            return None
        if len(data) > MAX_JAR:
            return None
        # A dropped connection can return fewer bytes without an error: such a jar is neither used nor cached.
        if (expected is not None and expected.isdigit() and int(expected) != len(data)) or (
                url.endswith(".jar") and not zipfile.is_zipfile(io.BytesIO(data))):
            if errors is not None:
                errors.append(f"{url}: incomplete or not a zip ({len(data)} bytes)")
            return None
        if url.endswith(".jar"):
            # The cache is optional: not writable (read-only home, a file in the way) means uncached.
            try:
                base.mkdir(parents=True, exist_ok=True)
                tmp = cached.with_name(cached.name + f".{os.getpid()}.tmp")
                tmp.write_bytes(data)
                os.replace(tmp, cached)
            except OSError:
                pass
        else:
            memo[url] = data
        return data

    return fetch


def versions(group: str, artifact: str, fetch: Fetcher) -> list[str]:
    """The artifact's releases (maven-metadata.xml), oldest first as listed; pre-releases left out."""
    if not re.fullmatch(r"[\w.-]+", group) or not re.fullmatch(r"[\w.-]+", artifact):
        return []
    data = fetch(f"{CENTRAL}/{group.replace('.', '/')}/{artifact}/maven-metadata.xml")
    if data is None:
        return []
    found = re.findall(r"<version>([^<]{1,80})</version>", data.decode("utf-8", "replace"))
    # Pre-releases by version token (1.0-beta2, 2.9.0.pr1, 1.0.0-pre1, 8.0.0.M2, 21-ea; not "RELEASE").
    pre = re.compile(r"(?i)[.-](?:alpha|beta|rc|cr|m|pr|pre|preview|ea|snapshot|b)\d*(?:[.-]|$)")
    return [v for v in found if not pre.search(v)]


def release_prints(group: str, artifact: str, version: str, fetch: Fetcher, cache: dict[str, dict[str, str]]) -> dict[str, str] | None:
    """Class name -> fingerprint for a release's jar (None if not readable)."""
    key = f"{group}:{artifact}:{version}"
    if key in cache:
        return cache[key]
    if not re.fullmatch(r"[\w.+-]+", version):
        return None
    data = fetch(f"{CENTRAL}/{group.replace('.', '/')}/{artifact}/{version}/{artifact}-{version}.jar")
    if data is None:
        return None
    out: dict[str, str] = {}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for info in z.infolist():
                if info.filename.endswith(".class") and not info.filename.startswith("META-INF/") and info.file_size <= 4 * 1024 * 1024:
                    try:
                        name, h = fingerprint(z.read(info))
                        out[name] = h
                    except ClassFormatError:
                        continue
    except zipfile.BadZipFile:
        return None
    cache[key] = out
    return out


@dataclass
class Identified:
    version: str | None
    #: (version, identical classes) for the releases compared, best first.
    scores: list[tuple[str, int]] = field(default_factory=list)
    classes: int = 0
    #: No version but a tie: the releases compared that match equally well (at least half of the copy's classes).
    candidates: list[str] = field(default_factory=list)


def identify(copy: dict[str, str], group: str, artifact: str, fetch: Fetcher, cache: dict[str, dict[str, str]] | None = None, spread: int = 12) -> Identified:
    """The release of group:artifact whose classes match `copy` (normalized class name -> fingerprint) best."""
    cache = cache if cache is not None else {}
    all_versions = versions(group, artifact, fetch)
    if not all_versions or not copy:
        return Identified(None, [], len(copy))
    scored: dict[str, int] = {}

    def score(v: str) -> None:
        if v in scored:
            return
        p = release_prints(group, artifact, v, fetch, cache)
        if p is not None:
            scored[v] = sum(1 for k, h in copy.items() if p.get(k) == h)

    step = max(1, len(all_versions) // spread)
    for v in all_versions[::step] + all_versions[-1:]:
        score(v)
    # Refine: the neighbours of the best release so far (twice: the best can move).
    for _ in range(2):
        if not scored:
            break
        best = max(scored, key=lambda v: scored[v])
        i = all_versions.index(best)
        for v in all_versions[max(0, i - step):i + step + 1]:
            score(v)
    ranking = sorted(scored.items(), key=lambda kv: -kv[1])
    if not ranking:
        return Identified(None, [], len(copy))
    best_v, best_n = ranking[0]
    second = ranking[1][1] if len(ranking) > 1 else 0
    # Clearly: at least half of the copy's classes identical, and more than the runner-up.
    clear = best_n * 2 >= len(copy) and best_n > second
    tied = [v for v, n in ranking if n == best_n] if best_n * 2 >= len(copy) and not clear else []
    return Identified(best_v if clear else None, ranking[:5], len(copy), [v for v in all_versions if v in tied])


def identify_any(copy: dict[str, str], candidates: list[str], fetch: Fetcher, cache: dict[str, dict[str, str]] | None = None) -> tuple[str, Identified]:
    """The best of `identify` over several artifacts ("group:artifact"): the most identical classes, then an identified
    version. Returns the artifact and its result (the first artifact's when none matches)."""
    best: tuple[str, Identified] | None = None
    for ga in candidates:
        g, a = ga.split(":")
        ident = identify(copy, g, a, fetch, cache)
        # The most identical classes first (a clear claim with fewer matches must not beat a better-matching tie:
        # snowflake-jdbc 3.20.0's bcpkix matched jdk15on 1.70 with 543 of 903 classes, jdk18on 1.78/1.78.1 with more).
        rank = (ident.scores[0][1] if ident.scores else -1, ident.version is not None)
        if best is None or rank > (best[1].scores[0][1] if best[1].scores else -1, best[1].version is not None):
            best = (ga, ident)
    assert best is not None
    return best
