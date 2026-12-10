"""Ping an den Healthchecks-Check (tools/ci/ping-healthcheck) und Schließen alter Issues (tools/ci/meldung.sh)."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
BASH = os.environ.get("WB_BASH") or shutil.which("bash")
pytestmark = pytest.mark.skipif(BASH is None, reason="bash fehlt; WB_BASH auf den Pfad von bash setzen")
PING = "https://hc.example.invalid/ping/geheime-kennung"

CURL = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
exit "${FAKE_CURL_RC:-0}"
"""
GH = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_LOG"
case "$*" in
  "issue list"*) printf '%b' "${FAKE_ISSUES:-}" ;;
esac
"""


def posix(pfad) -> str:
    text = Path(pfad).as_posix()
    m = re.match(r"^([A-Za-z]):/(.*)$", text)
    return f"/{m.group(1).lower()}/{m.group(2)}" if (m and os.name == "nt") else text


def lauf(tmp_path, skript, *args, **umgebung):
    bin_ = tmp_path / "bin"
    bin_.mkdir(exist_ok=True)
    for name, inhalt in (("curl", CURL), ("gh", GH)):
        datei = bin_ / name
        datei.write_text(inhalt, encoding="utf-8", newline="\n")
        datei.chmod(0o755)
    log, summary = tmp_path / "aufrufe.log", tmp_path / "summary.md"
    log.write_text("", encoding="utf-8")
    basis = {k: v for k, v in os.environ.items() if not k.startswith(("HEALTHCHECK_", "GH_"))}
    env = dict(basis, PATH=str(bin_) + os.pathsep + os.environ.get("PATH", ""), FAKE_LOG=posix(log),
               GITHUB_STEP_SUMMARY=posix(summary), **umgebung)
    erg = subprocess.run([BASH, posix(WURZEL / "tools" / "ci" / skript), *args], cwd=tmp_path, env=env,
                         capture_output=True, text=True, encoding="utf-8")
    text = summary.read_text(encoding="utf-8") if summary.exists() else ""
    return erg, log.read_text(encoding="utf-8").splitlines(), text


@pytest.mark.parametrize("art, ziel", [("start", PING + "/start"), ("success", PING), ("fail", PING + "/fail")])
def test_ping_geht_an_die_passende_adresse(tmp_path, art, ziel):
    erg, aufrufe, _ = lauf(tmp_path, "ping-healthcheck", art, HEALTHCHECK_PING_URL=PING)
    assert erg.returncode == 0, erg.stderr
    assert len(aufrufe) == 1 and aufrufe[0].endswith(" " + ziel)
    assert "geheime-kennung" not in erg.stdout + erg.stderr


def test_ping_nimmt_frist_und_versuche_aus_den_einstellungen(tmp_path):
    _, aufrufe, _ = lauf(tmp_path, "ping-healthcheck", "success", HEALTHCHECK_PING_URL=PING,
                         HEALTHCHECK_PING_TIMEOUT="7", HEALTHCHECK_PING_RETRIES="2")
    assert "-m 7" in aufrufe[0] and "--retry 2" in aufrufe[0]


def test_ping_ohne_secret_nennt_den_naechsten_schritt(tmp_path):
    erg, aufrufe, summary = lauf(tmp_path, "ping-healthcheck", "success", HEALTHCHECK_PING_URL="")
    assert erg.returncode == 0 and aufrufe == []
    assert "HEALTHCHECK_PING_URL" in summary and "Secret" in summary


def test_gescheiterter_ping_laesst_den_lauf_weiterlaufen(tmp_path):
    erg, _, summary = lauf(tmp_path, "ping-healthcheck", "success", HEALTHCHECK_PING_URL=PING, FAKE_CURL_RC="22")
    assert erg.returncode == 0
    assert "nicht angekommen" in summary and "geheime-kennung" not in summary + erg.stdout + erg.stderr


@pytest.mark.parametrize("umgebung, name", [
    ({"HEALTHCHECK_PING_TIMEOUT": "0"}, "HEALTHCHECK_PING_TIMEOUT"),
    ({"HEALTHCHECK_PING_RETRIES": "99"}, "HEALTHCHECK_PING_RETRIES"),
])
def test_ping_meldet_ungueltige_einstellung(tmp_path, umgebung, name):
    erg, aufrufe, _ = lauf(tmp_path, "ping-healthcheck", "success", HEALTHCHECK_PING_URL=PING, **umgebung)
    assert erg.returncode == 2 and aufrufe == []
    assert name in erg.stderr


def test_gruen_schliesst_auch_issues_aelterer_versionen(tmp_path):
    issues = "".join(f"{n}\tHealthchecks {v}: Werkbank-Prüfung rot\n"
                     for n, v in ((4, "v5.0"), (5, "v5.0.1"), (7, "v5.0.3"), (9, "v5.1")))
    erg, aufrufe, _ = lauf(tmp_path, "meldung.sh", "gruen", HC_TAG="v5.0.3", FASSUNG="5.0.3-wb1.3.0",
                           LAUF_URL="https://example.invalid/lauf", FAKE_ISSUES=issues)
    assert erg.returncode == 0, erg.stderr
    geschlossen = sorted(a.split()[2] for a in aufrufe if a.startswith("issue close"))
    assert geschlossen == ["4", "5", "7"]


def test_gruen_ohne_offene_issues(tmp_path):
    erg, aufrufe, _ = lauf(tmp_path, "meldung.sh", "gruen", HC_TAG="v5.0.3", LAUF_URL="https://example.invalid/lauf")
    assert erg.returncode == 0
    assert not any(a.startswith("issue close") for a in aufrufe)
    assert "Kein offenes Issue" in erg.stdout
