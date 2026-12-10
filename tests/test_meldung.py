"""tools/ci/meldung.sh mit nachgebautem gh."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parent.parent
SKRIPT = WURZEL / "tools" / "ci" / "meldung.sh"
BASH = os.environ.get("WB_BASH") or shutil.which("bash")

GH = """#!/usr/bin/env bash
echo "$*" >> "$FAKE_GH_LOG"
case "$*" in
  "issue list"*"@tsv"*) printf '%b' "${FAKE_OFFEN:-}" ;;
  "issue list"*) echo "${FAKE_NUMMER:-}" ;;
esac
"""


def posix(pfad: Path) -> str:
    text = pfad.as_posix()
    m = re.match(r"^([A-Za-z]):/(.*)$", text)
    return f"/{m.group(1).lower()}/{m.group(2)}" if (m and os.name == "nt") else text


def offen(*issues) -> str:
    """Zeilen wie von gh mit @tsv; bash setzt \\t und \\n mit printf %b ein."""
    return "".join(f"{nummer}\\tHealthchecks {version}: Werkbank-Prüfung rot\\n" for nummer, version in issues)


@pytest.fixture
def lauf(tmp_path):
    if BASH is None:
        pytest.skip("bash fehlt; WB_BASH auf den Pfad von bash setzen")

    def ausfuehren(art="gruen", **umgebung):
        bin_ = tmp_path / "bin"
        bin_.mkdir(exist_ok=True)
        gh = bin_ / "gh"
        gh.write_text(GH, encoding="utf-8", newline="\n")
        gh.chmod(0o755)
        log = tmp_path / "gh.log"
        log.write_text("", encoding="utf-8")
        basis = {k: v for k, v in os.environ.items() if k != "GH_TOKEN" and not k.startswith("WB_ISSUE")}
        env = dict(basis, PATH=str(bin_) + os.pathsep + os.environ.get("PATH", ""), HC_TAG="v5.0.3",
                   FASSUNG="5.0.3-wb1.3.0", LAUF_URL="https://example.org/lauf/1", FAKE_GH_LOG=posix(log))
        env.update(umgebung)
        erg = subprocess.run([BASH, posix(SKRIPT), art], cwd=tmp_path, env=env,
                             capture_output=True, text=True, encoding="utf-8")
        return erg, log.read_text(encoding="utf-8").splitlines()

    return ausfuehren


def geschlossen(aufrufe) -> list[str]:
    return [a.split()[2] for a in aufrufe if a.startswith("issue close")]


def test_gruen_schliesst_das_issue_der_version(lauf):
    erg, aufrufe = lauf(FAKE_NUMMER="7")
    assert erg.returncode == 0, erg.stderr
    assert geschlossen(aufrufe) == ["7"]


def test_gruen_schliesst_issues_aelterer_versionen(lauf):
    erg, aufrufe = lauf(FAKE_OFFEN=offen((6, "v5.0.2"), (5, "v5.0.1"), (4, "v5.0")))
    assert erg.returncode == 0, erg.stderr
    assert geschlossen(aufrufe) == ["6", "5", "4"]
    kommentar = next(a for a in aufrufe if a.startswith("issue close 6"))
    assert "v5.0.3" in kommentar and "5.0.3-wb1.3.0" in kommentar and "https://example.org/lauf/1" in kommentar


def test_issues_neuerer_versionen_bleiben(lauf):
    _, aufrufe = lauf(FAKE_OFFEN=offen((9, "v5.1"), (8, "v6.0"), (4, "v5.0")))
    assert geschlossen(aufrufe) == ["4"]


@pytest.mark.parametrize("aktuell, alt, neuer", [("v5.0.10", "v5.0.9", "v5.0.11"), ("v10.0", "v9.4", "v10.0.1")])
def test_versionen_werden_nach_zahlen_verglichen(lauf, aktuell, alt, neuer):
    _, aufrufe = lauf(HC_TAG=aktuell, FAKE_OFFEN=offen((1, alt), (2, neuer)))
    assert geschlossen(aufrufe) == ["1"]


def test_issue_der_eigenen_version_wird_nur_einmal_geschlossen(lauf):
    _, aufrufe = lauf(FAKE_NUMMER="7", FAKE_OFFEN=offen((7, "v5.0.3"), (4, "v5.0")))
    assert geschlossen(aufrufe) == ["7", "4"]


def test_fremde_titel_bleiben(lauf):
    _, aufrufe = lauf(FAKE_OFFEN="3\\tAnmeldung kaputt\\n2\\tHealthchecks v5.0: Frage zum Design\\n")
    assert geschlossen(aufrufe) == []


def test_unbekannte_version_schliesst_nichts_aelteres(lauf):
    _, aufrufe = lauf(HC_TAG="unbekannt", FAKE_OFFEN=offen((4, "v5.0")))
    assert geschlossen(aufrufe) == []


def test_aeltere_lassen_sich_offen_halten(lauf):
    _, aufrufe = lauf(WB_ISSUE_CLOSE_OLDER="false", FAKE_NUMMER="7", FAKE_OFFEN=offen((4, "v5.0")))
    assert geschlossen(aufrufe) == ["7"]


def test_ungueltige_einstellung(lauf):
    erg, aufrufe = lauf(WB_ISSUE_CLOSE_OLDER="ja")
    assert erg.returncode == 2
    assert "WB_ISSUE_CLOSE_OLDER ist 'ja'. Erlaubt sind true und false" in erg.stderr
    assert geschlossen(aufrufe) == []


def test_rot_schliesst_nichts(lauf):
    erg, aufrufe = lauf("rot", FAKE_OFFEN=offen((4, "v5.0")))
    assert erg.returncode == 0, erg.stderr
    assert geschlossen(aufrufe) == []
    assert any(a.startswith("issue create") for a in aufrufe)
