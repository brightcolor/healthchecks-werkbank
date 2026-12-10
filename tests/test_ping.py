"""tools/ci/ping.sh mit nachgebautem curl, dazu die Verdrahtung in build.yml."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
SKRIPT = WURZEL / "tools" / "ci" / "ping.sh"
WORKFLOW = WURZEL / ".github" / "workflows" / "build.yml"
BASH = os.environ.get("WB_BASH") or shutil.which("bash")
ADRESSE = "https://hc.example.invalid/ping/0000-geheim"
LAUF = "https://example.org/lauf/1"

# Wie curl bei einem Fehlschlag: Die Meldung nennt die Adresse, das Skript darf sie nicht weitergeben.
CURL = """#!/usr/bin/env bash
echo "ARGS $*" >> "$FAKE_CURL_LOG"
echo "STDIN $(cat)" >> "$FAKE_CURL_LOG"
if [ "${FAKE_CURL_CODE:-0}" != 0 ]; then echo "curl: Fehler bei $FAKE_ADRESSE" >&2; exit "$FAKE_CURL_CODE"; fi
"""


def posix(pfad: Path) -> str:
    text = pfad.as_posix()
    m = re.match(r"^([A-Za-z]):/(.*)$", text)
    return f"/{m.group(1).lower()}/{m.group(2)}" if (m and os.name == "nt") else text


@pytest.fixture
def lauf(tmp_path):
    if BASH is None:
        pytest.skip("bash fehlt; WB_BASH auf den Pfad von bash setzen")

    def ausfuehren(art="start", **umgebung):
        bin_ = tmp_path / "bin"
        bin_.mkdir(exist_ok=True)
        curl = bin_ / "curl"
        curl.write_text(CURL, encoding="utf-8", newline="\n")
        curl.chmod(0o755)
        log, summary = tmp_path / "curl.log", tmp_path / "summary.md"
        log.write_text("", encoding="utf-8")
        summary.write_text("", encoding="utf-8")
        basis = {k: v for k, v in os.environ.items() if not k.startswith("WB_PING")}
        env = dict(basis, PATH=str(bin_) + os.pathsep + os.environ.get("PATH", ""),
                   EREIGNIS="schedule", WB_PING_URL=ADRESSE, LAUF_URL=LAUF, JOB_RESULTS="success success",
                   FAKE_CURL_LOG=posix(log), FAKE_ADRESSE=ADRESSE, GITHUB_STEP_SUMMARY=posix(summary))
        env.update(umgebung)
        erg = subprocess.run([BASH, posix(SKRIPT), art], env=env, capture_output=True, text=True, encoding="utf-8")
        return erg, log.read_text(encoding="utf-8"), summary.read_text(encoding="utf-8")

    return ausfuehren


def ziele(log: str) -> list[str]:
    return re.findall(r'^STDIN url = "(.*)"$', log, re.M)


def test_start_meldet_an_die_start_adresse(lauf):
    erg, log, _ = lauf("start")
    assert erg.returncode == 0, erg.stderr
    assert ziele(log) == [ADRESSE + "/start"]


@pytest.mark.parametrize("ergebnisse", ["success success success skipped", "success skipped skipped skipped"])
def test_erfolg(lauf, ergebnisse):
    erg, log, _ = lauf("result", JOB_RESULTS=ergebnisse)
    assert erg.returncode == 0, erg.stderr
    assert ziele(log) == [ADRESSE]


@pytest.mark.parametrize("ergebnisse", ["success failure skipped success", "success cancelled skipped skipped"])
def test_fehler(lauf, ergebnisse):
    erg, log, _ = lauf("result", JOB_RESULTS=ergebnisse)
    assert erg.returncode == 0, erg.stderr
    assert ziele(log) == [ADRESSE + "/fail"]
    assert LAUF in log


def test_ergebnis_ohne_job_ergebnisse_ist_ein_fehler(lauf):
    erg, log, _ = lauf("result", JOB_RESULTS="")
    assert erg.returncode == 2
    assert ziele(log) == []
    assert "JOB_RESULTS" in erg.stdout


@pytest.mark.parametrize("art", ["start", "result"])
@pytest.mark.parametrize("code", ["0", "22"])
def test_adresse_erscheint_nirgends(lauf, art, code):
    erg, log, summary = lauf(art, FAKE_CURL_CODE=code)
    sichtbar = erg.stdout + erg.stderr + summary + "".join(z for z in log.splitlines() if z.startswith("ARGS"))
    assert "geheim" not in sichtbar


def test_nicht_zugestellt_laesst_den_lauf_gruen(lauf):
    erg, _, _ = lauf("result", FAKE_CURL_CODE="28")
    assert erg.returncode == 0
    assert "::warning::" in erg.stdout and "curl-Rückgabe 28" in erg.stdout


def test_ohne_secret_steht_der_naechste_schritt_in_der_zusammenfassung(lauf):
    erg, log, summary = lauf("result", WB_PING_URL="")
    assert erg.returncode == 0, erg.stderr
    assert log == ""
    assert "WB_PING_URL" in summary and "gh secret set WB_PING_URL" in summary


def test_ohne_secret_bleibt_der_start_ohne_eintrag(lauf):
    erg, log, summary = lauf("start", WB_PING_URL="")
    assert erg.returncode == 0
    assert (log, summary) == ("", "")


@pytest.mark.parametrize("ereignis", ["pull_request", "workflow_dispatch"])
def test_andere_ereignisse_melden_nicht(lauf, ereignis):
    erg, log, summary = lauf("result", EREIGNIS=ereignis, WB_PING_URL="")
    assert erg.returncode == 0
    assert (log, summary) == ("", "")


def test_handstart_meldet_auf_wunsch(lauf):
    _, log, _ = lauf("result", EREIGNIS="workflow_dispatch", WB_PING_NOW="true")
    assert ziele(log) == [ADRESSE]


@pytest.mark.parametrize("liste", ["schedule workflow_dispatch", "schedule,workflow_dispatch"])
def test_ereignisse_sind_einstellbar(lauf, liste):
    _, log, _ = lauf("result", EREIGNIS="workflow_dispatch", WB_PING_EVENTS=liste)
    assert ziele(log) == [ADRESSE]


def test_zeitplan_laesst_sich_abschalten(lauf):
    _, log, _ = lauf("result", WB_PING_EVENTS="workflow_dispatch")
    assert log == ""


@pytest.mark.parametrize("adresse", [ADRESSE + "/", ADRESSE + "\r\n", "  " + ADRESSE + "\n"])
def test_adresse_wird_gesaeubert(lauf, adresse):
    _, log, _ = lauf("start", WB_PING_URL=adresse)
    assert ziele(log) == [ADRESSE + "/start"]


def test_frist_und_versuche(lauf):
    _, log, _ = lauf("start", WB_PING_TIMEOUT_SECONDS="7", WB_PING_ATTEMPTS="5")
    argumente = log.splitlines()[0]
    assert "--max-time 7" in argumente and "--retry 4" in argumente


def test_vorgaben_fuer_frist_und_versuche(lauf):
    _, log, _ = lauf("start")
    argumente = log.splitlines()[0]
    assert "--max-time 10" in argumente and "--retry 2" in argumente


@pytest.mark.parametrize("name, wert", [
    ("WB_PING_TIMEOUT_SECONDS", "0"), ("WB_PING_TIMEOUT_SECONDS", "61"), ("WB_PING_ATTEMPTS", "11"),
    ("WB_PING_ATTEMPTS", "drei"),
])
def test_ungueltige_einstellung(lauf, name, wert):
    erg, log, _ = lauf("start", **{name: wert})
    assert erg.returncode == 2
    assert log == ""
    assert f"{name} ist '{wert}'. Erlaubt ist eine ganze Zahl" in erg.stdout


def test_ungueltige_adresse(lauf):
    erg, log, _ = lauf("start", WB_PING_URL="geheim ohne schema")
    assert erg.returncode == 2
    assert log == ""
    assert "WB_PING_URL" in erg.stdout and "geheim" not in erg.stdout + erg.stderr


def test_unbekannte_art_nennt_den_aufruf(lauf):
    erg, _, _ = lauf("ende")
    assert erg.returncode == 2
    assert "Aufruf: tools/ci/ping.sh start|result" in erg.stderr


def test_abschluss_wartet_auf_jeden_job():
    """Ein neuer Job ohne Eintrag in needs ginge als Erfolg durch, auch wenn er scheitert."""
    jobs_teil = WORKFLOW.read_text(encoding="utf-8").split("\njobs:\n", 1)[1]
    jobs = re.findall(r"^  ([\w-]+):\s*$", jobs_teil, re.M)
    assert "monitoring" in jobs
    block = re.split(r"^  monitoring:\s*$", jobs_teil, flags=re.M)[1]
    needs = re.search(r"^    needs: \[(.*)\]$", block, re.M).group(1)
    assert sorted(n.strip() for n in needs.split(",")) == sorted(j for j in jobs if j != "monitoring")
