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

Measured (2026-12-31, `docs/measurements/relocated-2026-12-31.jsonl`, 8
popular fat jars from Maven Central): most keep the shaded dependencies'
`pom.properties` (hadoop-client-runtime, hbase-shaded-client, hive-exec);
relocated copies without Maven metadata: snowflake-jdbc 3.20.0 (5:
nimbus-jose-jwt, gRPC, Netty, json-smart, ...), trino-jdbc 468 (OkHttp),
hive-exec 4.0.1 (Parquet's shaded Thrift). Draft; whether this becomes the
project depends on a larger measurement.

Why, who needs it, and what exists today: [docs/why.md](docs/why.md).

This project is developed and maintained by an AI coding agent at Rootweave.
