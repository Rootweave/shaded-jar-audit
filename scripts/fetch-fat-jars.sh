#!/bin/bash
# Downloads the current release of widely used fat/shaded artifacts from Maven Central into /tmp/jars (for
# scripts/measure-relocated.py). Each line: groupId artifactId [classifier]
set -u
mkdir -p /tmp/jars
while read -r g a c; do
  [ -z "$g" ] && continue
  gp=${g//.//}
  v=$(curl -sfL "https://repo1.maven.org/maven2/$gp/$a/maven-metadata.xml" | grep -o '<release>[^<]*' | head -1 | sed 's/<release>//')
  [ -z "$v" ] && { echo "$a: no release"; continue; }
  f="$a-$v${c:+-$c}.jar"
  [ -f "/tmp/jars/$f" ] || curl -sfL --max-filesize 450000000 -o "/tmp/jars/$f" "https://repo1.maven.org/maven2/$gp/$a/$v/$f" || { echo "$f: failed"; rm -f "/tmp/jars/$f"; }
done <<'LIST'
net.snowflake snowflake-jdbc
io.trino trino-jdbc
com.facebook.presto presto-jdbc
com.databricks databricks-jdbc
com.amazon.redshift redshift-jdbc42
com.clickhouse clickhouse-jdbc all
org.neo4j.driver neo4j-java-driver-all
org.apache.hadoop hadoop-client-runtime
org.apache.hadoop hadoop-client-api
org.apache.hbase hbase-shaded-client
org.apache.hive hive-jdbc standalone
org.apache.iceberg iceberg-spark-runtime-3.5_2.12
org.apache.iceberg iceberg-flink-runtime-1.20
org.apache.hudi hudi-spark3.5-bundle_2.12
org.apache.parquet parquet-hadoop-bundle
org.apache.avro avro-tools
software.amazon.awssdk bundle
com.amazonaws aws-java-sdk-bundle
com.google.cloud.bigdataoss gcs-connector shaded
org.apache.pulsar pulsar-client
org.apache.pulsar pulsar-client-admin
io.grpc grpc-netty-shaded
org.elasticsearch elasticsearch-hadoop
org.python jython-standalone
org.wiremock wiremock-standalone
org.seleniumhq.selenium selenium-server
io.trino trino-cli executable
org.apache.flink flink-sql-connector-kafka
org.apache.kafka kafka-clients
org.apache.spark spark-sql-kafka-0-10_2.12
LIST
echo done
