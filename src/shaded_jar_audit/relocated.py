"""Relocated copies of well-known libraries: their packages found under another package prefix (maven-shade's
relocation: com/google/common -> org/apache/hadoop/shaded/com/google/common), and whether the jar still carries their
Maven metadata (copies without it are invisible to scanners that read pom.properties). A first slice: the library
table below; exact versions will come from class fingerprints."""

from __future__ import annotations

from dataclasses import dataclass, field

from .jars import Jar

#: Package roots of widely shaded libraries -> Maven group:artifact ("*": several artifacts).
LIBRARIES: dict[str, str] = {
    "com/google/common/": "com.google.guava:guava",
    "com/fasterxml/jackson/core/": "com.fasterxml.jackson.core:jackson-core",
    "com/fasterxml/jackson/databind/": "com.fasterxml.jackson.core:jackson-databind",
    "io/netty/": "io.netty:*",
    "org/apache/commons/lang3/": "org.apache.commons:commons-lang3",
    "org/apache/commons/io/": "commons-io:commons-io",
    "org/apache/commons/codec/": "commons-codec:commons-codec",
    "org/apache/commons/compress/": "org.apache.commons:commons-compress",
    "org/yaml/snakeyaml/": "org.yaml:snakeyaml",
    "com/google/protobuf/": "com.google.protobuf:protobuf-java",
    "org/apache/logging/log4j/": "org.apache.logging.log4j:*",
    "io/grpc/": "io.grpc:*",
    "okhttp3/": "com.squareup.okhttp3:okhttp",
    "org/bouncycastle/": "org.bouncycastle:*",
    "org/apache/http/": "org.apache.httpcomponents:*",
    "org/apache/avro/": "org.apache.avro:avro",
    "com/google/gson/": "com.google.code.gson:gson",
    "org/eclipse/jetty/": "org.eclipse.jetty:*",
    "org/apache/zookeeper/": "org.apache.zookeeper:zookeeper",
    "net/minidev/json/": "net.minidev:json-smart",
    "com/nimbusds/jose/": "com.nimbusds:nimbus-jose-jwt",
    "org/apache/thrift/": "org.apache.thrift:libthrift",
    "com/jcraft/jsch/": "com.jcraft:jsch",
    "org/json/": "org.json:json",
    # Added 2027-01-01: further widely embedded libraries with known vulnerabilities.
    "org/apache/commons/collections/": "commons-collections:commons-collections",
    "org/apache/commons/collections4/": "org.apache.commons:commons-collections4",
    "org/apache/commons/text/": "org.apache.commons:commons-text",
    "org/apache/commons/beanutils/": "commons-beanutils:commons-beanutils",
    "org/apache/commons/configuration2/": "org.apache.commons:commons-configuration2",
    "org/apache/commons/configuration/": "commons-configuration:commons-configuration",
    "org/apache/commons/httpclient/": "commons-httpclient:commons-httpclient",
    "org/apache/log4j/": "log4j:log4j",
    "com/thoughtworks/xstream/": "com.thoughtworks.xstream:xstream",
    "com/ctc/wstx/": "com.fasterxml.woodstox:woodstox-core",
    "okio/": "com.squareup.okio:okio",
    "org/xerial/snappy/": "org.xerial.snappy:snappy-java",
    "net/jpountz/lz4/": "org.lz4:lz4-java",
    "org/dom4j/": "org.dom4j:dom4j",
    "com/jayway/jsonpath/": "com.jayway.jsonpath:json-path",
    "org/apache/kafka/": "org.apache.kafka:*",
    "org/apache/hc/client5/": "org.apache.httpcomponents.client5:httpclient5",
    "org/apache/hc/core5/": "org.apache.httpcomponents.core5:*",
    "org/codehaus/jackson/": "org.codehaus.jackson:*",
    "com/fasterxml/jackson/dataformat/yaml/": "com.fasterxml.jackson.dataformat:jackson-dataformat-yaml",
    "com/fasterxml/jackson/dataformat/cbor/": "com.fasterxml.jackson.dataformat:jackson-dataformat-cbor",
    "com/fasterxml/jackson/dataformat/xml/": "com.fasterxml.jackson.dataformat:jackson-dataformat-xml",
    "org/mozilla/javascript/": "org.mozilla:rhino",
    "org/jsoup/": "org.jsoup:jsoup",
    "com/alibaba/fastjson/": "com.alibaba:fastjson",
    "com/alibaba/fastjson2/": "com.alibaba.fastjson2:fastjson2",
}


