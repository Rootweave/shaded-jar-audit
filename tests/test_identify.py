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
