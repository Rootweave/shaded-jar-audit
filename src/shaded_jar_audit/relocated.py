"""Relocated copies of well-known libraries: their packages found under another package prefix (maven-shade's
relocation: com/google/common -> org/apache/hadoop/shaded/com/google/common), and whether the jar still carries their
Maven metadata (copies without it are invisible to scanners that read pom.properties). A first slice: the library
table below; exact versions will come from class fingerprints."""

from __future__ import annotations

from dataclasses import dataclass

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
}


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


def relocated(jar: Jar) -> list[Relocated]:
    """The libraries of LIBRARIES whose packages appear in `jar` under another prefix."""
    found: dict[tuple[str, str, str], int] = {}
    for name in jar.classes:
        for root, lib in LIBRARIES.items():
            i = name.find(root)
            if i > 0 and name[i - 1] == "/":
                key = (lib, name[:i], root)
                found[key] = found.get(key, 0) + 1
                break
    out = []
    for (lib, prefix, root), count in sorted(found.items()):
        group, artifact = lib.split(":")
        named = tuple(sorted({v for g, a, v in jar.maven if g == group and (artifact == "*" or a == artifact)}))
        out.append(Relocated(jar.path, lib, prefix, count, bool(named), root, named))
    return out
