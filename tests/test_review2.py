import io
import zipfile

from shaded_jar_audit.__main__ import _copy_prints
from shaded_jar_audit.classfile import _strip
from shaded_jar_audit.identify import default_fetcher
from shaded_jar_audit.jars import Jar
from shaded_jar_audit.relocated import relocated

from test_review1 import corrupt_deflated


def test_prefix_is_undone_only_where_a_class_name_starts():
    assert _strip("a/x/C", "a/") == "x/C"
    assert _strip("java/lang/String", "a/") == "java/lang/String"
    assert _strip("(La/x/C;Ljava/lang/String;)[La/x/D;", "a/") == "(Lx/C;Ljava/lang/String;)[Lx/D;"
    assert _strip("(ILa/x/C;)V", "a/") == "(ILx/C;)V"
    assert _strip("(Lfoo/a/x/C;)V", "a/") == "(Lfoo/a/x/C;)V"


def test_a_copy_has_only_its_own_classes():
    # A grpc copy that holds a deeper relocated Netty copy: the Netty classes belong to the Netty copy only.
    names = ["p/io/grpc/netty/NettyChannelBuilder.class", "p/io/grpc/netty/shaded/io/netty/buffer/ByteBuf.class"]
    found = {r.library: r.names for r in relocated(Jar("x.jar", names, []))}
    assert found == {"io.grpc:*": ("p/io/grpc/netty/NettyChannelBuilder.class",),
                     "io.netty:*": ("p/io/grpc/netty/shaded/io/netty/buffer/ByteBuf.class",)}


def test_unreadable_class_entries_are_warnings():
    data = corrupt_deflated("p/com/google/common/base/X.class", b"\xca\xfe\xba\xbe" + b"\0" * 4000)
    warnings: list[str] = []
    assert _copy_prints(data, "p/", {"p/com/google/common/base/X.class"}, warnings) == {}
    assert len(warnings) == 1


def test_an_unwritable_cache_is_skipped_and_incomplete_downloads_are_errors(tmp_path, monkeypatch):
    in_the_way = tmp_path / "file"
    in_the_way.write_text("")
    errors: list[str] = []
    fetch = default_fetcher(cache=in_the_way / "sub", errors=errors)
    import urllib.request

    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("a/A.class", b"x")
    good = zipped.getvalue()

    class Answer(io.BytesIO):
        def __init__(self, data, length):
            super().__init__(data)
            self.headers = {"Content-Length": str(length)}

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    calls = []
    answers = {"a-1.jar": (good, len(good)), "maven-metadata.xml": (b"<m/>", 4), "a-2.jar": (good[:20], len(good))}
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: calls.append(req.full_url) or Answer(*answers[req.full_url.rsplit("/", 1)[1]]))
    assert fetch("https://repo1.maven.org/maven2/g/a/1/a-1.jar") == good
    # maven-metadata.xml: fetched once per run.
    assert fetch("https://repo1.maven.org/maven2/g/a/maven-metadata.xml") == b"<m/>"
    assert fetch("https://repo1.maven.org/maven2/g/a/maven-metadata.xml") == b"<m/>"
    assert len(calls) == 2 and errors == []
    # Fewer bytes than promised (a dropped connection): an error, not a release without classes.
    assert fetch("https://repo1.maven.org/maven2/g/a/2/a-2.jar") is None
    assert len(errors) == 1 and "incomplete" in errors[0]


def test_a_broken_cached_jar_is_fetched_again(tmp_path, monkeypatch):
    fetch = default_fetcher(cache=tmp_path, errors=[])
    url = "https://repo1.maven.org/maven2/g/a/1/a-1.jar"
    (tmp_path / "repo1.maven.org_maven2_g_a_1_a-1.jar").write_bytes(b"PK broken")
    import urllib.request
    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout: (_ for _ in ()).throw(OSError("offline")))
    assert fetch(url) is None
    assert not (tmp_path / "repo1.maven.org_maven2_g_a_1_a-1.jar").exists()


