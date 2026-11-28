# PRUEFLING: core/endpruefung.py
"""Final check, reviewer families at b16ffc4 (gauntlet-high/angriffe/familien.py) and the owner decisions of
13:05/13:06: a reported name part as a whole word always blocks (also common words: klein, braun, le); scripts
outside a-z are compared too (stem rule for scripts with word boundaries, substrings for Han/Kana/Hangul/Thai,
the first character of a Han name / first syllable of a Hangul name alone). Invented data only."""
import pytest

from core.detect import Verdict
from core.endpruefung import reste
from core.gate import check


class Fix:
    source = "fix"

    def __init__(self, merk):
        self.merk = merk

    def check(self, text):
        return Verdict("bereinigt", self.merk, "", True, 0.0, "fix")


def M(t, a="name"):
    return {"text": t, "art": a, "person": 1}


LECK = [  # id from familien.py, text, reported, must not leave (NFKC + casefold substring)
    ("K1", "termin fuer frau klein? tochter klein meldet sich.", [M("frau klein")], "tochter klein"),
    ("K4", "herr le kommt. sohn le ruft an.", [M("herr le")], "sohn le"),
    ("K5", "Frau Anna Klein, 80. dr. med. klein hat sie ueberwiesen.", [M("Anna Klein")], "med. klein"),
    ("G1", "herr thomas braun hat fieber. braun ruft morgen an.", [M("herr thomas braun")], "braun ruft"),
    ("S1", "Юлия Щукина, 70 Jahre. Tochter von Юлии ruft an.", [M("Юлия Щукина")], "юлии"),
    ("S3", "Patient 王伟 hat Husten. 王先生 fragt nach Antibiotika.", [M("王伟")], "王"),
    ("S6", "Herr Jan Łoś hat Gicht. Łosia Frau ruft an.", [M("Jan Łoś")], "łosia"),
    ("E1", "Frau Ines Bach, buchstabiert B A C H, Rueckruf.", [M("Ines Bach")], "b a c h"),
    ("E2", "Herr Li Wei, buchstabiert L I W E I.", [M("Li Wei")], "l i w e i"),
    ("Z1", "Tel 0170 1234567, auf Arabisch ٠١٧٠ ١٢٣٤٥٦٧.", [M("0170 1234567", "telefon")], "٠١٧٠ ١٢٣٤٥٦٧"),
    ("Z2", "Tel 0170 1234567, persisch ۰۱۷۰ ۱۲۳۴۵۶۷.", [M("0170 1234567", "telefon")], "۰۱۷۰ ۱۲۳۴۵۶۷"),
    ("T4", "Herr محمد علي hat Diabetes. Termin ومحمد und Sohn.", [M("محمد علي")], "ومحمد"),
    ("T5", "Herr محمد علي hat Diabetes. Brief لمحمد bitte.", [M("محمد علي")], "لمحمد"),
    ("E4", "Frau Ines Bach: B wie Berta, A wie Anton, C wie Caesar, H wie Heinrich.", [M("Ines Bach")],
     "b wie berta, a wie anton, c wie caesar, h wie heinrich"),
    # compounds without a segment border (open at fa5dece, shut at b16ffc4 and here)
    ("C1", "Frau Anna Wiesmann, Datei befundwiesmann.pdf, was bedeutet der Wert?", [M("Anna Wiesmann")], "wiesmann"),
    ("C2", "Frau Anna Wiesmann. Die Wiesmannkinder haben Fieber.", [M("Anna Wiesmann")], "wiesmann"),
    ("C3", "Herr Paul Weber, 3 Jahre. Paulchen hustet seit Tagen.", [M("Paul Weber")], "paul"),
    ("C4", "Herr Jan Kowalski hat Fieber. Termin fuer Kowalskiego Sohn.", [M("Jan Kowalski")], "kowalski"),
    ("C5", "Frau Anna Wiesmann; im Forum heisst sie omawiesmann.", [M("Anna Wiesmann")], "wiesmann"),
    ("C6", "Frau Anna Wiesmann, Hashtag #teamwiesmann, Frage zum Befund.", [M("Anna Wiesmann")], "wiesmann"),
    ("C7", "Familie Bach: die Bachkinder haben Windpocken.", [M("Familie Bach")], "bach"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", LECK, ids=[c[0] for c in LECK])
def test_family_case_never_leaves(fid, text, merk, verboten):
    import unicodedata
    r = check(text, Fix(merk), netz=False)
    n = lambda s: unicodedata.normalize("NFKC", s).casefold()
    assert n(verboten) not in n(r.hinaus), r.hinaus


SPERRT = [  # outgoing text (already masked elsewhere), reported name
    ("hangul_silbe", "김 선생님이 전화했어요.", "김민준"),
    ("hangul_teil", "민준 씨가 왔어요.", "김민준"),
    ("han_familienname", "王先生 fragt.", "王伟"),
    ("han_teil", "Herr 李小龙的 Frau.", "李小龙"),
    ("kana_zwei", "さくちゃんが来た。", "さくら"),
    ("thai_zwei", "คุณสม มาแล้ว", "สมชาย"),
    ("kyrillisch_beugung", "Звонила дочь Щукиной.", "Юлия Щукина"),
    ("griechisch_beugung", "Η γυναίκα του Νίκου ρωτά.", "Νίκος Παπαδόπουλος"),
    ("kyrillisch_kurz_ganz", "Сын Ли пришёл.", "Ли"),
    ("klein_als_wort", "Ist es fuer sein Alter zu klein?", "Frau Klein"),
]


@pytest.mark.parametrize("fid,text,name", SPERRT, ids=[c[0] for c in SPERRT])
def test_other_scripts_and_common_word_parts_block(fid, text, name):
    assert reste(text, [M(name)]), fid


FREI = [
    ("kana_eins", "さんが来た。", "さくら"),                 # one shared kana character only
    ("han_zweites_zeichen", "伟大的 Frage.", "王伟"),         # not the family name, one character only
    ("kyrillisch_kurz_teil", "Лиса бежит.", "Ли"),          # stem below 3 letters: whole word only
    ("umlaut_bleibt_latein", "Wann kommt die Muellabfuhr?", "Anna Müller"),
]


@pytest.mark.parametrize("fid,text,name", FREI, ids=[c[0] for c in FREI])
def test_other_scripts_without_a_match_go_out(fid, text, name):
    assert reste(text, [M(name)]) == []


PARTIKEL = [  # decisions 13:15 + correction: a lower-case particle is left out only between two other parts
    ("von_der_frei", "Brief von der Kasse, wie lange gilt die Ueberweisung?", "Anna von der Heide", False),
    ("heide_sperrt", "Frau Heide fragt nach dem Befund.", "Anna von der Heide", True),
    ("of_frei", "How long does a certificate of good conduct take?", "innkeeper of Oberlauchingen", False),
    ("le_letzter", "Morgen kommt le patient.", "Herr Le", True),
    ("da_letzter", "Ist da jemand?", "Frau Da", True),
    ("van_letzter", "Gruss an van.", "Ludwig van", True),
    # particle in front is the family name (reviewer P5-P8 at dbabcfb)
    ("P5", "frau le ruft morgen an.", "le thi hoa", True),
    ("P6", "Le kommt morgen.", "Frau Le Thi Hoa", True),
    ("P7", "Bà Le hat Fieber.", "Le, Minh", True),
    ("P8", "Du ruft spaeter an.", "Du Wei", True),
    ("vor_komma", "Termin bei da, bitte.", "Da, Silva Ana", True),
    ("van_gross", "Termin bei van, bitte.", "Ludwig Van Beethoven", True),
    ("van_klein_frei", "Termin bei van, bitte.", "Ludwig van Beethoven", False),
]


@pytest.mark.parametrize("fid,text,name,sperrt", PARTIKEL, ids=[c[0] for c in PARTIKEL])
def test_name_particle_left_out_only_between_parts(fid, text, name, sperrt):
    assert bool(reste(text, [M(name)])) is sperrt, fid
