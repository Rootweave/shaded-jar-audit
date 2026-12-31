"""OSV advisories for Maven artifact versions (querybatch, ecosystem "Maven", names "group:artifact")."""

from __future__ import annotations

import json
import urllib.request
from collections.abc import Callable


def advisories(pairs: list[tuple[str, str]], errors: list[str], post: Callable[[bytes], str] | None = None) -> dict[tuple[str, str], list[str] | None]:
    """{(group:artifact, version): advisory ids, or None if the answer could not be read}."""
    out: dict[tuple[str, str], list[str] | None] = {}
    unique = sorted(set(pairs))
    for k in range(0, len(unique), 500):
        chunk = unique[k:k + 500]
        body = json.dumps({"queries": [{"package": {"name": n, "ecosystem": "Maven"}, "version": v} for n, v in chunk]}).encode()
        try:
            if post is not None:
                text = post(body)
            else:
                req = urllib.request.Request("https://api.osv.dev/v1/querybatch", data=body, headers={"content-type": "application/json", "User-Agent": "shaded-jar-audit"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    text = r.read(64 * 1024 * 1024).decode()
            answer = json.loads(text)
            results = answer.get("results") if isinstance(answer, dict) else None
            if not isinstance(results, list) or len(results) != len(chunk):
                raise ValueError("short answer")
        except (OSError, ValueError) as e:
            errors.append(f"OSV: {e}")
            for p in chunk:
                out[p] = None
            continue
        for p, res in zip(chunk, results):
            vulns = res.get("vulns") if isinstance(res, dict) else None
            if res is not None and not isinstance(res, dict) or (vulns is not None and not isinstance(vulns, list)):
                errors.append(f"OSV: unexpected answer for {p[0]}@{p[1]}")
                out[p] = None
                continue
            out[p] = sorted({v["id"] for v in (vulns or []) if isinstance(v, dict) and isinstance(v.get("id"), str)})
    return out
