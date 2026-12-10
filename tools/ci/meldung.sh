#!/usr/bin/env bash
# Hält den Zustand der Werkbank-Prüfung in einem Issue fest.
#   tools/ci/meldung.sh rot    legt das Issue der Healthchecks-Version an oder ergänzt es
#   tools/ci/meldung.sh gruen  schließt die offenen Issues dieser und älterer Versionen
set -euo pipefail

ART="${1:?Aufruf: tools/ci/meldung.sh rot|gruen}"
HC_TAG="${HC_TAG:-unbekannt}"
LAUF_URL="${LAUF_URL:?LAUF_URL fehlt}"
LABEL="${WB_ISSUE_LABEL:-theme-rot}"
TITEL="Healthchecks ${HC_TAG}: Werkbank-Prüfung rot"

nummer="$(gh issue list --label "$LABEL" --state open --json number,title \
	--jq "map(select(.title == \"${TITEL}\")) | .[0].number // empty" 2>/dev/null || true)"

case "$ART" in
	rot)
		if [ -n "$nummer" ] && [ "${EREIGNIS:-}" = schedule ]; then
			echo "Issue #${nummer} ist schon offen; ein Lauf aus dem Zeitplan ergänzt es nicht erneut."
			exit 0
		fi
		koerper="$(mktemp)"
		{
			echo "Die Prüfung für Healthchecks ${HC_TAG} (Fassung ${FASSUNG:-unbekannt}) ist rot. Es wurde nichts veröffentlicht; docker-a1 behält die laufende Fassung."
			echo
			echo "Lauf: ${LAUF_URL}"
			echo
			if compgen -G "fehler/*.md" >/dev/null; then
				cat fehler/*.md
			else
				echo "Ein Auszug fehlt; die Ursache steht im Log des Laufs."
			fi
			echo
			echo "Nächster Schritt: das Theme in einer Sitzung anpassen und als Pull Request einbringen. Der nächste grüne Lauf veröffentlicht und schließt dieses Issue."
		} > "$koerper"
		gh label create "$LABEL" --color d61f7a --description "Werkbank-Prüfung rot" >/dev/null 2>&1 || true
		if [ -n "$nummer" ]; then
			gh issue comment "$nummer" --body-file "$koerper"
		else
			gh issue create --title "$TITEL" --label "$LABEL" --body-file "$koerper"
		fi
		;;
	gruen)
		offene="$(gh issue list --label "$LABEL" --state open --limit "${WB_ISSUE_LIMIT:-100}" --json number,title \
			--jq '.[] | "\(.number)\t\(.title)"')"
		geschlossen=0
		while IFS=$'\t' read -r offen titel; do
			[[ "$titel" =~ ^Healthchecks\ (v[0-9]+(\.[0-9]+)*):\ Werkbank-Prüfung\ rot$ ]] || continue
			version="${BASH_REMATCH[1]}"
			# Nur diese und ältere Versionen: Das Issue einer neueren Version bleibt offen.
			[ "$(printf '%s\n%s\n' "$version" "$HC_TAG" | sort -V | head -n 1)" = "$version" ] || continue
			gh issue close "$offen" --comment "Healthchecks ${HC_TAG} ist grün und veröffentlicht als ${FASSUNG:-unbekannt}: ${LAUF_URL}"
			geschlossen=$((geschlossen + 1))
		done <<< "$offene"
		if [ "$geschlossen" = 0 ]; then echo "Kein offenes Issue bis Healthchecks ${HC_TAG}."; fi
		;;
	*)
		echo "Unbekannte Art '${ART}'. Erlaubt sind rot und gruen." >&2
		exit 2
		;;
esac
