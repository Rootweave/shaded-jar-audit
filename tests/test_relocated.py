import io
import zipfile

from shaded_jar_audit.__main__ import main
from shaded_jar_audit.jars import read_jars
from shaded_jar_audit.relocated import relocated


def make_jar(entries: dict[str, bytes]) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return b.getvalue()


def test_relocated_with_and_without_metadata_and_nested(tmp_path):
    inner = make_jar({"org/x/shaded/com/google/gson/Gson.class": b"x", "META-INF/maven/com.google.code.gson/gson/pom.properties": b"groupId=com.google.code.gson\nartifactId=gson\nversion=2.8.0\n"})
    outer = make_jar({
        "org/apache/hadoop/shaded/com/google/common/base/Joiner.class": b"x",
        "org/apache/hadoop/shaded/com/google/common/base/Preconditions.class": b"x",
        "com/google/common/base/Strings.class": b"x",  # not relocated
        "BOOT-INF/lib/inner.jar": inner,
    })
    p = tmp_path / "app.jar"
    p.write_bytes(outer)
    jars = list(read_jars(str(p)))
    assert [j.path for j in jars] == [str(p), f"{p}!/BOOT-INF/lib/inner.jar"]
    found = [r for j in jars for r in relocated(j)]
    assert [(r.library, r.prefix, r.classes, r.metadata) for r in found] == [
        ("com.google.guava:guava", "org/apache/hadoop/shaded/", 2, False),
        ("com.google.code.gson:gson", "org/x/shaded/", 1, True),
    ]
    # Without version lookups (no network in tests): relocated copies without metadata -> 1.
    assert main(["--no-versions", str(p)]) == 1


def test_unreadable_and_usage(tmp_path, capsys):
    bad = tmp_path / "bad.jar"
    bad.write_bytes(b"not a zip")
    assert main([str(bad)]) == 2
    assert main([]) == 2
    assert main(["--nope", str(bad)]) == 2
    assert main(["--version"]) == 0
