# Changelog

## Unreleased

- Relocated copies of widely shaded libraries in jars, wars, ears and nested jars, and whether their Maven metadata is
  still there (first slice; versions by class fingerprints next).
- Relocation-aware class fingerprints (classfile.py).
- Versions of relocated copies by class fingerprints against Maven Central releases (on demand, cached), OSV advisories;
  copies whose version the jar's Maven metadata does not name are reported as such.
- Multi-artifact libraries (Netty, Jetty, gRPC, Log4j, httpcomponents) split into modules; shared versions.