#: Classes (relative to the root) of which a copy must contain at least one: a package that merely ends like a library
#: root (micrometer's io/micrometer/core/instrument/binder/okhttp3/) is not a copy. Several each, core classes that
#: minimized (shade minimizeJar) copies keep.
MARKERS: dict[str, tuple[str, ...]] = {
    "com/google/common/": ("base/Preconditions", "base/Optional", "base/Strings", "collect/ImmutableList", "collect/Lists"),
    "com/fasterxml/jackson/core/": ("JsonParser", "JsonFactory", "JsonToken", "JsonGenerator"),
    "com/fasterxml/jackson/databind/": ("ObjectMapper", "JsonNode", "JsonDeserializer", "JsonSerializer"),
    "io/netty/": ("util/ReferenceCounted", "util/internal/PlatformDependent", "buffer/ByteBuf", "channel/Channel",
                  "handler/codec/ByteToMessageDecoder"),
    "org/apache/commons/lang3/": ("StringUtils", "Validate", "ObjectUtils", "ArrayUtils"),
    "org/apache/commons/io/": ("IOUtils", "FileUtils", "FilenameUtils", "input/BoundedInputStream", "output/ByteArrayOutputStream",
                               "input/CloseShieldInputStream"),
    "org/apache/commons/codec/": ("binary/Base64", "digest/DigestUtils", "DecoderException", "BinaryEncoder", "Encoder"),
    "org/apache/commons/compress/": ("archivers/ArchiveEntry", "compressors/CompressorInputStream", "utils/IOUtils"),
    "org/yaml/snakeyaml/": ("Yaml", "DumperOptions", "LoaderOptions"),
    "com/google/protobuf/": ("Message", "MessageLite", "CodedInputStream", "ByteString"),
    "org/apache/logging/log4j/": ("LogManager", "Logger", "Level", "core/Logger", "core/LoggerContext"),
    "io/grpc/": ("Status", "Metadata", "ManagedChannel", "Context", "internal/GrpcUtil", "netty/NettyChannelBuilder",
                 "netty/NettyServerBuilder", "netty/GrpcSslContexts", "xds/XdsNameResolverProvider"),
    "okhttp3/": ("OkHttpClient", "Request", "Response", "Call", "HttpUrl"),
    "org/bouncycastle/": ("jce/provider/BouncyCastleProvider", "asn1/ASN1Object", "asn1/ASN1Primitive", "crypto/CipherParameters",
                          "util/Arrays"),
    "org/apache/http/": ("HttpEntity", "HttpRequest", "HttpResponse", "HttpHost", "client/HttpClient"),
    "org/apache/avro/": ("Schema", "generic/GenericRecord", "AvroRuntimeException"),
    "com/google/gson/": ("Gson", "JsonElement", "TypeAdapter", "JsonParser"),
    "org/eclipse/jetty/": ("util/StringUtil", "util/BufferUtil", "server/Server", "http/HttpField", "io/EndPoint",
                           "client/HttpClient", "util/component/LifeCycle"),
    "org/apache/zookeeper/": ("ZooKeeper", "Watcher", "KeeperException"),
    "net/minidev/json/": ("JSONObject", "JSONValue", "JSONArray"),
    "com/nimbusds/jose/": ("JOSEObject", "JWSObject", "Algorithm", "JOSEException"),
    "org/apache/thrift/": ("TException", "TBase", "protocol/TProtocol"),
    "com/jcraft/jsch/": ("JSch", "Session", "JSchException"),
    "org/json/": ("JSONObject", "JSONArray", "JSONException"),
    "org/apache/commons/collections/": ("CollectionUtils", "MapUtils", "Transformer", "functors/InvokerTransformer"),
    "org/apache/commons/collections4/": ("CollectionUtils", "MapUtils", "Transformer"),
    "org/apache/commons/text/": ("StringSubstitutor", "StringEscapeUtils", "TextStringBuilder"),
    "org/apache/commons/beanutils/": ("BeanUtils", "PropertyUtils", "BeanUtilsBean"),
    "org/apache/commons/configuration2/": ("Configuration", "PropertiesConfiguration", "BaseConfiguration"),
    "org/apache/commons/configuration/": ("Configuration", "PropertiesConfiguration", "BaseConfiguration"),
    "org/apache/commons/httpclient/": ("HttpClient", "HttpMethod", "HttpConnection"),
    "org/apache/log4j/": ("Logger", "LogManager", "Category", "PropertyConfigurator"),
    "com/thoughtworks/xstream/": ("XStream", "converters/Converter"),
    "com/ctc/wstx/": ("stax/WstxInputFactory", "api/WstxInputProperties"),
    "okio/": ("Buffer", "Okio", "ByteString", "BufferedSource"),
    "org/xerial/snappy/": ("Snappy", "SnappyInputStream"),
    "net/jpountz/lz4/": ("LZ4Factory", "LZ4Compressor"),
    "org/dom4j/": ("Document", "DocumentHelper", "io/SAXReader"),
    "com/jayway/jsonpath/": ("JsonPath", "Configuration"),
    "org/apache/kafka/": ("clients/producer/KafkaProducer", "clients/consumer/KafkaConsumer", "common/KafkaException"),
    "org/apache/hc/client5/": ("http/impl/classic/HttpClients", "http/classic/HttpClient"),
    "org/apache/hc/core5/": ("http/HttpRequest", "http/HttpEntity", "http/HttpHost"),
    "org/codehaus/jackson/": ("JsonParser", "JsonFactory", "JsonToken"),
    "com/fasterxml/jackson/dataformat/yaml/": ("YAMLFactory", "YAMLMapper", "YAMLParser"),
    "com/fasterxml/jackson/dataformat/cbor/": ("CBORFactory", "CBORParser"),
    "com/fasterxml/jackson/dataformat/xml/": ("XmlMapper", "XmlFactory"),
    "org/mozilla/javascript/": ("Context", "Scriptable", "ScriptableObject"),
    "org/jsoup/": ("Jsoup", "nodes/Document"),
    "com/alibaba/fastjson/": ("JSON", "JSONObject", "JSONArray"),
    "com/alibaba/fastjson2/": ("JSON", "JSONObject", "JSONArray"),
}


