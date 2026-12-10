#!/usr/bin/env bash
# Meldet den Zeitplan-Lauf an einen Check bei Healthchecks. So fällt auf, wenn er rot ist oder
# gar nicht mehr läuft.
#   tools/ci/ping.sh start    der Lauf beginnt
#   tools/ci/ping.sh result   Ausgang des Laufs aus JOB_RESULTS: Erfolg oder Fehler
# Umgebung:
#   WB_PING_URL              Ping-Adresse des Checks (Repository-Secret). Leer: es wird nichts gemeldet.
#   EREIGNIS                 Ereignis des Laufs
#   WB_PING_EVENTS           Ereignisse, die melden, durch Leerzeichen oder Komma getrennt (Vorgabe schedule)
#   WB_PING_NOW              true: dieser Lauf meldet unabhängig vom Ereignis
#   WB_PING_TIMEOUT_SECONDS  Frist je Versuch, 1 bis 60 (Vorgabe 10)
#   WB_PING_ATTEMPTS         Versuche, 1 bis 10 (Vorgabe 3)
#   JOB_RESULTS              Ergebnisse der Jobs (nur result), LAUF_URL, GITHUB_STEP_SUMMARY
# Eine nicht zugestellte Meldung lässt den Lauf grün; der Check bemerkt ihr Fehlen selbst.
set -euo pipefail

art="${1:-}"
case "$art" in
	start | result) ;;
	*)
		echo "Aufruf: tools/ci/ping.sh start|result" >&2
		exit 2
		;;
esac

read -r -a ereignisse <<< "$(tr ',' ' ' <<< "${WB_PING_EVENTS:-schedule}")"
if [ "${WB_PING_NOW:-}" != true ] && [[ " ${ereignisse[*]} " != *" ${EREIGNIS:-} "* ]]; then
	echo "Läufe mit dem Ereignis '${EREIGNIS:-}' melden nicht an den Check."
	exit 0
fi

url="$(printf '%s' "${WB_PING_URL:-}" | tr -d '[:space:]')"
url="${url%/}"
if [ -z "$url" ]; then
	echo "::warning::Die Zeitplan-Überwachung ist aus: Das Secret WB_PING_URL fehlt. Der nächste Schritt steht in der Zusammenfassung."
	if [ "$art" = result ]; then
		{
			echo "### Zeitplan-Überwachung ist aus"
			echo
			echo "Das Repository-Secret \`WB_PING_URL\` fehlt, deshalb merkt niemand, wenn der Zeitplan-Lauf rot ist oder ausbleibt."
			echo
			echo "Nächster Schritt: in Healthchecks einen Check anlegen und seine Ping-Adresse speichern (sie wird dabei abgefragt):"
			echo
			echo '```'
			echo "gh secret set WB_PING_URL --repo ${GITHUB_REPOSITORY:-<owner/repo>}"
			echo '```'
		} >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
	fi
	exit 0
fi
# Die Meldung nennt den Wert absichtlich nicht: Er ist ein Zugang.
if ! [[ "$url" =~ ^https?://[^\"\\]+$ ]]; then
	echo "::error::WB_PING_URL ist keine Ping-Adresse. Das Secret mit der Adresse des Checks neu setzen; sie beginnt mit https://."
	exit 2
fi

zahl() {
	local name="$1" wert="$2" min="$3" max="$4"
	if ! [[ "$wert" =~ ^[0-9]+$ ]] || [ "$wert" -lt "$min" ] || [ "$wert" -gt "$max" ]; then
		echo "::error::$name ist '$wert'. Erlaubt ist eine ganze Zahl von $min bis $max; die Repository-Variable korrigieren."
		exit 2
	fi
}
frist="${WB_PING_TIMEOUT_SECONDS:-10}"
versuche="${WB_PING_ATTEMPTS:-3}"
zahl WB_PING_TIMEOUT_SECONDS "$frist" 1 60
zahl WB_PING_ATTEMPTS "$versuche" 1 10

koerper=()
if [ "$art" = start ]; then
	ziel="$url/start"
	meldung="Start"
else
	if [ -z "${JOB_RESULTS:-}" ]; then
		echo "::error::JOB_RESULTS ist leer. Der Aufruf in build.yml muss die Ergebnisse der Jobs übergeben."
		exit 2
	fi
	if [[ " $JOB_RESULTS " == *" failure "* || " $JOB_RESULTS " == *" cancelled "* ]]; then
		ziel="$url/fail"
		meldung="Fehler"
		koerper=(--data-raw "Der Lauf ist gescheitert oder wurde abgebrochen: ${LAUF_URL:-}")
	else
		ziel="$url"
		meldung="Erfolg"
		koerper=(--data-raw "Der Lauf ist grün: ${LAUF_URL:-}")
	fi
fi

# Die Adresse geht über die Standardeingabe an curl und erscheint so in keiner Prozessliste. Die
# Meldungen von curl bleiben weg, weil sie die Adresse nennen können.
code=0
printf 'url = "%s"\n' "$ziel" | curl -fsS -o /dev/null --max-time "$frist" --retry "$((versuche - 1))" \
	"${koerper[@]}" -K - 2>/dev/null || code=$?
if [ "$code" -ne 0 ]; then
	echo "::warning::Die Meldung '$meldung' hat den Check nicht erreicht (curl-Rückgabe $code). Erreichbarkeit von Healthchecks und das Secret WB_PING_URL prüfen."
	exit 0
fi
echo "An den Check gemeldet: $meldung."
