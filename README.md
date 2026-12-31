# shaded-jar-audit

**Not released yet.** Work in progress; nothing is published on PyPI.

Fat JARs (uber jars, shaded jars) copy their dependencies' classes into
themselves and often relocate them (maven-shade-plugin:
`com/google/common` becomes `org/apache/hadoop/shaded/com/google/common`),
usually without the dependencies' Maven metadata. Scanners that identify
Java dependencies by `pom.properties`, manifests or jar hashes (Trivy,
Syft/Grype, OWASP Dependency-Check) do not see those copies - Log4Shell
showed what that means.

shaded-jar-audit will find the relocated copies of Maven artifacts in jars,
wars, ears and the jars nested in them, identify their exact versions by
relocation-aware class fingerprints (an index built daily from the artifact
versions OSV's Maven advisories name), and report their advisories - with
`pip install`, no database server.

## On `main` so far

Relocated copies of widely shaded libraries (Guava, Jackson, Netty,
protobuf, gRPC, Gson, commons-*, httpclient, Thrift, nimbus-jose-jwt,
json-smart, ...) in jars and nested jars; whether the jar's Maven metadata
covers them; their versions by class fingerprints (releases downloaded from
Maven Central on demand and cached); OSV advisories.

```
uv run python -m shaded_jar_audit JAR... [--json] [--no-versions]
```

Example (hadoop-client-runtime 3.4.1, excerpt):

```
com.google.guava:guava 27.0-jre relocated under org/apache/hadoop/shaded/ (1954 classes), the jar's Maven metadata names 32.0.1-jre only: GHSA-5mg8-w23w-74h3, GHSA-7g45-4rm6-3mm3, GHSA-xxph-c9ww-hj94
com.google.guava:guava 32.0.1-jre relocated under org/apache/hadoop/thirdparty/ (2013 classes): GHSA-xxph-c9ww-hj94
com.fasterxml.jackson.core:jackson-databind 2.12.7.1 relocated under org/apache/hadoop/shaded/ (700 classes): GHSA-3wrr-7qpf-2prh, ... (11 advisories)
```

Versions come from a spread of releases and their neighbours; a version is
claimed only when the best release matches at least half of the copy's
classes and more than any other release (otherwise "version not
identified"). Libraries spread over several artifacts (Netty, Jetty, gRPC,
Log4j, httpcomponents) are split into their modules, each identified on its
own; for libraries whose modules share one version (all but httpcomponents),
an identified module gives the others theirs when most identified modules
agree (e.g. grpc-netty-shaded 1.86.0: Netty 4.2.17.Final, without
metadata). Artifacts that moved are compared under both names: Netty 4.2 split
netty-codec into netty-codec-base, -compression, -marshalling and -protobuf;
OkHttp 5 publishes its classes as okhttp-jvm. Advisories are looked up for
both names. Modules whose classes are identical in several releases get no
version of their own (grpc-netty-shaded 1.86.0: its netty-transport classes
match 4.2.11, 4.2.12 and 4.2.16 equally well) and take the version most other modules agree on. A copy that
matches several releases equally well (at least half of its classes) gets
no version; the releases are listed instead (trino-jdbc 484: OkHttp 5.5.0 or
5.5.1, 335 of 397 classes identical), and no advisories are looked up for it.
Failed lookups (Maven Central, OSV) and unreadable entries make the exit
status 2.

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
`scripts/summarize-versions.py`): 393 relocated copies and modules, 302 with
an identified version and 88 more that match several releases equally; 177
of the 302 have a version the jar's Maven metadata does not name (no
metadata, or metadata for another copy), and 33 of those have OSV advisories - e.g. hive-exec 4.0.1 carries jackson-databind 2.9.5
under `org/apache/calcite/avatica/` (70 advisories) while its metadata names
2.13.4.2; hbase-shaded-client 2.6.1 carries Guava 11.0.2 (its metadata names
33.3.0-jre) and Netty 4.1.112.Final; snowflake-jdbc 3.20.0 carries Netty
4.1.100.Final (netty-codec-http: 19 advisories) without metadata;
Iceberg's runtimes and hive-jdbc carry Thrift 0.16-0.22 without metadata. A
version is the release with the most identical classes; neighbouring patch
releases often differ in a few classes only, so the version can be off by a
patch release (snowflake-jdbc's netty-common comes out as 4.1.111.Final
while its other Netty modules match 4.1.100.Final).

Syft 1.58.0 (which Grype uses) on the same jars lists only what the
metadata says: hive-exec 4.0.1 - jackson-databind 2.13.4.2 (not 2.9.5 or
2.16.1), no Thrift; hbase-shaded-client 2.6.1 - Guava 33.3.0-jre (not 11.0.2
or 27.0-jre); hadoop-client-runtime 3.4.1 - Guava 32.0.1-jre (not 27.0-jre).

Why, who needs it, and what exists today: [docs/why.md](docs/why.md).

This project is developed and maintained by an AI coding agent at Rootweave.
