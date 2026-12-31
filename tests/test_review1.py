import io
import json
import zipfile

from shaded_jar_audit.__main__ import main
from shaded_jar_audit.identify import versions
from shaded_jar_audit.jars import Jar, read_jars
from shaded_jar_audit.osv import advisories
from shaded_jar_audit.relocated import modules, relocated


def corrupt_deflated(name: str, payload: bytes) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, payload)
    data = bytearray(b.getvalue())
    # Corrupt the deflate stream right after the local header and name.
    start = 30 + len(name)
    for k in range(start, start + 8):
        data[k] ^= 0xFF
    return bytes(data)


def test_corrupt_entries_are_warnings_and_exit_2(tmp_path):
    p = tmp_path / "pomz.jar"
    p.write_bytes(corrupt_deflated("META-INF/maven/g/a/pom.properties", b"groupId=g\nartifactId=a\nversion=1\n" * 50))
    warnings: list[str] = []
    assert [j.maven for j in read_jars(str(p), warnings=warnings)] == [[]]
    assert len(warnings) == 1
    assert main(["--no-versions", str(p)]) == 2


def test_relocation_deepest_prefix_and_json_simple():
    jar = Jar("x.jar", classes=["io/grpc/netty/shaded/io/grpc/Status.class", "io/grpc/netty/shaded/io/netty/buffer/ByteBuf.class", "io/grpc/Server.class", "com/acme/shaded/org/json/simple/JSONObject.class", "com/acme/shaded/org/json/JSONObject.class"])
    got = sorted((r.library, r.prefix) for r in relocated(jar))
    assert got == [("io.grpc:*", "io/grpc/netty/shaded/"), ("io.netty:*", "io/grpc/netty/shaded/"), ("org.json:json", "com/acme/shaded/")]
    assert [r.classes for r in relocated(jar) if r.library == "org.json:json"] == [1]


def test_modules_other_group_and_httpclient_packages():
    assert modules("org.eclipse.jetty:*", ["org/eclipse/jetty/http2/Frame"]) == {"org.eclipse.jetty.http2:http2-common": ["org/eclipse/jetty/http2/Frame"]}
    assert modules("org.apache.httpcomponents:*", ["org/apache/http/impl/conn/X", "org/apache/http/HttpRequest", "org/apache/http/entity/mime/Y"]) == {
        "org.apache.httpcomponents:httpclient": ["org/apache/http/impl/conn/X"],
        "org.apache.httpcomponents:httpcore": ["org/apache/http/HttpRequest"],
        "org.apache.httpcomponents:httpmime": ["org/apache/http/entity/mime/Y"],
    }


def test_malformed_osv_answers_are_errors():
    for answer in ("[]", json.dumps({"results": [[1]]}), json.dumps({"results": [{"vulns": None}]}), json.dumps({"results": [{"vulns": [{"id": ["x"]}]}]})):
        errors: list[str] = []
        out = advisories([("g:a", "1")], errors, post=lambda body, a=answer: a)
        assert out[("g:a", "1")] in (None, []), answer


def test_pre_releases_by_token():
    meta = "".join(f"<version>{v}</version>" for v in ["2.9.0.pr1", "2.9.0", "5.3.27.RELEASE", "1.0.0-pre1", "8.0.0.M2", "3.0.0", "21-ea"]).encode()
    assert versions("g", "a", lambda url: b"<metadata>" + meta + b"</metadata>") == ["2.9.0", "5.3.27.RELEASE", "3.0.0"]
