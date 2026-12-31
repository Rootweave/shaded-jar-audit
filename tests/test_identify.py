import io
import json
import zipfile

from shaded_jar_audit.classfile import fingerprint
from shaded_jar_audit.identify import identify
from shaded_jar_audit.osv import advisories

from test_classfile import RELOCATED, V1, V2


def jar(entries):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, d in entries.items():
            z.writestr(n, d)
    return b.getvalue()


def test_identify_the_release_whose_classes_match_and_osv():
    repo = {
        "https://repo1.maven.org/maven2/lib/x/util/maven-metadata.xml": b"<metadata><versioning><versions><version>1.0</version><version>2.0</version><version>2.1-beta</version></versions></versioning></metadata>",
        "https://repo1.maven.org/maven2/lib/x/util/1.0/util-1.0.jar": jar({"lib/x/Util.class": V1}),
        "https://repo1.maven.org/maven2/lib/x/util/2.0/util-2.0.jar": jar({"lib/x/Util.class": V2}),
    }
    name, h = fingerprint(RELOCATED, "shaded/")
    r = identify({name: h}, "lib.x", "util", repo.get)
    assert r.version == "1.0"
    assert r.scores[0] == ("1.0", 1)
    # Nothing matches: no version claimed.
    assert identify({name: "0" * 24}, "lib.x", "util", repo.get).version is None
    # Unknown artifact or odd names: nothing fetched.
    assert identify({name: h}, "lib.x", "../evil", repo.get).version is None
    errors = []
    out = advisories([("lib.x:util", "1.0")], errors, post=lambda body: json.dumps({"results": [{"vulns": [{"id": "GHSA-x"}]}]}))
    assert out == {("lib.x:util", "1.0"): ["GHSA-x"]} and errors == []
    out = advisories([("lib.x:util", "1.0")], errors, post=lambda body: json.dumps({"results": []}))
    assert out == {("lib.x:util", "1.0"): None} and len(errors) == 1


def test_multi_artifact_libraries_are_split_into_modules():
    from shaded_jar_audit.relocated import SHARED_VERSION, modules
    names = ["io/netty/handler/codec/http/HttpObjectDecoder", "io/netty/handler/ssl/SslHandler", "io/netty/util/Version", "io/netty/buffer/ByteBuf", "io/netty/other/X"]
    assert modules("io.netty:*", names) == {
        "io.netty:netty-codec-http": ["io/netty/handler/codec/http/HttpObjectDecoder"],
        "io.netty:netty-handler": ["io/netty/handler/ssl/SslHandler"],
        "io.netty:netty-common": ["io/netty/util/Version"],
        "io.netty:netty-buffer": ["io/netty/buffer/ByteBuf"],
    }
    assert "io.netty:*" in SHARED_VERSION and "org.apache.httpcomponents:*" not in SHARED_VERSION


def test_identify_any_takes_the_alternative_artifact_that_matches():
    from shaded_jar_audit.identify import identify_any
    from shaded_jar_audit.relocated import ALTERNATIVES, MODULES, modules

    meta = b"<metadata><versioning><versions><version>5.0</version></versions></versioning></metadata>"
    repo = {
        # The old artifact name: a release without the classes (as okhttp 5 and netty-codec 4.2 are).
        "https://repo1.maven.org/maven2/lib/x/util/maven-metadata.xml": meta,
        "https://repo1.maven.org/maven2/lib/x/util/5.0/util-5.0.jar": jar({"META-INF/MANIFEST.MF": b""}),
        "https://repo1.maven.org/maven2/lib/x/util-jvm/maven-metadata.xml": meta,
        "https://repo1.maven.org/maven2/lib/x/util-jvm/5.0/util-jvm-5.0.jar": jar({"lib/x/Util.class": V1}),
    }
    name, h = fingerprint(RELOCATED, "shaded/")
    ga, r = identify_any({name: h}, ["lib.x:util", "lib.x:util-jvm"], repo.get)
    assert (ga, r.version) == ("lib.x:util-jvm", "5.0")
    # None matches: the first artifact, no version.
    ga, r = identify_any({name: "0" * 24}, ["lib.x:util", "lib.x:util-jvm"], repo.get)
    assert ga == "lib.x:util" and r.version is None
    # Netty 4.2's codec split: compression and base classes are separate modules, each with the 4.1 artifact as alternative.
    grouped = modules("io.netty:*", ["io/netty/handler/codec/compression/Zlib", "io/netty/handler/codec/ByteToMessageDecoder",
                                     "io/netty/handler/codec/spdy/SpdyFrame", "io/netty/channel/uring/IoUring"])
    assert grouped == {"io.netty:netty-codec-compression": ["io/netty/handler/codec/compression/Zlib"],
                       "io.netty:netty-codec": ["io/netty/handler/codec/ByteToMessageDecoder"],
                       "io.netty:netty-codec-http": ["io/netty/handler/codec/spdy/SpdyFrame"],
                       "io.netty:netty-transport-classes-io_uring": ["io/netty/channel/uring/IoUring"]}
    assert ALTERNATIVES["io.netty:netty-codec-compression"] == ["io.netty:netty-codec"]
    assert all(ga.count(":") == 1 for ga in ALTERNATIVES) and "io.netty:*" in MODULES


def test_a_tie_gives_candidates_not_a_version():
    meta = b"<metadata><versioning><versions><version>1.0</version><version>1.1</version><version>2.0</version></versions></versioning></metadata>"
    repo = {
        "https://repo1.maven.org/maven2/lib/x/util/maven-metadata.xml": meta,
        "https://repo1.maven.org/maven2/lib/x/util/1.0/util-1.0.jar": jar({"lib/x/Util.class": V1}),
        "https://repo1.maven.org/maven2/lib/x/util/1.1/util-1.1.jar": jar({"lib/x/Util.class": V1}),
        "https://repo1.maven.org/maven2/lib/x/util/2.0/util-2.0.jar": jar({"lib/x/Util.class": V2}),
    }
    name, h = fingerprint(RELOCATED, "shaded/")
    r = identify({name: h}, "lib.x", "util", repo.get)
    assert r.version is None and r.candidates == ["1.0", "1.1"]
    # Under half of the copy's classes: no candidates either.
    r = identify({name: h, "lib/x/Other": "1" * 24, "lib/x/More": "2" * 24}, "lib.x", "util", repo.get)
    assert r.version is None and r.candidates == []
