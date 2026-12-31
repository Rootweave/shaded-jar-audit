"""Counts for the README from `shaded-jar-audit --json` outputs: python3 scripts/summarize-versions.py OUT.json...

A unit is a relocated copy, or each module of a multi-artifact copy (Netty, Jetty, ...). Identified: a version (own
or from the library's other modules). Hidden: identified, and the version is not among the versions the jar's Maven
metadata names for that library. Tied: no version, but candidates (releases that match equally well). A
unit counts once per jar, prefix, artifact and version."""

import json
import sys

units = identified = hidden = hidden_adv = tied = 0
examples = []
seen = set()
for path in sys.argv[1:]:
    try:
        rows = json.load(open(path))
    except (OSError, ValueError):
        continue
    for r in rows:
        for u in r.get("modules") or [r]:
            # Modules that resolve to the same artifact (Netty 4.1's compression classes are netty-codec's) count once.
            key = (r["jar"], r["prefix"], u["library"], u.get("version"))
            if key in seen:
                continue
            seen.add(key)
            units += 1
            v = u.get("version")
            if v is None:
                tied += bool(u.get("candidates"))
                continue
            identified += 1
            if v not in (r.get("metadata_versions") or []):
                hidden += 1
                if u.get("advisories"):
                    hidden_adv += 1
                    examples.append(f"{r['jar'].split('/')[-1]}: {u['library']} {v} ({len(u['advisories'])} advisories)")
print(f"units {units} identified {identified} hidden {hidden} hidden-with-advisories {hidden_adv} tied {tied}")
print("\n".join(examples))
