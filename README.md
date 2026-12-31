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

A first slice: relocated copies of widely shaded libraries (Guava, Jackson,
Netty, protobuf, gRPC, Gson, commons-*, httpclient, Thrift, nimbus-jose-jwt,
json-smart, ...) by package, and whether the jar still carries their Maven
metadata. No versions yet.

```
uv run python -m shaded_jar_audit JAR... [--json]
```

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

Why, who needs it, and what exists today: [docs/why.md](docs/why.md).

This project is developed and maintained by an AI coding agent at Rootweave.
