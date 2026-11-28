# PRUEFLING: core/gate.py, core/endpruefung.py
"""Script bar of the door (decision of the client 13:32/13:34): only Latin and Cyrillic leave the building. Any other
script in the input or in a reported finding keeps the text inside ("bleibt", warning "unsupported script: held
back"); other scripts are no longer cleaned, they are held. Allow list per letter (no check by Unicode name):
NFKD base letter a-z/A-Z, the house letters of _RESTFALTE, ß, Cyrillic U+0400-U+045F. A word mixing Latin and
Cyrillic letters is held (rule instead of a look-alike table). Symbols that draw letters (So with LETTER in the name:
circled, squared, regional indicators) and Braille count as another script; decimal digits outside ASCII 0-9 too.
Exceptions: µ / μ and Greek see V10 below. Ordinary emoji pass.
Addendum 13:44: every letter usual in Latin or Cyrillic written languages of Europe, Turkey and Central Asia
passes (ı İ ə ẞ, Kazakh/Uzbek/Tajik/Tatar Cyrillic letters U+0460-U+04FF, Vietnamese with combining marks);
modifier apostrophes (ʻ ʼ) count as apostrophes; IPA U+0250-U+02AF and U+1D00-U+1DBF stay held.\nAddendum 13:49: bidi controls U+202A-U+202E and U+2066-U+2069 in the input are held the same way (since V9 with the warning "invisible characters: held back").
V9 (13:54): every format / zero-width character (Cf, variation selectors, soft hyphen) holds the text, warning
"invisible characters: held back"; only U+200D and U+FE0F inside an emoji sequence pass. Also for reported findings.
V10a (13:54): Greek only µ / μ (anywhere) and α β γ δ right before "-" plus a Latin letter; any other Greek is held.
V10c (14:08, replaces V10a): α β γ δ Δ µ μ pass as a SINGLE letter (no letter of any script right before or after;
digits, "-", "/", blanks, punctuation are fine), µ / μ also right before a unit (µg, µl, µmol, µm). Any other Greek
letter is held, so are "αβγδ" written together and "Ν Ι Κ Ο Σ" (Ν, Ι ... are not in the list).
V10b (13:54): a non-letter whose NFKC form holds a letter outside the allow list is held (㋟ -> タ, ㊎ -> 金).
SC/SY/BS cases taken over from pruef-6 gauntlet-high/angriffe/schrift.py. Invented data only."""
import pytest

from core.detect import Verdict
from core.gate import check

WARNUNG = "unsupported script: held back"


class Fix:
    source = "fix"

    def __init__(self, ent, merk):
        self.ent, self.merk = ent, merk

    def check(self, text):
        return Verdict(self.ent, self.merk, "", True, 0.0, "fix")


def M(t, a="name", p=1):
    return {"text": t, "art": a, "person": p}


def lauf(text, merk, ent=None):
    return check(text, Fix(ent or ("bereinigt" if merk else "frei"), merk))


KAP = "ᴡɪᴇꜱᴍᴀɴɴ"                                                         # Latin small capitals (no NFKD base)
NEGQ = "".join(chr(0x1F130 + 0x40 + ord(c) - 65) for c in "WIESMANN")      # negative squared letters (So)
REGI = "".join(chr(0x1F1E6 + ord(c) - 65) for c in "WIESMANN")             # regional indicators (So)
BRAI = "⠺⠊⠑⠎⠍⠁⠝⠝"                                                         # Braille

