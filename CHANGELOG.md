# Changelog

## Unreleased

- `--unrelocated`: also libraries embedded at their own package names (Gradle shadow's -all jars, assembly jars); a
  library's own jar then reports itself.

## 0.1.0 - 2027-01-01

First release.

- Finds relocated (shaded) copies of 24 widely shaded libraries (Guava, Jackson, Netty, protobuf, gRPC, Gson, Bouncy
  Castle, commons-*, httpclient, Thrift, OkHttp, Jetty, Avro, ...) in jars, wars, ears and jars nested in them (4 levels),
  and whether the jar's Maven metadata (`pom.properties`) still names them.
- Versions by relocation-aware class fingerprints compared with releases from Maven Central (downloaded on demand,
  cached); a version is claimed only with a clear match, ties list the equally matching releases.
- Multi-artifact libraries (Netty, Jetty, gRPC, Bouncy Castle, Log4j, httpcomponents) identified module by module;
  artifacts that moved (Netty 4.2's codec split, OkHttp 5's okhttp-jvm, Bouncy Castle jdk15on/jdk18on) compared under
  both names.
- OSV advisories for each identified version; text and JSON output; exit status 0 / 1 (findings) / 2 (errors).
- Hardened for untrusted jars: size, depth, nesting and compression-ratio limits; corrupt entries and failed lookups are
  warnings with exit status 2.
