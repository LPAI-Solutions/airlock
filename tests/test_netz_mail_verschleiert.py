# PRUEFLING: core/detect.py
"""Safety net: obfuscated e-mail addresses (Empfang 14:22). "anna.berg (at) beispiel (dot) de", "a.berg[at]web.de",
"aberg at gmx punkt net" went out under net only: the regex bar knew only the plain "@" form.
Now an at-word ((at) [at] {at} (ät) (@), spaced " at "/" ät ", spaced " @ ") between a mail-like local part and a
domain counts as e-mail, but only if the domain ends in a known top-level domain as its own word behind a dot
separator ("." "(dot)" "[dot]" " dot " " punkt " "(punkt)" "(.)"). Spaced " at " needs more: a dot, digit,
"_", "+" or "-" in the local part, or an obfuscated dot separator ("amazon.de" behind "at" is a shop, not a mail).
The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import RegexDetector
from core.endpruefung import netz
from core.gate import check


class Nichts:
    source = "fix"

    def check(self, text):
        from core.detect import Verdict
        return Verdict("frei", [], "", True, 0.0, "fix")


LECK = [  # (text, the address as the regex bar must report it)
    ("Bitte an anna.berg (at) beispiel (dot) de schreiben, Befund folgt.", "anna.berg (at) beispiel (dot) de"),
    ("Kontakt a.berg[at]web.de wegen Rezept.", "a.berg[at]web.de"),
    ("Erreichbar unter aberg at gmx punkt net, bitte Termin.", "aberg at gmx punkt net"),
    ("Mail jonas.kerl(ät)posteo(punkt)de, Laborwerte anbei?", "jonas.kerl(ät)posteo(punkt)de"),
    ("Please write to m.hollis [at] example [dot] co [dot] uk about the scan.", "m.hollis [at] example [dot] co [dot] uk"),
    ("Reach me: t_wren at mail dot example dot org for the results.", "t_wren at mail dot example dot org"),
    ("Send it to k.ostrow at uni-wien.ac.at please.", "k.ostrow at uni-wien.ac.at"),
    ("Antwort an lena{at}beispiel.ch, danke.", "lena{at}beispiel.ch"),
    ("Contact peter.lind (at) example (.) com today.", "peter.lind (at) example (.) com"),
    ("Mail an susi.p @ beispiel.de bitte.", "susi.p @ beispiel.de"),
    ("Schreib an olga97 at yandex Punkt ru.", "olga97 at yandex Punkt ru"),
    ("Mail von waltraud.test(at)example.org: Wann ist ihr Termin?", "waltraud.test(at)example.org"),
]


@pytest.mark.parametrize("text,adresse", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_verschleierte_mail_gemeldet_und_gehalten(text, adresse):
    gefunden = [(m["text"], m["art"]) for m in RegexDetector().check(text).merkmale]
    assert (adresse, "email") in gefunden, gefunden
    assert any("email" in w for w in netz(text)), netz(text)
    r = check(text, Nichts())
    assert not r.hinaus, r.hinaus


def test_regex_bar_schwaerzt_die_verschleierte_mail():
    text = "Bitte an anna.berg (at) beispiel (dot) de schreiben, Befund folgt."
    r = check(text, RegexDetector(), netz=False)
    assert r.entscheidung == "bereinigt", r.warnungen
    assert "anna.berg" not in r.hinaus and "beispiel" not in r.hinaus, r.hinaus


KOSTEN = [  # everyday "at", "dot", "Punkt": no e-mail, must stay free of the e-mail reason
    "We meet at noon, is that ok?",
    "Treffpunkt at the station, dann zur Praxis.",
    "Punkt 12 Uhr ist der Termin.",
    "She is at home today.",
    "The dot matrix printer is broken again.",
    "Ich bin at work punkt.",
    "Available at amazon.de and other shops.",
    "Look at heise.de for the article.",
    "Let's meet at 10 dot 30 in room B.",
    "He stays at home dot dot dot, said the nurse.",
    "I worked at a dot com startup before.",
    "Der Patient ist at risk, Punkt aus.",
    "Wir sehen uns at Berlin. De facto morgen.",
    "Point at the screen dot by dot.",
    "Look at the dot at the top of the page.",
    "Infos at www.beispiel.de abrufen.",
    "Arrive at 9.30 Uhr, dose at 2.5 mg.",
]


@pytest.mark.parametrize("text", KOSTEN, ids=[f"K{i}" for i in range(len(KOSTEN))])
def test_alltags_at_bleibt_frei(text):
    assert not any(m["art"] == "email" for m in RegexDetector().check(text).merkmale)
    assert not any("email" in w for w in netz(text)), netz(text)