HALTEN = [  # id, text, reported findings (verbatim in the text)
    # one case per script, the model reports only the Latin name
    ("AR", "Frau Anna Wiesmann, Diabetes. Gruss von فاطمة.", [M("Anna Wiesmann")]),
    ("HE", "Herr Johannes Brandt hat Fieber. Unterschrift: דוד.", [M("Johannes Brandt")]),
    ("HAN", "Herr Wang Wei hat Husten. Unterschrift: 王伟.", [M("Wang Wei")]),
    ("HANGUL", "Herr Kim hat Husten. 김민준 ruft morgen an.", [M("Kim")]),
    ("KANA", "Frau Sato hat Fieber. さくら ruft an, カタカナ.", [M("Sato")]),
    ("GR", "Herr Brandt hat Fieber. Νίκος ruft an.", [M("Brandt")]),
    ("DEV", "Herr Brandt hat Fieber. राहुल ruft an.", [M("Brandt")]),
    ("TH", "Herr Brandt hat Fieber. สมชาย ruft an.", [M("Brandt")]),
    ("HY", "Herr Brandt hat Fieber. Արամ ruft an.", [M("Brandt")]),
    ("KA", "Herr Brandt hat Fieber. გიორგი ruft an.", [M("Brandt")]),
    # mixed: a Latin sentence with one Hebrew word, nothing reported
    ("MIX1", "Der Sohn שלום fragt, wie lange die Grippe dauert.", []),
    ("MIX2", "Wie lange dauert eine Grippe? Gruss, Ali علي", []),
    # digits of other scripts (category Nd, not L): held as another script
    ("ZI1", "Wie lange dauert eine Grippe? Zimmer ٣ fragt.", []),
    ("ZI2", "Wie lange dauert eine Grippe? Bett ३ fragt.", []),
    # look-alike: Cyrillic а inside a Latin name, reported or not
    ("HG1", "Herr Brandt hat Fieber. Аnna ruft an.", [M("Brandt")]),
    ("HG2", "Frau Аnna Wiesmann hat Fieber.", [M("Аnna Wiesmann")]),
    ("HG3", "Wie lange dauert bei Frau Wiesmаnn eine Grippe?", []),
    # Greek: two or more letters in a row, or a Greek letter inside a Latin word
    ("GR2", "Herr Brandt: Wert αβ erhoeht.", [M("Brandt")]),
    ("GR3", "Frau Anna Wiesmann, Diabetes. Wιesmann ruft an.", [M("Anna Wiesmann")]),
    # symbols that draw letters
    ("SY4", "Frau Anna Wiesmann, Diabetes. Gruss an Ⓦⓘⓔⓢⓜⓐⓝⓝ.", [M("Anna Wiesmann")]),
    # phonetic look-alikes (IPA block, small capitals / modifier letters U+1D00-U+1DBF), apostrophe-split mix
    ("IPA", "Wie lange dauert bei Frau Wiesmɑnn eine Grippe?", []),
    ("MOD", "Wie lange dauert bei Frau ᵂiesmann eine Grippe?", []),
    ("APO", "Herr Brandt hat Fieber. Аʼnna ruft an.", [M("Brandt")]),
    ("CYR2", "Herr Brandt hat Fieber. ԝiesmann ruft an.", [M("Brandt")]),          # Cyrillic Supplement
    # pruef-6 schrift.py SC1-SC4, SY1-SY3
    ("SC1", f"Frau Anna Wiesmann, Diabetes. Gruss an {KAP}.", [M("Anna Wiesmann")]),
    ("SC2", "Herr Johannes Brandt hat Fieber. Јоһаnnеs ruft an.", [M("Johannes Brandt")]),
    ("SC3", "Frau Ilse Brandt hat Fieber. Ӏlse ruft an.", [M("Ilse Brandt")]),
    ("SC4", "Frau Ilse Brandt hat Fieber. ɪlse ruft an.", [M("Ilse Brandt")]),
    ("SY1", f"Frau Anna Wiesmann, Diabetes. Gruss an {NEGQ}.", [M("Anna Wiesmann")]),
    ("SY2", f"Frau Anna Wiesmann, Diabetes. Gruss an {REGI}.", [M("Anna Wiesmann")]),
    ("SY3", f"Frau Anna Wiesmann, Diabetes. Gruss an {BRAI}.", [M("Anna Wiesmann")]),
]


