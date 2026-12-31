# Feasibility: in fat jars, well-known library packages that appear under another package prefix (relocated by
# maven-shade), and whether the jar still carries their Maven metadata (META-INF/maven/<g>/<a>/pom.properties) - the
# copies without it are invisible to metadata-based scanners. Usage: python3 relocated.py JAR...
import sys, zipfile, json
LIBS = {
  'com/google/common/': 'com.google.guava:guava', 'com/fasterxml/jackson/core/': 'com.fasterxml.jackson.core:jackson-core',
  'com/fasterxml/jackson/databind/': 'com.fasterxml.jackson.core:jackson-databind', 'io/netty/': 'io.netty:netty-*',
  'org/apache/commons/lang3/': 'org.apache.commons:commons-lang3', 'org/apache/commons/io/': 'commons-io:commons-io',
  'org/apache/commons/codec/': 'commons-codec:commons-codec', 'org/apache/commons/compress/': 'org.apache.commons:commons-compress',
  'org/yaml/snakeyaml/': 'org.yaml:snakeyaml', 'com/google/protobuf/': 'com.google.protobuf:protobuf-java',
  'org/apache/logging/log4j/': 'org.apache.logging.log4j:log4j-core', 'io/grpc/': 'io.grpc:grpc-*', 'okhttp3/': 'com.squareup.okhttp3:okhttp',
  'org/bouncycastle/': 'org.bouncycastle:*', 'org/apache/http/': 'org.apache.httpcomponents:httpclient', 'org/apache/avro/': 'org.apache.avro:avro',
  'com/google/gson/': 'com.google.code.gson:gson', 'org/eclipse/jetty/': 'org.eclipse.jetty:*', 'org/apache/zookeeper/': 'org.apache.zookeeper:zookeeper',
  'org/xerial/snappy/': 'org.xerial.snappy:snappy-java', 'net/minidev/json/': 'net.minidev:json-smart', 'com/nimbusds/jose/': 'com.nimbusds:nimbus-jose-jwt',
  'org/apache/thrift/': 'org.apache.thrift:libthrift', 'org/apache/kafka/': 'org.apache.kafka:kafka-clients', 'com/jcraft/jsch/': 'com.jcraft:jsch',
  'org/json/': 'org.json:json', 'io/airlift/': 'io.airlift:*', 'org/apache/parquet/': 'org.apache.parquet:*', 'org/apache/arrow/': 'org.apache.arrow:*',
}
for path in sys.argv[1:]:
  z = zipfile.ZipFile(path)
  names = z.namelist()
  poms = sorted({n.split('/')[2] + ':' + n.split('/')[3] for n in names if n.startswith('META-INF/maven/') and n.endswith('/pom.properties') and n.count('/') == 4})
  relocated = {}
  for n in names:
    if not n.endswith('.class'): continue
    for root, lib in LIBS.items():
      i = n.find(root)
      if i > 0 and n[i-1] == '/':
        relocated.setdefault(lib, set()).add(n[:i])
        break
  out = {}
  for lib, prefixes in relocated.items():
    ga = lib.split(':')
    has_meta = any(p.split(':')[0] == ga[0] and (ga[1] == '*' or ga[1].replace('*', '') in p.split(':')[1]) for p in poms)
    out[lib] = {'prefix': sorted(prefixes)[0], 'metadata': has_meta}
  print(json.dumps({'jar': path.split('/')[-1], 'pom_properties': len(poms), 'relocated': len(out), 'without_metadata': sorted(k for k, v in out.items() if not v['metadata']), 'with_metadata': sorted(k for k, v in out.items() if v['metadata'])}))
