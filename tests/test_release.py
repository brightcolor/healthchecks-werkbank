"""Versionsvergabe beim Merge: tools/ci/next-version und tools/ci/release-version."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
BASH = os.environ.get("WB_BASH") or shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash fehlt; WB_BASH auf den Pfad von bash setzen")
NEXT = WURZEL / "tools" / "ci" / "next-version"
RELEASE = WURZEL / "tools" / "ci" / "release-version"


def posix(pfad: Path) -> str:
    return pfad.as_posix()


def git(ordner: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(ordner), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout.strip()


@pytest.mark.parametrize("labels, erwartet", [
    ("", "1.1.2"),
    ("patch", "1.1.2"),
    ("minor", "1.2.0"),
    ("major", "2.0.0"),
    ("patch,Major, minor", "2.0.0"),
    ("theme-rot", "1.1.2"),
])
def test_naechste_version_aus_labels(labels, erwartet):
    erg = subprocess.run([BASH, posix(NEXT), "1.1.1", labels], capture_output=True, text=True, encoding="utf-8")
    assert erg.returncode == 0, erg.stderr
    assert erg.stdout.strip() == erwartet


def test_naechste_version_meldet_kaputte_eingabe():
    erg = subprocess.run([BASH, posix(NEXT), "1.1", ""], capture_output=True, text=True, encoding="utf-8")
    assert erg.returncode == 1
    assert "MAJOR.MINOR.PATCH" in erg.stderr


@pytest.fixture
def repo(tmp_path):
    """Ein Server-Repository mit VERSION, CHANGELOG und README und ein Klon davon wie in der CI."""
    server = tmp_path / "server.git"
    subprocess.run(["git", "init", "--bare", "-b", "main", str(server)], check=True, capture_output=True)
    klon = tmp_path / "klon"
    subprocess.run(["git", "clone", str(server), str(klon)], check=True, capture_output=True)
    git(klon, "config", "user.name", "Test")
    git(klon, "config", "user.email", "test@example.invalid")
    git(klon, "config", "core.autocrlf", "false")
    (klon / "VERSION").write_text("1.1.1\n", encoding="utf-8", newline="\n")
    (klon / "CHANGELOG.md").write_text("## @@VERSION@@\n\n- neu\n", encoding="utf-8", newline="\n")
    (klon / "README.md").write_text(
        "Stand: @@VERSION@@\nDer Platzhalter @@VERSION@@ steht hier als Beschreibung.\n", encoding="utf-8", newline="\n")
    git(klon, "add", ".")
    git(klon, "commit", "-m", "Anfang")
    git(klon, "push", "origin", "main")
    return server, klon


def release(klon: Path, tmp_path: Path, **umgebung):
    ausgabe = tmp_path / "ausgabe.txt"
    ausgabe.write_text("", encoding="utf-8")
    env = dict(os.environ, NUMBER="7", LABELS="minor", TITLE="Probe", RELEASE_PUSH_WAIT_SECONDS="0",
               GITHUB_OUTPUT=posix(ausgabe), **umgebung)
    erg = subprocess.run([BASH, posix(RELEASE)], cwd=klon, env=env, capture_output=True, text=True, encoding="utf-8")
    werte = dict(z.split("=", 1) for z in ausgabe.read_text(encoding="utf-8").splitlines() if "=" in z)
    return erg, werte


def test_release_schreibt_nummer_commit_und_tag(repo, tmp_path):
    server, klon = repo
    erg, werte = release(klon, tmp_path)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert werte == {"new": "1.2.0", "dispatch": "true"}
    assert git(server, "show", "main:VERSION") == "1.2.0"
    assert git(server, "show", "main:CHANGELOG.md").startswith("## 1.2.0")
    readme = git(server, "show", "main:README.md")
    assert "Stand: 1.2.0" in readme
    assert "Der Platzhalter @@VERSION@@ steht hier" in readme
    assert git(server, "log", "-1", "--format=%s", "main") == "Version 1.2.0 (Pull Request #7)"
    assert "[skip ci]" in git(server, "log", "-1", "--format=%b", "main")
    assert git(server, "cat-file", "-t", "v1.2.0") == "tag"


def test_release_wiederholt_vergibt_keine_zweite_nummer(repo, tmp_path):
    server, klon = repo
    release(klon, tmp_path)
    erg, werte = release(klon, tmp_path)
    assert erg.returncode == 0, erg.stdout + erg.stderr
    assert werte == {"new": "1.2.0", "dispatch": "true"}
    assert git(server, "tag", "--list") == "v1.2.0"


def test_release_bricht_bei_vorhandenem_tag_ab(repo, tmp_path):
    server, klon = repo
    git(klon, "tag", "v1.2.0")
    git(klon, "push", "origin", "v1.2.0")
    erg, _ = release(klon, tmp_path)
    assert erg.returncode == 1
    assert "Das Tag v1.2.0 gibt es schon" in erg.stderr
    assert git(server, "show", "main:VERSION") == "1.1.1"


@pytest.mark.parametrize("name, wert", [
    ("NUMBER", ""), ("RELEASE_PUSH_ATTEMPTS", "0"), ("RELEASE_PUSH_WAIT_SECONDS", "999"),
])
def test_release_meldet_ungueltige_einstellung(repo, tmp_path, name, wert):
    _, klon = repo
    ausgabe = tmp_path / "ausgabe.txt"
    ausgabe.write_text("", encoding="utf-8")
    env = dict(os.environ, NUMBER="7", GITHUB_OUTPUT=posix(ausgabe))
    env[name] = wert
    erg = subprocess.run([BASH, posix(RELEASE)], cwd=klon, env=env, capture_output=True, text=True, encoding="utf-8")
    assert erg.returncode == 1
    assert (name if name != "NUMBER" else "Nummer des Pull Requests") in erg.stderr
