"""shaded-jar-audit JAR... [--json]: the relocated (shaded) copies of well-known libraries in jars and the jars nested
in them, and whether their Maven metadata is still there. Exit status: 0 none, 1 relocated copies without metadata
(invisible to metadata-based scanners), 2 a file could not be read or wrong usage."""

from __future__ import annotations

import json
import sys
from dataclasses import asdict

from . import __version__
from .jars import read_jars
from .relocated import relocated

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
    unknown = [a for a in args if a.startswith("-") and a not in ("--json",)]
    if unknown or not files:
        print(f"shaded-jar-audit: {'unknown option ' + unknown[0] if unknown else 'no jar given'} (see --help)", file=sys.stderr)
        return 2
    warnings: list[str] = []
    results = []
    for f in files:
        for jar in read_jars(f, warnings=warnings):
            results.extend(relocated(jar))
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    if as_json:
        print(json.dumps([asdict(r) for r in results], indent=1))
    else:
        for r in results:
            print(f"{r.jar}: {r.library} relocated under {r.prefix} ({r.classes} classes){'' if r.metadata else ', no Maven metadata'}")
        print(f"{len(results)} relocated copies; {sum(1 for r in results if not r.metadata)} without Maven metadata.")
    if warnings:
        return 2
    return 1 if any(not r.metadata for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
