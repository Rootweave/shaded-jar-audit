# Changelog

## 0.2.2 - 2027-01-01

- HTTP 429/503 from Maven Central: waits as Retry-After asks (at most 2 minutes) and tries again twice before the
  lookup counts as failed.
- Tests no longer reach Maven Central.

## 0.2.1 - 2027-01-01

- A version the jar's Maven metadata names wins when the copy's classes match it at least 90% as well as the best
  release (hbase-shaded-client 3.0.1's woodstox-core: metadata 5.4.0, 177 of 205 classes; best 6.0.0, 196 - 6.0.0 would
  have claimed CVE-2022-40152, fixed in 5.4.0); ties that include it resolve to it. Found by comparing
  shaded-dependency-index with the SBOMs projects publish on Maven Central.

## 0.2.0 - 2027-01-01

- 26 more libraries (50 in all): commons-collections 3/4, commons-text, commons-beanutils, commons-configuration 1/2,
  commons-httpclient 3, log4j 1 (with reload4j and log4j-1.2-api as alternatives), XStream, Woodstox, Okio (okio-jvm),
  snappy-java, lz4-java, dom4j, json-path, Kafka (clients/streams/connect), httpclient5, httpcore5 (+h2), Jackson 1.x
  (core/mapper/xc/jaxrs), Jackson YAML/CBOR/XML data formats, Rhino, jsoup, fastjson, fastjson2.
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