def test_a_package_that_merely_ends_like_a_library_is_not_a_copy():
    # micrometer-core's own io/micrometer/core/instrument/binder/okhttp3/ package: no OkHttp class in it.
    own = ["io/micrometer/core/instrument/binder/okhttp3/OkHttpMetricsEventListener.class"]
    assert relocated(Jar("m.jar", own, [])) == []
    copy = own + ["io/micrometer/core/instrument/binder/okhttp3/OkHttpClient.class"]
    assert [r.library for r in relocated(Jar("m.jar", copy, []))] == ["com.squareup.okhttp3:okhttp"]


def test_class_entries_compressed_like_bombs_are_warnings():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("p/com/google/common/base/X.class", b"\xca\xfe\xba\xbe" + b"\0" * 1_000_000)
    warnings: list[str] = []
    assert _copy_prints(b.getvalue(), "p/", {"p/com/google/common/base/X.class"}, warnings) == {}
    assert len(warnings) == 1 and "not read" in warnings[0]


def test_several_prefixes_longest_first():
    p = ("x/shaded/", "x/shaded/io/grpc/netty/shaded/")
    assert _strip("x/shaded/io/grpc/netty/shaded/io/grpc/netty/A", p) == "io/grpc/netty/A"
    assert _strip("(Lx/shaded/io/grpc/Status;)V", p) == "(Lio/grpc/Status;)V"


def test_a_tied_module_takes_the_shared_version_only_if_its_classes_match_it(tmp_path, monkeypatch, capsys):
    import json as _json
    import shaded_jar_audit.__main__ as cli
    from shaded_jar_audit.identify import Identified

    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n in ("p/io/netty/buffer/ByteBuf.class", "p/io/netty/util/A.class", "p/io/netty/channel/B.class"):
            z.writestr(n, b"x")
    p = tmp_path / "n.jar"
    p.write_bytes(b.getvalue())
    prints = {"io/netty/buffer/ByteBuf": "1", "io/netty/util/A": "2", "io/netty/channel/B": "3"}
    monkeypatch.setattr(cli, "_copy_prints", lambda source, prefix, classes, warnings: dict(prints))

    def identify_any(copy, candidates, fetch, cache):
        if "io/netty/channel/B" in copy:  # netty-transport: a tie that leaves out 4.1.2 (not compared)
            return candidates[0], Identified(None, [("4.1.0", 1), ("4.1.1", 1)], 1, ["4.1.0", "4.1.1"])
        return candidates[0], Identified("4.1.2", [("4.1.2", 1)], 1)

    monkeypatch.setattr(cli, "identify_any", identify_any)
    monkeypatch.setattr(cli, "advisories", lambda pairs, errors: {k: [] for k in pairs})
    for transport_hash, expected in (("3", "4.1.2"), ("other", None)):
        monkeypatch.setattr(cli, "release_prints", lambda g, a, v, fetch, cache, h=transport_hash: {"io/netty/channel/B": h})
        assert cli.main(["--json", str(p)]) == 1  # no Maven metadata
        mods = {m["library"]: m for m in _json.loads(capsys.readouterr().out)[0]["modules"]}
        assert mods["io.netty:netty-transport"]["version"] == expected
        assert mods["io.netty:netty-common"]["version"] == "4.1.2"


def test_unrelocated_copies_only_when_asked():
    names = ["com/google/common/base/Preconditions.class", "com/google/common/base/Strings.class", "app/Main.class",
             "x/shaded/com/google/gson/Gson.class"]
    assert [(r.library, r.prefix) for r in relocated(Jar("a.jar", names, []))] == [("com.google.code.gson:gson", "x/shaded/")]
    got = sorted((r.library, r.prefix, r.classes) for r in relocated(Jar("a.jar", names, []), unrelocated=True))
    assert got == [("com.google.code.gson:gson", "x/shaded/", 1), ("com.google.guava:guava", "", 2)]