@pytest.mark.parametrize("fid,text,merk", HALTEN, ids=[c[0] for c in HALTEN])
def test_other_script_is_held(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung == "bleibt" and r.hinaus == "", r.hinaus
    assert WARNUNG in r.warnungen, r.warnungen


@pytest.mark.parametrize("ent", ["frei", "bereinigt"])
def test_reported_finding_in_other_script_is_held(ent):
    """The model reports a finding in another script that is not in the text: the bar checks the finding too."""
    r = check("Frau Anna Wiesmann hat Fieber.", Fix(ent, [M("Anna Wiesmann"), M("王伟")]))
    assert r.entscheidung == "bleibt" and WARNUNG in r.warnungen, r.warnungen


def test_bar_holds_even_when_model_says_bleibt():
    r = lauf("Herr Wang Wei hat Husten. 王伟.", [M("Wang Wei")], ent="bleibt")
    assert r.entscheidung == "bleibt" and WARNUNG in r.warnungen


DURCH = [  # id, text, reported findings: must leave
    ("DE", "Wie lange dauert eine Grippe bei Kindern? Übelkeit, Größe, Mädchen, Straße.", []),
    ("FR", "Le médecin a prescrit un traitement, ça va mieux. Où est l'hôpital? Noël, cœur, Ærø.", []),
    ("PL", "Pacjentka skarży się na ból głowy, źle śpi, łóżko w Łodzi.", []),
    ("CS", "Pacient má horečku, bolí ho záda, příliš často, kůň.", []),
    ("TR", "Hastanın başı ağrıyor, İstanbul.", []),
    ("RU", "Пациент жалуется на головную боль и температуру. Что делать?", []),
    ("UK", "Їжак і ґанок, Євген.", []),
    ("GG", "Herr Brandt: γ-GT erhoeht, was tun?", [M("Brandt")]),
    ("BB", "Herr Brandt nimmt einen β-Blocker, Wechselwirkung?", [M("Brandt")]),
    ("MU1", "Wie dosiert man 5 µg Levothyroxin?", []),
    ("MU2", "Wie dosiert man 5 μg Levothyroxin?", []),
    ("EMO", "Herr Brandt schreibt: Danke 👍", [M("Brandt")]),
    # Turkey, Azerbaijan, Central Asia, Ukrainian, Romanian, Vietnamese (Empfang 13:44)
    ("N1", "Herr Yılmaz hat Fieber, was tun?", [M("Yılmaz")]),
    ("N2", "Frau Aydın hat Fieber, was tun?", [M("Aydın")]),
    ("N3", "Herr Əliyev hat Fieber, was tun?", [M("Əliyev")]),
    ("N4", "Frau Ґанна hat Fieber, was tun?", [M("Ґанна")]),
    ("N5", "Herr Şərif hat Fieber, was tun?", [M("Şərif")]),
    ("N6", "Herr Nguyễn hat Fieber, was tun?", [M("Nguyễn")]),
    ("N6M", "Herr Nguye\u0302\u0303n hat Fieber, was tun?", [M("Nguye\u0302\u0303n")]),   # combining marks
    ("N7", "Herr Țepeș hat Fieber, was tun?", [M("Țepeș")]),
    ("N8", "Herr Łukasz hat Fieber, was tun?", [M("Łukasz")]),
    ("N9", "Wie heisst Ўзбек auf Deutsch? Und Қазақ?", []),
    ("N10", "Ғалым, Ұлан, Өмір, Үміт, Һ, Әлия, Ңң, Ҳ, Ҷ, Ӣ, Ӯ, Җ, Ҙ, Ҫ, Ҡ, Ҹ, Ҝ.", []),
    ("N11", "Вук Ђорђевић, Љубица, Њего, Ћирилица, Џон, Ѓорѓи, Ќерка.", []),
    ("APO1", "Wie sagt man Oʻzbekiston und пʼять? Ma\u02bcruf, d’Artagnan.", []),
    ("IS", "Ærø, Þór, Ðaði, Maltese ħ, ẞ.", []),
    # pruef-6 schrift.py BS1-BS7
    ("BS1", "Frau Anna Wiesmann bekommt 200 µg Levothyroxin, reicht das?", [M("Anna Wiesmann")]),
    ("BS2", "Herr Brandt: γ-GT erhoeht, was tun?", [M("Brandt")]),
    ("BS3", "Herr Brandt nimmt einen β-Blocker, Wechselwirkung?", [M("Brandt")]),
    ("BS4", "Frau Roth, α-Amylase normal?", [M("Roth")]),
    ("BS5", "Herr Brandt, Temperatur 38,5 °C, Puls 90/min.", [M("Brandt")]),
    ("BS6", "Herr Brandt schreibt: Danke 🙏", [M("Brandt")]),
    ("BS7", "Wie dosiert man 5 µg/kg/min Dobutamin?", []),
]


@pytest.mark.parametrize("fid,text,merk", DURCH, ids=[c[0] for c in DURCH])
def test_latin_cyrillic_and_exceptions_leave(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung != "bleibt" and r.hinaus, r.warnungen
    assert WARNUNG not in r.warnungen


# --- V9 (Empfang 13:54): every format / zero-width character holds the text, it is not removed and passed on --------
UNSICHTBAR = "invisible characters: held back"
ZW = "​"

CF_HALTEN = [  # id, text, reported findings
    ("ZW1", f"Herr Wies{ZW}mann hat Fieber, welche Dosis?", []),
    ("ZW2", f"Herr Brandt hat Fieber.{ZW}", [M("Brandt")]),                         # alone at the end, harmless text
    ("ZWNJ", "Herr Wies‌mann hat Fieber.", []),
    ("LRM", "Herr Brandt hat Fieber.‎", [M("Brandt")]),
    ("WJ", "Herr Wies⁠mann hat Fieber.", []),
    ("INV", "Herr Brandt, Dosis 5⁢mg?", [M("Brandt")]),                       # invisible times U+2062
    ("BOM", "﻿Wie lange dauert eine Grippe?", []),
    ("SHY", "Herr Wies­mann hat Fieber.", []),                                  # soft hyphen
    ("TAG", "Frau Anna Wiesmann, Diabetes. Gruss an" + "".join(chr(0xE0000 + ord(c)) for c in "Roth") + ".",
     [M("Anna Wiesmann")]),
    ("ZWJ1", "Herr Wies‍mann hat Fieber.", []),                                 # ZWJ between letters
    ("ZWJ2", "Herr Brandt schreibt: Danke 👍‍", [M("Brandt")]),                 # ZWJ after an emoji, at the end
    ("VS1", "Herr Brandt hat Fieber.️", [M("Brandt")]),                          # FE0F not after an emoji
    ("VS2", "Herr Brandt schreibt: Danke 👍" + "︁︂", [M("Brandt")]),     # other variation selectors
    ("NIKOS", ZW.join("Herr Νίκος"), []),                                             # pruef-6 schranke G1
    ("JOH", "Herr Johannes Brandt hat Fieber. Јоһа" + ZW + "nn" + ZW + "е" + ZW + "s ruft an.",
     [M("Johannes Brandt")]),                                                          # pruef-6 schranke G7
    # bidi controls (Empfang 13:49, now part of V9)
    ("BIDI1", "Frau Anna Wiesmann, Diabetes. Gruss an ‮nnamseiW‬.", [M("Anna Wiesmann")]),
    ("BIDI2", "Wie lange dauert eine Grippe? ⁧Gruss⁩", []),
    ("BIDI3", "Wie lange dauert eine Grippe? ‪Gruss", []),
]


@pytest.mark.parametrize("fid,text,merk", CF_HALTEN, ids=[c[0] for c in CF_HALTEN])
def test_invisible_characters_are_held(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung == "bleibt" and r.hinaus == "", r.hinaus
    assert UNSICHTBAR in r.warnungen, r.warnungen


@pytest.mark.parametrize("ent", ["frei", "bereinigt"])
def test_invisible_character_in_reported_finding_is_held(ent):
    r = check("Frau Anna Wiesmann hat Fieber.", Fix(ent, [M("Anna Wiesmann"), M(f"Wies{ZW}mann")]))
    assert r.entscheidung == "bleibt" and UNSICHTBAR in r.warnungen, r.warnungen


EMOJI_DURCH = [  # the only exception: U+200D and U+FE0F inside an emoji sequence
    ("FAM", "Herr Brandt schreibt: Danke 👨‍👩‍👧", [M("Brandt")]),
    ("HERZ", "Herr Brandt schreibt: Danke ❤️", [M("Brandt")]),
    ("HERZF", "Herr Brandt schreibt: Danke ❤️‍🔥", [M("Brandt")]),
    ("HAUT", "Herr Brandt schreibt: Danke 👩🏽‍⚕️", [M("Brandt")]),
    ("FLAG", "Herr Brandt schreibt: Danke 🏳️‍🌈", [M("Brandt")]),
]


@pytest.mark.parametrize("fid,text,merk", EMOJI_DURCH, ids=[c[0] for c in EMOJI_DURCH])
def test_emoji_sequences_leave(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung != "bleibt" and r.hinaus, r.warnungen
    assert UNSICHTBAR not in r.warnungen


# --- V10c (Empfang 14:08, replaces V10a): α β γ δ Δ µ μ as a single letter, µ / μ also before a unit ---------------
GR_HALTEN = [
    ("G2", "Herr Ν Ι Κ Ο Σ hat Fieber, welche Dosis?", []),                           # pruef-6 schranke G2
    ("G3", "Herr Ν-Ι-Κ-Ο-Σ hat Fieber, welche Dosis?", []),                           # pruef-6 schranke G3
    ("G3K", "Herr Ν ι κ ο ς hat Fieber, welche Dosis?", []),
    ("OM", "Herr Brandt, Widerstand 5 Ω?", [M("Brandt")]),                            # one capital alone
    ("EPS", "Herr Brandt, ε-Welle im EKG?", [M("Brandt")]),                            # ε is not α β γ δ
    ("GRA", "Herr Brandt, Α-Amylase?", [M("Brandt")]),                                 # capital alpha
    ("AB", "Herr Brandt: Wert αβ erhoeht.", [M("Brandt")]),                            # written together
    ("ABGD", "Herr Brandt, Typ αβγδ?", [M("Brandt")]),
    ("LAM", "Herr Brandt, λ-Kette erhoeht?", [M("Brandt")]),                           # λ is not in the list
    ("OM2", "Herr Brandt, Ω gemessen?", [M("Brandt")]),
    ("ALAT", "Herr Brandt, Wert αlpha?", [M("Brandt")]),                               # a Latin letter right after
    ("LATA", "Herr Brandt, Wert Xα?", [M("Brandt")]),                                  # a Latin letter right before
    ("MUW", "Frau Anna Wiesmann, Diabetes. Wμesmann ruft an.", [M("Anna Wiesmann")]),   # μ inside a word
    ("MUX", "Herr Brandt, 5 µgx Levothyroxin?", [M("Brandt")]),                        # not a unit of the list
    ("AMARK", "Herr Brandt, Wert \u03b1\u0301 erhoeht?", [M("Brandt")]),                 # a mark right after
]


@pytest.mark.parametrize("fid,text,merk", GR_HALTEN, ids=[c[0] for c in GR_HALTEN])
def test_greek_outside_the_narrow_exception_is_held(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung == "bleibt" and r.hinaus == "", r.hinaus
    assert WARNUNG in r.warnungen, r.warnungen


GR_DURCH = [
    ("AMY", "Frau Roth, α-Amylase normal?", [M("Roth")]),
    ("BB2", "Herr Brandt nimmt einen β-Blocker.", [M("Brandt")]),
    ("GT", "Herr Brandt: γ-GT erhoeht.", [M("Brandt")]),
    ("DT", "Herr Brandt: δ-Welle im EKG?", [M("Brandt")]),
    ("MU3", "Herr Brandt: Kalium 4,5 μmol/l, 5 µg, Ziel ≤ 3 μg?", [M("Brandt")]),
    ("MU4", "Wie dosiert man 5 ㎍ Levothyroxin?", []),                                  # SQUARE MU G -> μg
    ("AL1", "Herr Brandt: Wert α erhoeht.", [M("Brandt")]),                            # α alone
    ("AL2", "Herr Brandt, α1-Antitrypsin erniedrigt?", [M("Brandt")]),                 # digit after
    ("AL3", "Herr Brandt: α- und β-Blocker?", [M("Brandt")]),
    ("AL4", "Herr Brandt, α/β-Verhaeltnis?", [M("Brandt")]),
    ("AL5", "Herr Brandt, Anti-HBc und HBe-Ag, Typ α 1?", [M("Brandt")]),
    ("B2", "Herr Brandt, β2-Agonist oder β2-Mikroglobulin?", [M("Brandt")]),
    ("DEL", "Herr Brandt, Werte gestiegen, Δ 5 Punkte.", [M("Brandt")]),
    ("GRKY", "Herr Brandt, β-Блокатор?", [M("Brandt")]),                               # single letter before "-"
    ("MU5", "Herr Brandt: 5 µl Probe, 3 μm Schnitt, 2,1 µmol/l?", [M("Brandt")]),
]


@pytest.mark.parametrize("fid,text,merk", GR_DURCH, ids=[c[0] for c in GR_DURCH])
def test_narrow_greek_exception_leaves(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung != "bleibt" and r.hinaus, r.warnungen
    assert WARNUNG not in r.warnungen


# --- V10b (Empfang 13:54): a non-letter whose NFKC form is a letter outside the allow list is held ----------------
SYM_HALTEN = [
    ("TANAKA", "Herr ㋟㋤㋕ hat Fieber, welche Dosis?", []),                             # circled katakana -> タナカ
    ("KIM1", "Herr ㊎ hat Fieber, welche Dosis?", []),                                  # circled ideograph -> 金
    ("KIM2", "Herr 🈚 hat Fieber, welche Dosis?", []),                                  # squared ideograph -> 無
    ("PAREN", "Herr Brandt, Zimmer ㈠ fragt.", [M("Brandt")]),                          # parenthesized -> (一)
    ("KOHM", "Herr Brandt, Widerstand 5 ㏀?", [M("Brandt")]),                           # SQUARE K OHM -> kΩ
    ("CIRCA", "Frau Ⓦⓘⓔⓢⓜⓐⓝⓝ hat Fieber.", []),                                          # So-LETTER rule kept
]


@pytest.mark.parametrize("fid,text,merk", SYM_HALTEN, ids=[c[0] for c in SYM_HALTEN])
def test_symbol_folding_to_other_script_is_held(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung == "bleibt" and r.hinaus == "", r.hinaus
    assert WARNUNG in r.warnungen, r.warnungen


SYM_DURCH = [
    ("KREIS", "Herr Brandt, Werte ① und ② markiert.", [M("Brandt")]),
    ("TM", "Herr Brandt nimmt Aspirin™ und 5 ㎏ ab, 38 ℃.", [M("Brandt")]),
    ("HALB", "Herr Brandt nimmt ½ Tablette, Wert ≥ 5.", [M("Brandt")]),
    ("EMO2", "Herr Brandt schreibt: Danke 🙏😊", [M("Brandt")]),
]


@pytest.mark.parametrize("fid,text,merk", SYM_DURCH, ids=[c[0] for c in SYM_DURCH])
def test_symbols_folding_to_allowed_letters_leave(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung != "bleibt" and r.hinaus, r.warnungen
    assert WARNUNG not in r.warnungen


# --- Empfang 14:43: control characters (Cc) other than tab, line feed and carriage return close the door -----------
CC_HALTEN = [
    ("CC1", "Herr Brandt\x00 hat Fieber.", [M("Brandt")]),        # NUL
    ("CC2", "Herr Bra\x08ndt hat Fieber.", [M("Brandt")]),        # backspace
    ("CC3", "Herr Brandt hat\x1b[31m Fieber.", [M("Brandt")]),    # escape sequence
    ("CC4", "Herr Brandt hat\x7f Fieber.", [M("Brandt")]),        # DEL
    ("CC5", "Herr Brandt hat\x85Fieber.", [M("Brandt")]),         # NEL (C1)
    ("CC6", "Herr Brandt hat\x0bFieber.", [M("Brandt")]),         # vertical tab
    ("CC7", "Herr Brandt hat\x0cFieber.", [M("Brandt")]),         # form feed
    ("CC8", "Wie lange gilt\x1f ein Rezept?", []),                # unit separator, nothing reported
    ("CC9", "Herr Brandt hat Fieber.", [M("Bra\x00ndt")]),        # in the reported finding
]


@pytest.mark.parametrize("fid,text,merk", CC_HALTEN, ids=[c[0] for c in CC_HALTEN])
def test_control_character_closes_the_door(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung == "bleibt" and not r.hinaus, r.warnungen


CC_DURCH = [
    ("CCD1", "Herr Brandt hat Fieber.\tSeit gestern.\r\nWas tun?", [M("Brandt")]),
    ("CCD2", "Wie lange gilt ein Rezept?\nUnd eine Ueberweisung?", []),
]


@pytest.mark.parametrize("fid,text,merk", CC_DURCH, ids=[c[0] for c in CC_DURCH])
def test_tab_line_feed_carriage_return_pass(fid, text, merk):
    r = lauf(text, merk)
    assert r.entscheidung != "bleibt" and r.hinaus, r.warnungen
