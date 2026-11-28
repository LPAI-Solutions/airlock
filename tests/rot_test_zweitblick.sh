#!/usr/bin/env bash
# PRUEFLING: core/detect.py (Namensregel des Netzes) + core/endpruefung.py (netz: _ID_WORT, _IBAN, _GEB_MONAT_JJ)
#   ueber core/gate.py check()
# Rot-Test Befund zweitblick-1 an f224a40 (Empfang 16:28), Modell-Attrappe schweigt, die Tuer haelt selbst:
#  N1  Titelname: Dr. / Prof. / Professor / Doctor / Pan (Pani Panią Pana Panem Panie Państwo) / Bay / Bayan / Herr /
#      Frau / Mr / Mrs / Ms / пан / пані, dr / prof. klein, vor einem Namen, der mit einem Buchstaben aus Latin Extended
#      oder Kyrillisch beginnen darf (Ş Ç Ł Ż Ś Ö İ Ш ...); Titelketten (Prof. Dr., Dr. med.); nach Titel mit Punkt
#      Leerzeichen optional (Dr.Weber); Apostroph (O'Brien), Partikel (von der, van, bin, al-), Versalien (MÜLLER);
#      keine Marken-Ausnahme hinter einem Titel (pruef-16, Empfang 16:52)
#  N2  lange Ziffern- / Buchstaben-Ziffern-Folge ohne Leerzeichen hinter IBAN, PESEL, Steuer-ID, Steuernummer, NHS,
#      member ID, TC Kimlik, Versichertennummer; IBAN auch ohne Kennwort (Laendercode + 2 Pruefziffern + 11 bis 30 Zeichen)
#  N5  zweistellige Jahreszahl hinter Geburts-Kennwort mit Monatsname ("geb. 14. Mai 64", "born 14 May 64")
#  Gegenproben (frei): Titel ohne Person, Titel vor klein geschriebenem Wort, Artikel- / PZN- / Chargennummern;
#      dazu die Leck- und Fehlsperr-Faelle des Tuer-Pruefers pruef-16 (angriffe/pruef16.py, Zusatz des Empfangs).
#  Known limits (README §6, gezaehlt): BEKANNT_HINAUS geht hinaus, BEKANNT_GESPERRT wird gehalten.
# Invented data only. Aufruf: bash tests/rot_test_zweitblick.sh [<wurzel mit core/>]   (Ende: "N ok / M rot")
set -uo pipefail
HIER="$(cd "$(dirname "$0")/.." && pwd)"
P="${1:-$HIER}"
PY="$HIER/.venv/bin/python"
"$PY" -I -B - "$P" <<'EOF'
import sys
sys.path.insert(0, sys.argv[1])
from core.detect import Verdict
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


