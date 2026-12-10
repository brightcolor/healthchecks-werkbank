# Änderungen

## @@VERSION@@ (10. Dezember 2026)

- CI: Der Zeitplan-Lauf meldet Start, Erfolg und Fehler an einen Check bei Healthchecks (`tools/ci/ping.sh`, Secret `WB_PING_URL`). So fällt auf, wenn er rot ist oder ausbleibt. Beim Handstart meldet die Option `ping`.
- CI: Wird eine neuere Healthchecks-Version grün veröffentlicht, schließt der Lauf auch die offenen `theme-rot`-Issues älterer Versionen (`WB_ISSUE_CLOSE_OLDER`).

## 1.2.0 (10. Dezember 2026)

- Healthchecks 5.0.3: Einladungs- und Übertragungsmail wieder auf Deutsch und im Hausdesign. Projektnamen laufen dort wie im Original durch `mangle_link`, damit Mailprogramme daraus keine Links machen.
- Katalog auf v5.0.3: Shell-Integration, Support-Adresse und der Knopf „Befehl bearbeiten…“.

## 1.1.2 (10. Dezember 2026)

- CI: Die Versionsnummer entsteht beim Merge eines Pull Requests nach `main` (`.github/workflows/release.yml`, `tools/ci/release-version`). Die Stufe steht als Label am Pull Request.
- CI: Pull Requests prüfen gegen die Healthchecks-Version aus `katalog.toml`. Veröffentlicht wird aus dem Lauf für das neue Tag und aus dem Zeitplan.

## 1.1.1 (6. Oktober 2026)

- Name der Instanz: Enthält `SITE_NAME` einen Namen aus `WB_MARKEN` (Vorgabe „bright color“), erscheint er in Leiste, Anmeldung und Doku so, wie er geschrieben ist. Das Tag `werkbank_name` setzt ihn dort in `<span class="bc-brand">`.
- Nur-Text-Mails lassen Platz für längere Namen und Adressen und bleiben bei 78 Zeichen je Zeile.
- Browserprüfung mit dem Namen „bright color | health“ wie auf hc.bcsrv.de; ein neuer Test meldet Markennamen in Versalien auf jeder Seite und in jeder Mail.
- CI: Actions mit Node 24 (checkout v7, setup-python v7, setup-node v7, upload-artifact v7, download-artifact v8, docker/login-action v4, docker/setup-buildx-action v4), alle Jobs auf `ubuntu-24.04`.
- CI: Hochladen und Tag-Setzen bei ghcr.io mit bis zu drei Versuchen (`tools/ci/wiederholen.sh`, `WB_VERSUCHE`, `WB_VERSUCH_PAUSE`); ghcr.io bricht gelegentlich mit „unknown blob“ ab.
- Einheitstests sammeln auch ohne Django: Die Django-Tests prüfen auf `django.core`.

## 1.1.0 (5. Oktober 2026)

- Oberfläche auf Deutsch: Seiten, Dialoge, Meldungen, Skripte, Integrationen und Alarme. Zustände heißen in Ordnung, verspätet und ausgefallen, Period heißt Intervall, Grace Time Kulanz. Die Doku bleibt englisch.
- Katalog in `werkbank/deutsch/` mit Einträgen für ganze Textstücke, Quelltext und ganze Vorlagen, Wörtertabellen für Zustände, Integrationsarten und Rollen sowie Korrekturen an Djangos Zeitangaben („vor 1 Tag, 5 Stunden“).
- Mails im Hausdesign: alle Mails im Layout mit Etikett, Titel und Vorschau, Hausampel, Knopf in Tinte; „Hallo,“ und „Viele Grüße“; Nur-Text-Fassungen mit Zeilen bis 78 Zeichen. Anschrift, Impressum und Datenschutz im Fuß über `WB_MAIL_ANSCHRIFT`, `WB_MAIL_IMPRESSUM_URL` und `WB_MAIL_DATENSCHUTZ_URL`.
- Neue Healthchecks-Versionen mit Texten, die der Katalog noch nicht kennt, gehen raus; ein Issue mit dem Label `uebersetzung` nennt die Stellen.
- CI: Vollständigkeit des Katalogs, jede Vorlage kompiliert, jede Mail im Browser, Abschnitt „Übersetzung“ im Bericht.
- Weitere Integrationen: Der Knopf wächst mit seiner Beschriftung.

## 1.0.0 (5. Oktober 2026)

- Werkbank für Healthchecks: Onyx-Leiste mit Projekten als Akkordeon, Kopfzeile mit Umschalter für Hell und Dunkel, Anmeldeseite mit Markenfläche.
- Farbableitung: Jede feste Farbe aus den Stylesheets von Healthchecks bekommt eine Werkbank-Rolle.
- CI folgt neuen Healthchecks-Versionen, prüft im Browser und veröffentlicht nach ghcr.io.
- Update-Skript für docker-a1 mit Sicherung der Datenbank und Rückweg.
- Einstellungen des Update-Skripts mit Grenzen und Prüfung (`--nur-pruefen`), darunter `CHECK_TIMEOUT`, `LOCK_FILE` und `FAILED_FILE`.
- Eine zurückgenommene Fassung lassen spätere Läufe aus; `--erneut` versucht sie noch einmal.
- Listen auf dem Handy zweizeilig, Kopfzeile dort mit der aktuellen Seite.
