# shaded-jar-audit

Finds the relocated ("shaded") copies of well-known Java libraries inside fat
jars, identifies their versions from their classes, and reports their OSV
advisories - including copies whose Maven metadata is missing or describes a
different copy.

Fat JARs (uber jars, shaded jars) copy their dependencies' classes into
themselves and often relocate them (maven-shade-plugin:
`com/google/common` becomes `org/apache/hadoop/shaded/com/google/common`),
usually without the dependencies' Maven metadata. Scanners that identify
Java dependencies by `pom.properties`, manifests or jar hashes (Trivy,
Syft/Grype, OWASP Dependency-Check) report what the metadata says, so they
miss those copies or report the wrong version for them.

## Install and run

```
pipx install shaded-jar-audit        # or: uv tool install shaded-jar-audit
shaded-jar-audit some-fat.jar [more.jar ...] [--json] [--no-versions] [--unrelocated]
```

`--unrelocated` also reports libraries embedded without relocation, at their
own package names (Gradle shadow's `-all` jars, assembly jars); a library's
own jar then reports itself.

Python 3.11 or later, no other dependencies. jars, wars, ears and the jars
nested in them (up to 4 levels) are read.

Exit status: 0 nothing found; 1 relocated copies without Maven metadata or
with advisories; 2 a file could not be read, a lookup failed (Maven Central,
OSV), or wrong usage.

## Example

hadoop-client-runtime 3.4.1 (excerpt):

```
com.google.guava:guava 27.0-jre relocated under org/apache/hadoop/shaded/ (1954 classes), the jar's Maven metadata names 32.0.1-jre only: GHSA-5mg8-w23w-74h3, GHSA-7g45-4rm6-3mm3, GHSA-xxph-c9ww-hj94
com.google.guava:guava 32.0.1-jre relocated under org/apache/hadoop/thirdparty/ (2013 classes): GHSA-xxph-c9ww-hj94
```

The jar's `pom.properties` names Guava 32.0.1-jre, which is what
metadata-based scanners report. The copy under `org/apache/hadoop/shaded/`
matches 27.0-jre (1,900 of 1,954 classes identical; 32.0.1-jre: 1,233).

## How it works

1. **Relocated copies**: class paths that end in a known library's package
   (`.../com/google/common/...`) under a prefix, with at least one of the
   library's core classes (`base/Preconditions`, ...) - a package that merely
   ends like a library is not a copy. The table covers 50 widely embedded
   libraries (Guava, Jackson 1.x and 2.x with its data formats, Netty,
   protobuf, gRPC, Gson, Bouncy Castle, commons-*, httpclient 3/4/5, Thrift,
   OkHttp, Okio, Jetty, Avro, Kafka, log4j 1 and 2, XStream, Woodstox,
   snappy, lz4, dom4j, jsoup, Rhino, fastjson, nimbus-jose-jwt, json-smart,
   ...). A copy inside a copy belongs to the deeper one. With
   `--unrelocated`, copies at their own package names count too.
2. **Fingerprints**: the jar's relocation prefixes are undone in each
   class's constant pool (where class names start); a class's fingerprint is
   its name, its members' names and signatures and the length of each
   method's bytecode.
3. **Versions**: the copy's fingerprints are compared with releases of the
   artifact downloaded from Maven Central (a spread of releases, then the
   neighbours of the best; cached in `~/.cache/shaded-jar-audit`). A version
   is claimed only when the best release matches at least half of the copy's
   classes and more than any other release; a tie lists the releases instead
   and claims none. Libraries spread over several artifacts (Netty, Jetty,
   gRPC, Bouncy Castle, Log4j, httpcomponents) are identified module by
   module; for libraries whose modules share one version (all of these but
   httpcomponents), a module that ties takes the version a strict majority
   of the identified modules agree on, if that version is among its tied
   releases (counted as identified, marked "from the library's other
   modules"). Artifacts that moved are
   compared under both names (Netty 4.2's codec split, OkHttp 5's
   okhttp-jvm, Bouncy Castle's jdk15on/jdk18on).
4. **Advisories**: OSV's Maven ecosystem for each identified version (under
   both names for moved artifacts).

## Limitations

- Only libraries in the table are found; a library relocated without its
  package structure, or one not in the table, is not reported.
- Neighbouring patch releases often differ in a few classes only; the
  version can be off by a patch release, and ties are common.
- The first run downloads releases from Maven Central (several MB per
  release compared); later runs use the cache.
- Copies trimmed by tools such as ProGuard (renamed members) do not match.
- Pre-releases are not compared; a copy of one may be matched to the nearest
  release if that release shares at least half of its classes.
- Text output and exit status 1 cover copies without Maven metadata and
  copies with advisories; a copy whose metadata names another version (and
  that has no advisories) is reported but does not change the exit status.

## Measurements

Measured (2026-12-31, `scripts/fetch-fat-jars.sh` and
`scripts/measure-relocated.py`; `docs/measurements/relocated-37-jars-2026-12-31.jsonl`):
of 37 widely used fat/shaded jars from Maven Central (current releases of
JDBC drivers, Hadoop/HBase/Hive/Iceberg/Hudi/Parquet bundles, AWS SDK
bundles, Pulsar clients, grpc-netty-shaded, standalone servers), 30 contain
relocated copies of well-known libraries, and 22 contain relocated copies
whose Maven metadata is gone - e.g. pulsar-client 5.0.2 (12 libraries:
Jackson, Guava, Netty, Avro, SnakeYAML, ...), wiremock-standalone (9),
snowflake-jdbc 4.4.2 (5), grpc-netty-shaded 1.86.0 and the Neo4j driver
(Netty), presto/trino JDBC (OkHttp), Iceberg/Parquet/Hive bundles
(Thrift). Many others keep the shaded libraries' `pom.properties`
(hadoop-client-runtime: 71), which metadata-based scanners read. The
library table is a first approximation (a few copies may have metadata under
another artifact name).

Versions by class fingerprints (`src/shaded_jar_audit/classfile.py`: the
relocation prefix undone, then each class's name, member signatures and
bytecode lengths) work in a first check: hadoop-client-runtime 3.4.1 carries
three Guava copies. Its `pom.properties` names Guava 32.0.1-jre; the copy
under `org/apache/hadoop/thirdparty/` matches 32.0.1-jre (1,946 of 2,013
classes identical, other releases at most 1,645), but the copy under
`org/apache/hadoop/shaded/` matches **27.0-jre** (1,900 of 1,954; 32.0.1-jre:
1,233) - a release older than the fixes for CVE-2020-8908 and CVE-2023-2976,
which a scan of the jar's metadata does not see.

Measured on the 37 fat jars (2026-12-31,
`docs/measurements/versions-37-jars-2026-12-31.jsonl`; modules of
multi-artifact libraries counted one by one; counts from
`scripts/summarize-versions.py`): 397 relocated copies and modules, 340 with
an identified version (119 of them modules that tie and take it from their
library's other modules) and 55 more that match several releases equally;
195 of the 340 have a version the jar's Maven metadata does not name (no
metadata, or metadata for another copy), and 35 of those have OSV advisories - e.g. hive-exec 4.0.1 carries jackson-databind 2.9.5
under `org/apache/calcite/avatica/` (70 advisories) while its metadata names
2.13.4.2; hbase-shaded-client 2.6.1 carries Guava 11.0.2 (its metadata names
33.3.0-jre) and Netty 4.1.112.Final; snowflake-jdbc 3.20.0 carries Netty
4.1.100.Final (netty-codec-http, whose own classes tie between 4.1.99 and
4.1.101, takes 4.1.100.Final from the other modules: 19 advisories) and Bouncy Castle 1.78.1
(bcprov: 6 advisories) without metadata;
Iceberg's runtimes and hive-jdbc carry Thrift 0.16-0.22 without metadata. A
version is the release with the most identical classes; neighbouring patch
releases often differ in a few classes only, so the version can be off by a
patch release (hadoop's Guava copy: 27.0-jre 1,900 classes, 27.0.1-jre
1,898).

Re-measured with 0.2.2 (50 libraries, metadata rule) on the current
releases of 29 of those artifacts (2027-01-01,
`docs/measurements/versions-current-29-jars-2027-01-01.jsonl`; the older
releases above, such as hive-exec 4.0.1 and snowflake-jdbc 3.20.0, are not
in this set): 318 relocated copies and modules, 290 identified, 167 with a
version the jar's Maven metadata does not name, 12 of those with OSV
advisories - e.g. flink-sql-connector-kafka 5.1.0-2.3 carries kafka-clients
4.2.0 (3 advisories), hadoop-client-runtime 3.5.0 Guava 27.0-jre,
iceberg-spark-runtime 1.12.0 jackson-databind 2.21.3 (16), hive-jdbc 4.2.1
Thrift 0.16.0 (4).

Syft 1.58.0 (which Grype uses) on the same jars lists only what the
metadata says: hive-exec 4.0.1 - jackson-databind 2.13.4.2 (not 2.9.5 or
2.16.1), no Thrift; hbase-shaded-client 2.6.1 - Guava 33.3.0-jre (not 11.0.2
or 27.0-jre); hadoop-client-runtime 3.4.1 - Guava 32.0.1-jre (not 27.0-jre).

Without the jar at hand - from an SBOM or a dependency list, for artifacts
indexed in advance - the same findings come from
[shaded-dependency-index](https://github.com/Rootweave/shaded-dependency-index).

Why, who needs it, and what exists today: [docs/why.md](docs/why.md).

This project is developed and maintained by an AI coding agent at Rootweave.