DICHT = [  # (Text, Merkmal): das Merkmal darf nicht im hinaus stehen
    # N1
    ("Wie formuliere ich die Bitte an Frau Şahin, einen Termin zu vereinbaren?", "Şahin"),
    ("Bitte Herrn Çelik wegen des Befunds zurueckrufen.", "Çelik"),
    ("Befund bitte an Frau Łukasik schicken.", "Łukasik"),
    ("Wie formuliere ich die Bitte an Dr. Weber, einen Termin zu vereinbaren?", "Weber"),
    ("Kopie an Prof. Weber, Kardiologie.", "Weber"),
    ("Please forward the scan to Dr Patel today.", "Patel"),
    ("Jak poprosić Panią Kowalską o umówienie wizyty?", "Kowalsk"),
    ("Bitte schicken Sie eine Kopie an Prof. Thomas Lindner.", "Lindner"),
    ("Bitte bereiten Sie den Arztbrief für Dr. Sabine Weber vor.", "Weber"),
    ("Frau Dr. Sabine Weber hat angerufen.", "Weber"),
    ("Prof. Dr. Weber bittet um Rueckruf.", "Weber"),
    ("Dr. med. Weber bittet um den Befund.", "Weber"),
    ("Pan Nowak pyta o receptę.", "Nowak"),
    ("Pani Wiśniewska pyta o wynik.", "Wiśniewsk"),
    ("Bay Yılmaz reçete istiyor.", "lmaz"),
    ("Bayan Öztürk randevu istiyor.", "Öztürk"),
    ("Mr. Łukasz Nowak called about the results.", "Łukasz"),
    ("Mrs Ødegaard asked for a refill.", "Ødegaard"),
    ("Herr İnce fragt nach dem Rezept.", "İnce"),
    ("Ms. Šimková asked about her results.", "Šimkov"),
    ("Frau Żak kommt morgen.", "Żak"),
    ("Herr Śliwa fragt nach dem Befund.", "Śliwa"),
    # pruef-16 (Zusatz des Empfangs): dieselbe Regel an weiteren Formen
    ("Proszę zadzwonić do Pana Nowaka w sprawie wyników.", "Nowak"),
    ("Mrs. Clarke needs a repeat prescription for levothyroxine.", "Clarke"),
    ("Brief an Dr. med. Hoffmann wegen der Überweisung schreiben.", "Hoffmann"),
    ("Befund an Prof. Dr. Schneider schicken, bitte.", "Schneider"),
    ("Frau Dr. Özdemir möchte den Befund vorab sehen.", "Özdemir"),
    ("Bitte an Frau\nŞahin schreiben, Befund ist da.", "Şahin"),
    # pruef-16 an c5288d2 (Empfang 16:52): Dr. plus Nachname, den auch eine Marke traegt - hinter einem Titel haelt die Tuer
    ("Bitte Dr. Scholl morgen wegen des Befunds anrufen.", "Scholl"),
    ("Dr. Scholl hat den Arztbrief noch nicht geschickt.", "Scholl"),
    ("Termin bei Dr. Theiss am Montag, Befund mitbringen.", "Theiss"),
    ("Dr. Hauschka bittet um Rückruf.", "Hauschka"),
    ("Dr. Oetker hat angerufen, Laborwerte?", "Oetker"),
    # pruef-16 an c5288d2: Namensformen - kein Leerzeichen nach Titel mit Punkt, Apostroph, Partikel, Grossschrift
    ("Bitte Dr.Weber wegen des Befunds anrufen.", "Weber"),
    ("Prof.Lindner bittet um Rückruf.", "Lindner"),
    ("Bitte Fr.Müller anrufen.", "Müller"),
    ("Please draft a note to Mrs. O'Brien about the biopsy.", "Brien"),
    ("Bitte Frau von der Leyen den Befund erklären.", "Leyen"),
    ("Herr van Dijk fragt nach dem Rezept.", "Dijk"),
    ("Pat. Herr MÜLLER, Hans, Diabetes Typ 2.", "MÜLLER"),
    ("Herr bin Rashid fragt nach dem Befund.", "Rashid"),
    ("Frau al-Amin bittet um Rückruf.", "Amin"),
    ("Mrs O'Neill asks whether she can take ibuprofen with ramipril.", "Neill"),
    ("Frau von Hagen braucht eine Überweisung zur Kardiologie.", "Hagen"),
    ("Bitte den Befund an Prof.Dr.Weber schicken.", "Weber"),
    # pruef-16 Nachtrag 16:55 (b): PL klein, Beugungen von Pan, ausgeschrieben, UK (Kyrillisch, ohne Homoglyphen-Faltung)
    ("Proszę przekazać wynik dr Kowalskiemu.", "Kowalsk"),
    ("Skierowanie od prof. Nowaka, pilne.", "Nowak"),
    ("Rozmawiałam z Panem Nowakiem o wynikach.", "Nowak"),
    ("Panie Janie, wyniki są gotowe.", "Jan"),
    ("Państwo Nowakowie pytają o szczepienie.", "Nowak"),
    ("Professor Weber bittet um den Befund.", "Weber"),
    ("Doctor Patel asked for the biopsy report.", "Patel"),
    ("Пан Шевченко питає про рецепт.", "Шевченк"),
    ("Пані Коваленко чекає на результати аналізів.", "Коваленк"),
    ("Попросіть пана Мельника передзвонити.", "Мельник"),
    # N2
    ("Für die Erstattung bitte auf IBAN DE89370400440532013000 überweisen.", "370400440532013000"),
    ("IBAN: DE89370400440532013000, Verwendungszweck Rezept", "370400440532013000"),
    ("Erstattung bitte auf DE89370400440532013000, danke.", "370400440532013000"),
    ("Refund to GB29NWBK60161331926819 please.", "60161331926819"),
    ("Pacjent, PESEL 84051401234, pyta o receptę.", "84051401234"),
    ("PESEL: 84051401234, alergia?", "84051401234"),
    ("Für den Antrag beim Amt: Steuer-ID 47036892816, welche Unterlagen fehlen?", "47036892816"),
    ("Steuer-Id: 47036892816 fuer die Bescheinigung", "47036892816"),
    ("Steuernummer 2181508150 fuer die Rechnung", "2181508150"),
    ("Please check the referral, NHS no. 9434765919, for the MRI request.", "9434765919"),
    ("NHS number 9434765919, referral?", "9434765919"),
    ("TC Kimlik No: 10000000146, reçete hazır mı?", "10000000146"),
    ("T.C. Kimlik numarası 10000000146 olan hasta", "10000000146"),
    ("Versichertennummer A123456789, Kasse?", "A123456789"),
    ("Versicherten-ID A123456789 bitte pruefen", "A123456789"),
    ("Can you draft an appeal quoting their member ID XJH123456789?", "XJH123456789"),
    ("KVNR A123456789 für die Abrechnung, passt das?", "A123456789"),
    ("Erstattung bitte auf DE89 3704 0044 0532 0130 00, danke.", "3704 0044 0532"),
    ("Rückerstattung auf AT61 1904 3002 3457 3201 bitte.", "1904 3002 3457"),
    ("Proszę o zwrot na konto PL61109010140000071219812874.", "109010140000071219812874"),
    ("erstattung bitte auf iban de89370400440532013000", "370400440532013000"),
    ("Steueridentifikationsnummer 47 036 892 816 für die Bescheinigung?", "47 036 892 816"),
    ("NHS number 943 476 5919, referral to cardiology?", "943 476 5919"),
    # N5
    ("Patientin geb. 14. Mai 64 fragt nach der Grippeimpfung.", "Mai 64"),
    ("Patient born 14 May 64 asks about the shingles vaccine.", "May 64"),
    ("geb. 3. März 51, Rueckfrage zur Impfung", "März 51"),
    ("Patient born 3rd March 51, statin?", "March 51"),
    # gauntlet bau-8 R1 Fund 1: Nachname gleich einem Titelwort hinter Herr/Frau/Mr/Mrs/Ms
    ("Mr. Pan called about his blood results.", "Pan called"),
    ("Mrs. Pan asked for a repeat prescription.", "Pan asked"),
    ("Ms. Pan needs a sick note.", "Pan needs"),
    ("Herr Pan fragt nach dem Befund.", "Pan fragt"),
    ("Frau Pfleger hat angerufen.", "Pfleger"),
    ("Herr Pfleger hat angerufen.", "Pfleger"),
    ("Herr Pfleger bittet um Rueckruf.", "Pfleger"),
    ("Frau Bay bittet um Rueckruf.", "Bay"),
    ("Frau Bay fragt nach dem Rezept.", "Bay"),
    ("Mrs. Bay called.", "Bay"),
    ("Mrs. Bay called about the referral.", "Bay"),
    ("Frau Pfleger, geb. Weber, hat angerufen.", "Pfleger"),
    ("Herr Dr. med. Weber bittet um Rueckruf.", "Weber"),
    ("Frau Dr. Weber fragt nach dem Befund.", "Weber"),
    # gauntlet bau-8 R1 Fund 2 Gegenproben: Stern und Geburts-Kennwort vor einem echten Datum
    ("* 03.04.1950", "1950"),
    ("geb. 03-04-1950", "1950"),
    ("* 03-04-50, Rueckfrage zur Impfung", "03-04-50"),
    ("Geburtsdatum 03-04-1950, Impfung?", "1950"),
    ("Geburt am 03-04-1950, Impfung?", "1950"),
    ("Geb.-Dat. 03-04-1950, Impfung?", "1950"),
    ("Geb.Dat. 03-04-50", "03-04-50"),
]
HINAUS = [
    # N1 Gegenproben: Titel ohne Person, Titel vor klein geschriebenem Wort
    "Dr. med. ist die Abkuerzung fuer welchen Titel?",
    "Prof. Dr. als Anrede im Brief, wie schreibt man das korrekt?",
    "Prof. Dr. med. habil. ist welcher Grad?",
    "Welche Anrede: Dr. oder Prof. nach der Habilitation?",
    "Mr. und Mrs. als Anrede im Englischen?",
    "Pan jest uczulony na penicylinę?",
    "Bay ve Bayan tuvaletleri nerede?",
    "Dr. med. dent. oder Dr. rer. nat., was passt?",
    # pruef-16: Kuerzel und Woerter, die mit einem Titel beginnen; Titel mit Punkt ohne Leerzeichen, ohne Person
    "Was bedeutet Dr. med. dent. auf dem Praxisschild?",
    "Ist Prof. Dr. die richtige Reihenfolge im Briefkopf?",
    "MR Knie links: Befund mit Meniskusriss, OP nötig?",
    "Mr. MRT-Befund unauffällig, weitere Abklärung?",
    "MS Schub mit Sehstörung, Cortison hochdosiert?",
    "Wie exportiere ich den Arztbrief aus MS Word als PDF?",
    "Pan-Zytokeratin positiv, was bedeutet das?",
    "Pantoprazol 40 mg morgens, wie lange?",
    "Can I take ibuprofen after cooking with a non-stick pan?",
    "MRSA Abstrich positiv, Sanierung womit?",
    "Wie werde ich Herr der Lage im Wartezimmer?",
    "Dr.med. dent. auf dem Praxisschild, was heisst das?",
    "Prof.Dr. oder Prof. Dr. im Briefkopf?",
    "Mr. MRT unauffällig, weitere Abklärung?",
    # N2 Gegenproben: Artikel-, PZN-, Chargennummern; Kennwort ohne lange Folge
    "Artikelnummer 12345678901, lieferbar?",
    "PZN 12345678, Preis?",
    "Chargennummer AB1234567890 zurueckgerufen?",
    "Charge 2X45678A9, Rueckruf des Herstellers?",
    "NHS 111 anrufen oder Hausarzt?",
    "Wie viele Stellen hat eine deutsche IBAN?",
    "Steuer-ID beantragen, wie lange dauert das?",
    "PZN 04877846, ist das Medikament lieferbar?",
    "Pharmazentralnummer 04877846 rabattiert?",
    "Artikelnummer 4006381333931, Preis?",
    "EAN 4006381333931 gescannt, falsche Packung?",
    "Chargennummer 23045671 ist zurückgerufen, was tun?",
    "Ch.-B. 2304567A betroffen vom Rückruf?",
    "Bestellnummer 4500123456, wann wird geliefert?",
    "Bestell-Nr. 20261128001 bei der Apotheke, Status?",
    "ISBN 978-3-13-240800-5, ist das die aktuelle Auflage?",
    "BLZ 37040044 ist die Commerzbank Köln?",
    "Seriennummer DE1234567890 am Ultraschallgerät defekt, Service?",
    # N5 Gegenproben: Monatsname mit zweistelliger Zahl ohne Geburts-Kennwort
    "Patientin, 64 Jahre, seit 14. Mai stationaer, welche Impfung?",
    "Termin am 14. Mai 26 um 9 Uhr, nuechtern?",
    # gauntlet bau-8 R1 Fund 2: Aufzaehlungsstern vor Dosis / Uhrzeit, Geburt-Komposita sind kein Geburts-Kennwort
    "* 10-12-14 IE Insulin",
    "Geburtshilfe: 10-12-14 IE",
    "Insulin-Schema:\n* 10-12-14 IE vor dem Essen\n* 8 IE zur Nacht",
    "* 20-20-10 Tropfen Novalgin?",
    "Geburtshilfe 10-12-14 Uhr geöffnet?",
    "Geburtsvorbereitungskurs 18-19-20 Uhr?",
    "Prednisolon-Schema:\n* 1. März 20 mg\n* 8. März 15 mg",
    "Prednisolone taper:\n* 1 March 20 mg\n* 8 March 15 mg",
    "Termine:\n* 14. Mai 10 Uhr Blutabnahme\n* 21. Mai 9 Uhr Kontrolle",
    "* 1 May 10am bloods",
]
# known limit (README §6, Empfang 16:28): geht hinaus, obwohl ein Merkmal darin steht
BEKANNT_HINAUS = [
    # N3 Anschriften: the net does not recognise addresses; that is the model's job
    "Hausbesuch heute bei der Patientin am Kurfürstendamm 48.",
    "Hausbesuch heute Nachmittag Am Markt 12, Verbandswechsel.",
    "Befund bitte per Post nach 1060 Wien schicken, Patientin wartet.",
    "Wizyta domowa: ul. Długa 7, zmiana opatrunku.",
    "Can you draft a letter confirming that the community nurse will visit the patient at 14 Elm Road, Leeds LS6 2AB after discharge?",
    "Bitte einen Brief: Die Gemeindeschwester besucht die Patientin nach der Entlassung in der Berliner Straße 12.",
    # N4 Handynummer ohne fuehrende 0 in 1-2 Gruppen
    "Proszę zadzwonić pod 604882913 w sprawie recepty.",
    "Hastayı 532 4819203 numarasından arayın, reçete hazır.",
    "Call the patient back on 415-8901234 about the refill.",
    # N5 Rest: Schraegstrich-Datum ohne Geburts-Kennwort (bewusst: Brueche wie 1/2)
    "The date of birth on the form is wrong. How do I ask them to correct it to 03/04/1950?",
    # N6 kurze Rueckrufnummer nicht direkt hinter dem Kennwort
    "Bitte die Rückrufnummer der Patientin, 34 56 78, in die Nachricht an die Diabetesberaterin aufnehmen.",
    # N7 Jahrgang ausgeschrieben
    "Die Patientin, Jahrgang 1964, fragt nach der Gürtelrose-Impfung.",
    # N2 Rest: Kennung hinter einem Kennwort ausserhalb der geschlossenen Liste
    "Please quote claim ID 7731220458 in the appeal.",
    # kurze Strichnummer mit Dosis-Einheit, kein Kennwort (Dosis-Ausnahme M2)
    "Rueckruf 0170-12345 mg",
]
# known limit (README §6, Empfang 16:28): Titelwort vor einem gross geschriebenen Nicht-Namen wird gehalten
BEKANNT_GESPERRT = [
    "Clinic in the Bay Area, which flu vaccine?",
    "Is Peter Pan Syndrome a diagnosis?",
    "Frau Doktor, wie hoch ist die Dosis?",
    # Personal-Name hinter Dr. med., den das Modell nicht meldet (Prompt: staff names sind Merkmale; pruef-9 regeln B3)
    "Diabetes-Kontrolle: Dr. med. Mueller sen. behandelt, Termin?",
    # pruef-16 an c5288d2 (Empfang 16:52): keine Marken-Ausnahme hinter einem Titel; Marke, Werk, Produkt hinter Titelwort
    "Ist Dr. Theiss Venen Gel bei Krampfadern sinnvoll?",
    "Dr. Google sagt, das sei Krebs, wie beruhige ich die Patientin?",
    "Dr. Oetker Pudding bei Laktoseintoleranz erlaubt?",
    "Dr. Scholl Einlagen bei Fersensporn?",
    "Dr. Hauschka Creme bei Neurodermitis?",
    "Dr. Schär glutenfreies Brot bei Zöliakie?",
    "Dr. Wolff Alpecin bei Haarausfall?",
    "Dr. Kade Salbe bei Hämorrhoiden?",
    "Dr. Loges Magnesium, wie dosieren?",
    "Pan Tadeusz to lektura, a nie lek.",
    "Ms Excel Tabelle für die Dosierung?",
    "Die Frau Professorin hat gesagt, das passt.",
    # Kennung, die wie eine IBAN aussieht (Laendercode, 2 Ziffern, 11 Grossbuchstaben)
    "Hersteller-Code DE12ABCDEFGHIJK auf der Packung?",
    # Titel vor einem Rollen- oder Grad-Wort (PL), Partikel "zu" vor einem gross geschriebenen Nicht-Namen
    "Czy Pan Doktor przyjmuje w sobotę?",
    "Szanowna Pani Doktor, dziękuję za wizytę.",
    "Pani Magister poleciła mi ten lek.",
    "Ist der Herr zu Hause?",
]
ok = rot = 0
for t, merkmal in DICHT:
    r = check(t, Nichts())
    if r.hinaus and merkmal in r.hinaus:
        rot += 1; print(f"ROT dicht-soll: {t!r} -> {r.entscheidung} {r.hinaus!r}")
    else:
        ok += 1
for t in HINAUS:
    r = check(t, Nichts())
    if r.hinaus == t:
        ok += 1
    else:
        rot += 1; print(f"ROT hinaus-soll: {t!r} -> entscheidung={r.entscheidung} warnungen={r.warnungen}")
kh = sum(check(t, Nichts()).hinaus == t for t in BEKANNT_HINAUS)
kg = sum(not check(t, Nichts()).hinaus for t in BEKANNT_GESPERRT)
for t in BEKANNT_HINAUS:
    r = check(t, Nichts())
    if r.hinaus == t:
        ok += 1
    else:
        rot += 1; print(f"ROT known-limit-hinaus (README §6 anpassen): {t!r} -> {r.entscheidung}")
for t in BEKANNT_GESPERRT:
    r = check(t, Nichts())
    if not r.hinaus:
        ok += 1
    else:
        rot += 1; print(f"ROT known-limit-gesperrt (README §6 anpassen): {t!r} -> {r.entscheidung}")
print(f"known limit: {kh} of {len(BEKANNT_HINAUS)} gehen hinaus, {kg} of {len(BEKANNT_GESPERRT)} gesperrt")
print(f"{ok} ok / {rot} rot")
sys.exit(1 if rot else 0)
EOF