#: Packages under a library root that are other libraries (org/json/simple is json-simple, not org.json).
EXCLUDE = ("org/json/simple/",)


@dataclass
class Relocated:
    jar: str
    library: str
    #: The relocation prefix (e.g. org/apache/hadoop/shaded/).
    prefix: str
    classes: int
    #: The jar carries pom.properties for this library.
    metadata: bool
    #: The library's package root (e.g. com/google/common/).
    root: str = ""
    #: The versions the jar's pom.properties name for this library.
    metadata_versions: tuple[str, ...] = ()
    #: The copy's class entries (each class belongs to its deepest relocation only); not in the JSON output.
    names: tuple[str, ...] = field(default=(), repr=False)


def relocated(jar: Jar, unrelocated: bool = False) -> list[Relocated]:
    """The libraries of LIBRARIES whose packages appear in `jar` under another prefix; with `unrelocated`, also those
    at their own package (prefix ""): libraries embedded without relocation (Gradle shadow's -all jars), or the jar's
    own classes when it is the library."""
    found: dict[tuple[str, str, str], list[str]] = {}
    for name in jar.classes:
        # Every place a library root starts a path segment; the deepest one (a shaded copy can itself hold relocated
        # libraries: io/grpc/netty/shaded/io/netty/..., and grpc-netty-shaded's io/grpc/netty/shaded/io/grpc/...).
        best: tuple[int, str, str] | None = None
        for root, lib in LIBRARIES.items():
            i = name.find(root)
            while i >= 0:
                if ((i > 0 and name[i - 1] == "/") or (i == 0 and unrelocated)) and not any(name.startswith(x, i) for x in EXCLUDE) and (best is None or i > best[0]):
                    best = (i, root, lib)
                i = name.find(root, i + 1)
        if best is not None:
            i, root, lib = best
            key = (lib, name[:i], root)
            found.setdefault(key, []).append(name)
    out = []
    for (lib, prefix, root), names in sorted(found.items()):
        present = set(names)
        if not any(f"{prefix}{root}{m}.class" in present for m in MARKERS.get(root, ())):
            continue
        group, artifact = lib.split(":")
        named = tuple(sorted({v for g, a, v in jar.maven if g == group and (artifact == "*" or a == artifact)}))
        out.append(Relocated(jar.path, lib, prefix, len(names), bool(named), root, named, tuple(names)))
    return out


