# Why: shaded dependencies in fat JARs

Status: started 2026-12-31 (not released).

## Who needs it, how I know

Teams that build, ship or deploy fat jars (Hadoop/HBase/Hive/Spark/Flink stacks, JDBC drivers, Spring Boot apps), and
security teams scanning container images that contain them.
- Log4Shell (2021): shaded and repackaged log4j copies were missed by scanners; MergeBase's log4j-detector scanned class
  hashes for log4j only.
- arXiv 2601.23020 (2026): about half of 1,808 popular Java projects contain a modified, hidden dependency with a known
  vulnerability; metadata-based scanners miss them.
- Measured here (docs/measurements/relocated-37-jars-2026-12-31.jsonl): of 37 widely used fat/shaded jars, 22 contain
  relocated copies of well-known libraries without their Maven metadata (pulsar-client 12 libraries, wiremock-standalone
  9, snowflake-jdbc 5, grpc-netty-shaded Netty, ...); others keep pom.properties (hadoop-client-runtime 71). With versions
  by class fingerprints (docs/measurements/versions-37-jars-2026-12-31.jsonl): 195 identified copies/modules have a
  version the jar's metadata does not name, 35 of them with OSV advisories (hive-exec 4.0.1: jackson-databind 2.9.5, 70 advisories,
  metadata says 2.13.4.2; hbase-shaded-client 2.6.1: Guava 11.0.2, metadata says 33.3.0-jre; hadoop-client-runtime:
  Guava 27.0-jre, metadata says 32.0.1-jre).

## What exists today

- Trivy: pom.properties, MANIFEST.MF, then jar hashes in its Java DB - relocated copies are not identified.
- Syft/Grype: pom.xml/pom.properties in jars and nested jars. Checked (Syft 1.58.0, 2026-12-31): on hive-exec 4.0.1 it
  lists jackson-databind 2.13.4.2 only (the jar also carries 2.9.5 and 2.16.1) and no Thrift; on hbase-shaded-client
  2.6.1 Guava 33.3.0-jre only (also 11.0.2 and 27.0-jre inside).
- OWASP Dependency-Check: jar metadata and hashes.
- Unshade (research prototype, 2026): bytecode fingerprints, but needs Docker, PostgreSQL and Java 17 and an import of
  fingerprints before scanning; xshady (2024): fingerprints to find clones on Maven Central; JarHC: hidden dependencies.
- Commercial SCA (Sonatype, Black Duck, JFrog) fingerprint classes.

## Advantage to build

`pip install shaded-jar-audit`; a precomputed, daily-built index of relocation-aware class fingerprints for the Maven
artifact versions that OSV's advisories name; scanning jars/wars/ears/nested jars and folders without a database server;
exact versions and OSV advisories; JSON and CycloneDX output.
