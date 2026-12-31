# Changelog

## Unreleased

- Relocated copies of widely shaded libraries in jars, wars, ears and nested jars, and whether their Maven metadata is
  still there (first slice; versions by class fingerprints next).
- Relocation-aware class fingerprints (classfile.py).
- Versions of relocated copies by class fingerprints against Maven Central releases (on demand, cached), OSV advisories;
  copies whose version the jar's Maven metadata does not name are reported as such.
- Multi-artifact libraries (Netty, Jetty, gRPC, Log4j, httpcomponents) split into modules; shared versions.
- Robustness: corrupt/encrypted/oversized entries are warnings (exit 2), class entries capped at 4 MB, nested jars 1 GB in
  all; failed lookups recorded; deepest relocation prefix; json-simple not org.json; shared versions only by majority;
  malformed OSV answers are errors; pre-releases by version token.
- Moved artifacts compared under both names (Netty 4.2's codec split, OkHttp 5's okhttp-jvm, grpc-util/-inprocess);
  more Netty and gRPC module roots; ties list the equally matching releases instead of a version.
- Review 2: a copy holds only its own classes (not a deeper relocated copy's); modules get a shared version only when
  their own classes tie on it; the relocation prefix is undone only where class names start; an unwritable cache is
  skipped (atomic writes); unreadable class entries and jars nested too deep are warnings (exit 2); maven-metadata.xml
  is fetched once per run.
- A copy needs one of its library's core classes (MARKERS): packages that merely end like a library root (micrometer's
  binder/okhttp3) are not copies; no copy of the 37 measured jars is lost.
- Class entries over 64 KB compressed more than 50:1 are warnings, not read (real classes in the 37 jars: at most 24:1).
- Bouncy Castle split into bcprov/bcpkix/bcutil/bcpg (jdk18on, jdk15on before 1.71); snowflake-jdbc 4.4.2: 1.87.
- Text output: modules whose version the jar's Maven metadata does not name say so.
- All of a jar's relocation prefixes are undone in references (copies refer to each other under their own prefixes):
  gcs-connector's doubly relocated grpc-netty matches 195 of 212 classes (was 111).
- Alternatives are ranked by identical classes first, then by a clear claim (snowflake-jdbc 3.20.0's bcpkix: 1.78.1 as
  its build declares, not jdk15on 1.70).
- Text: modules matched under another artifact are shown as "module (as artifact)"; each artifact counts once in the
  shared-version vote.
- A tied module takes the shared version when its own classes match that version as well as its best release (the
  version is compared directly; tie lists name only the releases compared).
- Review 3: incomplete downloads (fewer bytes than Content-Length, not a zip) are errors and not cached; a broken cached
  jar is fetched again; Bouncy Castle's bcutil ASN.1 packages, bctls and bcmail; more markers (commons-io streams,
  io.grpc.Context).