#: Libraries spread over several artifacts: (sub-package root, artifact), most specific first. Their advisories are filed
#: per artifact (netty-codec-http, netty-handler, ...), so each module is identified on its own.
MODULES: dict[str, list[tuple[str, str]]] = {
    "io.netty:*": [
        ("io/netty/handler/codec/http2/", "netty-codec-http2"), ("io/netty/handler/codec/http/", "netty-codec-http"),
        ("io/netty/handler/codec/socks", "netty-codec-socks"), ("io/netty/handler/codec/dns/", "netty-codec-dns"),
        ("io/netty/handler/codec/haproxy/", "netty-codec-haproxy"),
        ("io/netty/handler/codec/compression/", "netty-codec-compression"), ("io/netty/handler/codec/marshalling/", "netty-codec-marshalling"),
        ("io/netty/handler/codec/protobuf/", "netty-codec-protobuf"),
        ("io/netty/handler/codec/rtsp/", "netty-codec-http"), ("io/netty/handler/codec/spdy/", "netty-codec-http"),
        ("io/netty/handler/codec/http3/", "netty-codec-http3"), ("io/netty/handler/codec/quic/", "netty-codec-classes-quic"),
        ("io/netty/handler/codec/xml/", "netty-codec-xml"), ("io/netty/handler/codec/stomp/", "netty-codec-stomp"),
        ("io/netty/handler/codec/mqtt/", "netty-codec-mqtt"), ("io/netty/handler/codec/redis/", "netty-codec-redis"),
        ("io/netty/handler/codec/memcache/", "netty-codec-memcache"), ("io/netty/handler/codec/smtp/", "netty-codec-smtp"),
        ("io/netty/handler/codec/", "netty-codec"),
        ("io/netty/handler/proxy/", "netty-handler-proxy"), ("io/netty/handler/", "netty-handler"),
        ("io/netty/buffer/", "netty-buffer"), ("io/netty/channel/epoll/", "netty-transport-classes-epoll"),
        ("io/netty/channel/kqueue/", "netty-transport-classes-kqueue"), ("io/netty/channel/uring/", "netty-transport-classes-io_uring"),
        ("io/netty/channel/", "netty-transport"), ("io/netty/bootstrap/", "netty-transport"),
        ("io/netty/resolver/dns/", "netty-resolver-dns"), ("io/netty/resolver/", "netty-resolver"), ("io/netty/util/", "netty-common"),
    ],
    "org.eclipse.jetty:*": [
        ("org/eclipse/jetty/server/", "jetty-server"), ("org/eclipse/jetty/servlet/", "jetty-servlet"), ("org/eclipse/jetty/http2/", "org.eclipse.jetty.http2:http2-common"),
        ("org/eclipse/jetty/http/", "jetty-http"), ("org/eclipse/jetty/io/", "jetty-io"), ("org/eclipse/jetty/client/", "jetty-client"),
        ("org/eclipse/jetty/security/", "jetty-security"), ("org/eclipse/jetty/util/", "jetty-util"), ("org/eclipse/jetty/webapp/", "jetty-webapp"),
    ],
    "io.grpc:*": [
        ("io/grpc/netty/", "grpc-netty"), ("io/grpc/okhttp/", "grpc-okhttp"), ("io/grpc/protobuf/services/", "grpc-services"),
        ("io/grpc/protobuf/", "grpc-protobuf"), ("io/grpc/xds/", "grpc-xds"), ("io/grpc/alts/", "grpc-alts"), ("io/grpc/auth/", "grpc-auth"),
        ("io/grpc/services/", "grpc-services"), ("io/grpc/channelz/", "grpc-services"), ("io/grpc/reflection/", "grpc-services"),
        ("io/grpc/binarylog/", "grpc-services"), ("io/grpc/health/", "grpc-services"), ("io/grpc/rls/", "grpc-rls"),
        ("io/grpc/lookup/", "grpc-rls"), ("io/grpc/grpclb/", "grpc-grpclb"), ("io/grpc/lb/", "grpc-grpclb"),
        ("io/grpc/opentelemetry/", "grpc-opentelemetry"), ("io/grpc/census/", "grpc-census"), ("io/grpc/googleapis/", "grpc-googleapis"),
        ("io/grpc/util/", "grpc-util"), ("io/grpc/inprocess/", "grpc-inprocess"),
        ("io/grpc/stub/", "grpc-stub"), ("io/grpc/internal/", "grpc-core"), ("io/grpc/", "grpc-api"),
    ],
    "org.apache.httpcomponents:*": [
        ("org/apache/http/entity/mime/", "httpmime"), ("org/apache/http/nio/", "httpcore-nio"), ("org/apache/http/impl/nio/", "httpcore-nio"),
        ("org/apache/http/impl/client/", "httpclient"), ("org/apache/http/impl/conn/", "httpclient"), ("org/apache/http/impl/cookie/", "httpclient"),
        ("org/apache/http/impl/auth/", "httpclient"), ("org/apache/http/impl/execchain/", "httpclient"), ("org/apache/http/client/", "httpclient"),
        ("org/apache/http/conn/", "httpclient"), ("org/apache/http/auth/", "httpclient"), ("org/apache/http/cookie/", "httpclient"),
        ("org/apache/http/", "httpcore"),
    ],
    "org.apache.logging.log4j:*": [("org/apache/logging/log4j/core/", "log4j-core"), ("org/apache/logging/log4j/", "log4j-api")],
    # Bouncy Castle: provider, PKIX (certificates, CMS, ...), utilities (OER, part of ASN.1), OpenPGP; jdk18on artifacts
    # from 1.71 on, jdk15on before (ALTERNATIVES).
    "org.bouncycastle:*": [
        ("org/bouncycastle/cert/", "bcpkix-jdk18on"), ("org/bouncycastle/cms/", "bcpkix-jdk18on"), ("org/bouncycastle/operator/", "bcpkix-jdk18on"), ("org/bouncycastle/pkcs/", "bcpkix-jdk18on"), ("org/bouncycastle/tsp/", "bcpkix-jdk18on"),
        ("org/bouncycastle/openssl/", "bcpkix-jdk18on"), ("org/bouncycastle/est/", "bcpkix-jdk18on"), ("org/bouncycastle/pkix/", "bcpkix-jdk18on"), ("org/bouncycastle/mime/", "bcpkix-jdk18on"), ("org/bouncycastle/eac/", "bcpkix-jdk18on"),
        ("org/bouncycastle/dvcs/", "bcpkix-jdk18on"), ("org/bouncycastle/voms/", "bcpkix-jdk18on"), ("org/bouncycastle/mozilla/", "bcpkix-jdk18on"), ("org/bouncycastle/its/", "bcpkix-jdk18on"),
        ("org/bouncycastle/asn1/cms/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/cmp/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/cmc/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/crmf/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/esf/", "bcutil-jdk18on"),
        ("org/bouncycastle/asn1/eac/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/dvcs/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/isismtt/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/tsp/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/ess/", "bcutil-jdk18on"),
        ("org/bouncycastle/asn1/smime/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/icao/", "bcutil-jdk18on"), ("org/bouncycastle/asn1/est/", "bcutil-jdk18on"),
        ("org/bouncycastle/tls/", "bctls-jdk18on"), ("org/bouncycastle/jsse/", "bctls-jdk18on"), ("org/bouncycastle/mail/", "bcmail-jdk18on"),
        ("org/bouncycastle/gpg/", "bcpg-jdk18on"), ("org/bouncycastle/oer/", "bcutil-jdk18on"), ("org/bouncycastle/openpgp/", "bcpg-jdk18on"), ("org/bouncycastle/bcpg/", "bcpg-jdk18on"),
        ("org/bouncycastle/", "bcprov-jdk18on"),
    ],
    "org.codehaus.jackson:*": [
        ("org/codehaus/jackson/map/", "jackson-mapper-asl"), ("org/codehaus/jackson/xc/", "jackson-xc"),
        ("org/codehaus/jackson/jaxrs/", "jackson-jaxrs"), ("org/codehaus/jackson/", "jackson-core-asl"),
    ],
    "org.apache.kafka:*": [
        ("org/apache/kafka/streams/", "kafka-streams"), ("org/apache/kafka/connect/", "connect-api"), ("org/apache/kafka/", "kafka-clients"),
    ],
    "org.apache.httpcomponents.core5:*": [("org/apache/hc/core5/http2/", "httpcore5-h2"), ("org/apache/hc/core5/", "httpcore5")],
}