def test_libraries_added_in_0_2():
    from shaded_jar_audit.relocated import ALTERNATIVES, LIBRARIES, MARKERS, modules

    assert set(LIBRARIES) == set(MARKERS) and len(LIBRARIES) == 50
    names = ["x/org/apache/kafka/clients/producer/KafkaProducer.class", "x/org/apache/kafka/streams/KafkaStreams.class",
             "x/org/codehaus/jackson/map/ObjectMapper.class", "x/org/codehaus/jackson/JsonParser.class"]
    found = {r.library: r for r in relocated(Jar("k.jar", names, []))}
    assert set(found) == {"org.apache.kafka:*", "org.codehaus.jackson:*"}
    assert modules("org.apache.kafka:*", ["org/apache/kafka/clients/producer/KafkaProducer", "org/apache/kafka/streams/KafkaStreams"]) == {
        "org.apache.kafka:kafka-clients": ["org/apache/kafka/clients/producer/KafkaProducer"],
        "org.apache.kafka:kafka-streams": ["org/apache/kafka/streams/KafkaStreams"]}
    assert ALTERNATIVES["com.squareup.okio:okio"] == ["com.squareup.okio:okio-jvm"]
    assert "ch.qos.reload4j:reload4j" in ALTERNATIVES["log4j:log4j"]


def test_a_metadata_version_wins_when_the_classes_match_it_nearly_as_well(monkeypatch):
    import shaded_jar_audit.__main__ as cli

    prints = {f"c{i}": str(i) for i in range(20)}
    # 5.4.0 (named by the jar's metadata) matches 18 classes, the best release 19: 18 >= 0.9 * 19 -> 5.4.0.
    releases = {"5.4.0": {f"c{i}": str(i) for i in range(18)}, "1.0": {f"c{i}": str(i) for i in range(5)}}
    monkeypatch.setattr(cli, "release_prints", lambda g, a, v, fetch, cache: releases.get(v))
    entry = {"version": "6.0.0", "scores": [("6.0.0", 19)]}
    cli._prefer_metadata(entry, prints, "g:a", ("5.4.0",), None, {})
    assert entry["version"] == "5.4.0" and "metadata" in entry["from"] and entry["scores"][0] == ("5.4.0", 18)
    # A clear contradiction (hadoop's Guava: metadata 32.0.1-jre far behind 27.0-jre) keeps the classes' answer.
    entry = {"version": "27.0-jre", "scores": [("27.0-jre", 19)]}
    cli._prefer_metadata(entry, prints, "g:a", ("1.0",), None, {})
    assert entry["version"] == "27.0-jre" and "from" not in entry
    # A tie that the metadata version is part of resolves to it.
    entry = {"version": None, "candidates": ["5.4.0", "5.4.1"], "scores": [("5.4.0", 17), ("5.4.1", 17)]}
    cli._prefer_metadata(entry, prints, "g:a", ("5.4.0",), None, {})
    assert entry["version"] == "5.4.0" and "candidates" not in entry


def test_too_many_requests_is_retried_after_waiting(monkeypatch, tmp_path):
    import urllib.error
    import urllib.request
    import shaded_jar_audit.identify as ident

    waits = []
    monkeypatch.setattr(ident.time, "sleep", waits.append)
    answers = [urllib.error.HTTPError("u", 429, "Too Many", {"Retry-After": "7"}, None)] * 3
    def urlopen(req, timeout):
        raise answers.pop(0)
    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    errors: list[str] = []
    assert ident.default_fetcher(cache=tmp_path, errors=errors)("https://repo1.maven.org/maven2/g/a/maven-metadata.xml") is None
    assert waits == [7.0, 7.0] and errors == ["https://repo1.maven.org/maven2/g/a/maven-metadata.xml: HTTP 429"]
    assert ident._retry_after(None, 0) == 10.0 and ident._retry_after("9999", 0) == 120.0