def modules(library: str, normalized: list[str]) -> dict[str, list[str]]:
    """Normalized class names of a multi-artifact library's copy, grouped by artifact (group:artifact)."""
    group = library.split(":")[0]
    out: dict[str, list[str]] = {}
    for name in normalized:
        for root, artifact in MODULES.get(library, []):
            if name.startswith(root):
                # An artifact of another group is written "group:artifact".
                out.setdefault(artifact if ":" in artifact else f"{group}:{artifact}", []).append(name)
                break
    return out


#: Other artifacts that hold an artifact's classes in other releases: Netty 4.2 split netty-codec (empty from 4.2 on)
#: into netty-codec-base, -compression, -marshalling and -protobuf; OkHttp 5 publishes its JVM classes as okhttp-jvm;
#: gRPC moved io/grpc/util and io/grpc/inprocess out of grpc-core.
#: A copy is compared with the artifact and each alternative; the best match wins.
ALTERNATIVES: dict[str, list[str]] = {
    "com.squareup.okhttp3:okhttp": ["com.squareup.okhttp3:okhttp-jvm"],
    # gRPC split grpc-util and grpc-inprocess out of grpc-core (1.4x-1.5x).
    "io.grpc:grpc-util": ["io.grpc:grpc-core"],
    "io.grpc:grpc-inprocess": ["io.grpc:grpc-core"],
    "org.bouncycastle:bcprov-jdk18on": ["org.bouncycastle:bcprov-jdk15on"],
    "org.bouncycastle:bcpkix-jdk18on": ["org.bouncycastle:bcpkix-jdk15on"],
    "org.bouncycastle:bcutil-jdk18on": ["org.bouncycastle:bcutil-jdk15on"],
    "org.bouncycastle:bcpg-jdk18on": ["org.bouncycastle:bcpg-jdk15on"],
    "org.bouncycastle:bctls-jdk18on": ["org.bouncycastle:bctls-jdk15on"],
    "org.bouncycastle:bcmail-jdk18on": ["org.bouncycastle:bcmail-jdk15on"],
    "io.netty:netty-codec": ["io.netty:netty-codec-base"],
    "io.netty:netty-codec-compression": ["io.netty:netty-codec"],
    "io.netty:netty-codec-marshalling": ["io.netty:netty-codec"],
    "io.netty:netty-codec-protobuf": ["io.netty:netty-codec"],
    "com.squareup.okio:okio": ["com.squareup.okio:okio-jvm"],
    "org.lz4:lz4-java": ["at.yawk.lz4:lz4-java"],
    "log4j:log4j": ["ch.qos.reload4j:reload4j", "org.apache.logging.log4j:log4j-1.2-api"],
    "com.fasterxml.woodstox:woodstox-core": ["org.codehaus.woodstox:woodstox-core-asl"],
}

#: Multi-artifact libraries whose modules are released together under one version (one identified module gives the
#: others' version).
SHARED_VERSION = {"io.netty:*", "org.eclipse.jetty:*", "io.grpc:*", "org.apache.logging.log4j:*", "org.bouncycastle:*",
                  "org.codehaus.jackson:*", "org.apache.kafka:*", "org.apache.httpcomponents.core5:*"}
