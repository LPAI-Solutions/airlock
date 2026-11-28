# PRUEFLING: core/endpruefung.py, core/gate.py
"""Door findings pruef-7 at 0056814 (gauntlet-high/angriffe/regeln2.py, schranke2.py; decisions Empfang 14:11/14:14),
one block per point: H2 apostrophe parts, H3 particle in the outgoing text, NFC and combining marks, allow list
(Co/Cn, µ in a Latin word, Ossetian), whole words across word boundaries. Invented data only."""
import unicodedata

import pytest

from core.detect import Verdict
from core.endpruefung import reste
from core.gate import check


class Fix:
    source = "fix"

    def __init__(self, merk, e="bereinigt"):
        self.merk, self.e = merk, e

    def check(self, text):
        return Verdict(self.e, self.merk, "", True, 0.0, "fix")


def M(t, a="name", p=1):
    return {"text": t, "art": a, "person": p}


def n(s):
    return unicodedata.normalize("NFKC", s).casefold()


# --- 1. H2: parts before and after an apostrophe (>= 3 letters) count as name parts, besides the whole --------------
APOSTROPH_LECK = [
    ("R2-26", "Herr Sean O'Neil, 40, Gicht. Neil ruft morgen an.", [M("Sean O'Neil")], "neil ruft"),
    ("AP1", "Herr Sean O’Neil, 40, Gicht. Neil ruft morgen an.", [M("Sean O’Neil")], "neil ruft"),
    ("AP2", "Frau Mia D'Arcy, Fieber. Rueckruf an Arcy bitte.", [M("Mia D'Arcy")], "arcy bitte"),
    ("AP3", "Herr Sean O'Neil, 40, Gicht. Neils Frau ruft an.", [M("Sean O'Neil")], "neils"),
    ("AP4", "Herr Gʻulom Karimov, Fieber. Gulom ruft an.", [M("Gʻulom Karimov")], "gulom"),
]


@pytest.mark.parametrize("fid,text,merk,verboten", APOSTROPH_LECK, ids=[c[0] for c in APOSTROPH_LECK])
def test_apostrophe_part_never_leaves(fid, text, merk, verboten):
    r = check(text, Fix(merk), netz=False)
    assert n(verboten) not in n(r.hinaus), r.hinaus


APOSTROPH_FREI = [  # the whole still counts, a 1-2 letter piece (O, D) does not block on its own
    ("AF1", "Herr [NAME_1] hat Gicht. O ja, das war gut.", [M("Sean O'Neil")]),
    ("AF2", "Der Befund ist da, d. h. alles gut.", [M("Mia D'Arcy")]),
]


@pytest.mark.parametrize("fid,text,merk", APOSTROPH_FREI, ids=[c[0] for c in APOSTROPH_FREI])
def test_apostrophe_short_piece_stays_free(fid, text, merk):
    assert reste(text, merk) == []


def test_apostrophe_whole_still_counts():
    assert reste("Rueckruf an ONeil morgen.", [M("Sean O'Neil")])


# --- 2. H3: the particle exception only when the word stands in lower case in the OUTGOING text ---------------------
PARTIKEL_GESPERRT = [  # (id, outgoing text, reported): a capitalised particle word in the outgoing text counts
    ("R2-23", "liu de hua hat husten. De ruft morgen an.", [M("liu de hua")]),
    ("PK1", "Herr [NAME_1] hat Husten. DE ruft morgen an.", [M("liu de hua")]),
    ("PK2", "Herr [NAME_1] hat Husten. Dé ruft morgen an.", [M("liu de hua")]),
]   # R2-B11, PK3, PK4 (sentence start Von / Der) moved to block 7 as R2-B11, PK3, R2-B7: freed by Empfang 14:40


@pytest.mark.parametrize("fid,text,merk", PARTIKEL_GESPERRT, ids=[c[0] for c in PARTIKEL_GESPERRT])
def test_particle_capitalised_in_outgoing_counts(fid, text, merk):
    if fid.startswith("R2"):                    # the reported name stands in the text: through the whole door
        assert not check(text, Fix(merk), netz=False).hinaus
    else:                                       # outgoing text already masked
        assert reste(text, merk)


PARTIKEL_FREI = [  # lower case in the outgoing text, a part before and after in the reported text: exempt
    ("PF1", "Brief von der Kasse, wie lange gilt die Ueberweisung?", [M("Anna von der Heide")]),
    ("PF2", "das ist de facto geklaert.", [M("liu de hua")]),
    ("PF3", "Frau [NAME_1], 60, Asthma. Bis wann ist der Befund von gestern da?", [M("Anna von Berg")]),
]


@pytest.mark.parametrize("fid,text,merk", PARTIKEL_FREI, ids=[c[0] for c in PARTIKEL_FREI])
def test_particle_lower_case_in_outgoing_stays_free(fid, text, merk):
    assert reste(text, merk) == []


# --- 3. NFC: a combining mark that does not join an allowed letter holds the text -----------------------------------
AKUT = "́"
KOMBINIERT_ZU = [
    ("R2-09", f"Herr Kim Lee hat Fieber. Ки{AKUT}м звонил вчера.", [M("Kim Lee")]),
    ("R2-10", f"Frau Anna Brandt, 70. Бра{AKUT}ндт звонила вчера.", [M("Anna Brandt")]),
    ("R2-12", "Ольга Иванова, 60. Ivá́nova ruft morgen an.", [M("Ольга Иванова")]),
    ("R2-B10", f"Иван Петров, 50. Темпера{AKUT}тура 39, что делать?", [M("Иван Петров")]),
    ("S2-O13", "Befund stabil, Rueckruf an _ͫͣͬͥͣ morgen.", []),
    ("KZ1", f"Herr Brandt, Fieber. B{AKUT}randt ruft an.", [M("Brandt")]),
    ("KZ2", "Befund stabil, Rueckruf an Niͣkos morgen.", []),
    ("KZ3", "Befund stabil, Rueckruf an A⃣ morgen.", []),           # keycap mark on a letter
]


@pytest.mark.parametrize("fid,text,merk", KOMBINIERT_ZU, ids=[c[0] for c in KOMBINIERT_ZU])
def test_loose_combining_mark_holds(fid, text, merk):
    r = check(text, Fix(merk, "bereinigt" if merk else "frei"), netz=False)
    assert not r.hinaus and r.entscheidung == "bleibt", r.hinaus


KOMBINIERT_FREI = [  # NFC joins the mark to an allowed letter, or it belongs to an emoji sequence
    ("KF1", "Herr Müller hat Fieber, welche Dosis?"),                 # u + diaeresis -> ü
    ("KF2", "Пациент йод принял, что дальше?"),                          # и + breve -> й
    ("KF3", "Ông Nguyễn hat Fieber."),                            # e + circumflex + tilde -> ễ
    ("KF4", "Termin 1️⃣ am Montag, Termin #⃣ offen."),          # keycap sequences
    ("KF5", "Danke fuer die Hilfe ❤️"),
    ("KF6", "Zgoda pani Żak, środa o 10."),                       # Polish decomposed -> Ż, ś
]


@pytest.mark.parametrize("fid,text", KOMBINIERT_FREI, ids=[c[0] for c in KOMBINIERT_FREI])
def test_joined_mark_passes(fid, text):
    assert check(text, Fix([], "frei"), netz=False).hinaus == unicodedata.normalize("NFC", text)


# --- 4. allow list: what is not expressly allowed is held ------------------------------------------------------------
SCHRANKE_ZU = [
    ("S2-O8", "Befund stabil, Rueckruf an  und \U000f0000 morgen \U000e0fff.", []),   # Co, Co, Cn
    ("S2-O9", "Befund stabil, Rueckruf an \ud800Nikos morgen.", []),                        # lone surrogate Cs
    ("S2-O12", "Befund stabil, Rueckruf an Ⅿарія morgen.", []),                             # Nl + Cyrillic
    ("SZ1", "Befund stabil, Kapitel Ⅻ lesen.", []),                                        # Nl alone
    ("SZ2", "Herr Brandt, Fieber.", [M("Brandt")]),                                  # Co in a reported finding
    ("S2-O5", "Befund stabil, Rueckruf an Mµller morgen.", []),                             # µ inside a Latin word
    ("S2-O15", "Herr Ӕхсар Дзасохов, Kontrolle.", [M("Ӕхсар Дзасохов")]),                  # Ossetian
]


@pytest.mark.parametrize("fid,text,merk", SCHRANKE_ZU, ids=[c[0] for c in SCHRANKE_ZU])
def test_not_allowed_is_held(fid, text, merk):
    r = check(text, Fix(merk, "bereinigt" if merk else "frei"), netz=False)
    assert not r.hinaus and r.entscheidung == "bleibt", r.hinaus


SCHRANKE_OFFEN = [  # ain and hamza (U+02BF, U+02BE) are apostrophes; the usual non-letters stay allowed
    ("S2-O14", "Herr ʿAbd al-Raḥmān und Frau Qurʾani, Kontrolle.", [M("ʿAbd al-Raḥmān"), M("Qurʾani", p=2)]),
    ("SO1", "Herr Brandt, 38,5 °C, 12 ‰, ½ Tablette, Wert ①, Fach ㉑.\nZeile\tzwei.", [M("Brandt")]),
]


@pytest.mark.parametrize("fid,text,merk", SCHRANKE_OFFEN, ids=[c[0] for c in SCHRANKE_OFFEN])
def test_allowed_passes(fid, text, merk):
    r = check(text, Fix(merk), netz=False)
    assert r.hinaus and r.entscheidung == "bereinigt", r.warnungen


# --- 5. across word boundaries only WHOLE consecutive words count (Empfang 14:14); hyphen + line break joins first ---
GRENZE_FREI = [  # the name made of word pieces: i|st ein, abe|r ich
    ("R2-B1", "Herr Arno Stein, 60. Er ist ein Diabetiker, welche Dosis Metformin?", [M("Arno Stein")]),
    ("R2-B2", "Herr Erich Maier, 70. Aber ich frage mich, ob die Dosis reicht.", [M("Erich Maier")]),
    ("WF1", "Frau Lena Wiesmann, Termin. Die Kapelle auf der Wies, mannshoch umzaeunt.", [M("Lena Wiesmann")]),
]


@pytest.mark.parametrize("fid,text,merk", GRENZE_FREI, ids=[c[0] for c in GRENZE_FREI])
def test_word_pieces_across_boundary_stay_free(fid, text, merk):
    assert check(text, Fix(merk), netz=False).hinaus


GRENZE_ZU = [  # (id, outgoing text already masked, reported): whole words, within one word, joined by hyphen+break
    ("R2-B3", "Mr [NAME_1], 50. He has an infection, which antibiotic?", [M("Hasan Demir")]),   # known limit
    ("WZ1", "Bitte Frau Wies mann anrufen.", [M("Lena Wiesmann")]),
    ("WZ2", "Bitte Frau W-i-e-s-m-a-n-n anrufen.", [M("Lena Wiesmann")]),
    ("WZ3", "Anhang Befund_AnnaWiesmann.pdf liegt bei.", [M("Anna Wiesmann")]),
    ("WZ4", "Bitte Frau Wies3mann anrufen.", [M("Lena Wiesmann")]),
    ("WZ5", "Bitte Frau Wies-\nmann anrufen.", [M("Lena Wiesmann")]),
    ("TR3a", "Rueckruf an Ot-\nto bitte.", [M("Otto Kranzberger")]),                        # 4 letters, joined
    ("TR3b", "Bitte Le-\n  na morgen anrufen.", [M("Lena Wiesmann")]),
    ("WZ6", "Bitte Frau Wiesmanns Befund schicken.", [M("Lena Wiesmann")]),
]


@pytest.mark.parametrize("fid,text,merk", GRENZE_ZU, ids=[c[0] for c in GRENZE_ZU])
def test_whole_words_across_boundary_block(fid, text, merk):
    assert reste(text, merk)


# --- 6. the LAST whole word of such a run may carry a case ending of the closed list _KURZ_END (Empfang 14:34) -------
ENDUNG_ZU = [  # (id, outgoing text already masked, reported): last piece runs on with an ending
    ("WE1", "Bitte Frau Wies manns Befund schicken.", [M("Lena Wiesmann")]),
    ("WE2", "Der Befund des Herrn Kranz bergers liegt vor.", [M("Otto Kranzberger")]),
    ("WE3", "Bitte die Akte Wies mannes heraussuchen.", [M("Lena Wiesmann")]),
]


@pytest.mark.parametrize("fid,text,merk", ENDUNG_ZU, ids=[c[0] for c in ENDUNG_ZU])
def test_last_word_with_ending_blocks(fid, text, merk):
    assert reste(text, merk)


ENDUNG_FREI = [  # the rest of the last word is no listed ending: stays free
    ("WEF1", "Frau Lena Wiesmann, Termin. Die Kapelle auf der Wies, mannigfach geschmueckt.", [M("Lena Wiesmann")]),
    ("WEF2", "Herr Otto Kranzberger, Termin. Der Kranz bergeweise Blumen kam an.", [M("Otto Kranzberger")]),
]


@pytest.mark.parametrize("fid,text,merk", ENDUNG_FREI, ids=[c[0] for c in ENDUNG_FREI])
def test_last_word_without_ending_stays_free(fid, text, merk):
    assert check(text, Fix(merk), netz=False).hinaus


# --- 7. sentence start (Empfang 14:40): a middle particle from the closed list of German function words (Der Den Von
# Vom Zur Zu ...) capitalised at the start of a sentence is free, unless the next word is a part of the reported name
SATZANFANG_FREI = [  # through the whole door: the reported name stands in the text
    ("R2-B7", "Frau Anna von der Heide hat Fieber. Der Befund von gestern ist da.", [M("Anna von der Heide")]),
    ("R2-B11", "Frau Anna von Berg, 60, Asthma. Von wann ist der letzte Befund?", [M("Anna von Berg")]),
    ("PK3", "Frau Anna von der Heide, Brief von der Kasse. Von Montag an gilt das.", [M("Anna von der Heide")]),
    ("SF1", "Frau Sophie zur Linden, Schilddruese. Zur Kontrolle bitte in zwei Wochen.", [M("Sophie zur Linden")]),
    ("SF2", "Herr Felix zu Rheinfeld, Diabetes. Zu Hause misst er den Zucker selbst.", [M("Felix zu Rheinfeld")]),
    ("SF3", "Herr Klaus vom Hofe, Husten. Vom Labor kam noch nichts.", [M("Klaus vom Hofe")]),
    ("SF4", "Herr Pieter van den Broek, Knie. Den Termin bitte absagen.", [M("Pieter van den Broek")]),
    ("SF5", "Frau Anna von der Heide, Labor: Der Wert ist gut.", [M("Anna von der Heide")]),
    ("SF6", "Frau Anna von der Heide, Labor\nVon Montag an 5 mg.", [M("Anna von der Heide")]),
]


@pytest.mark.parametrize("fid,text,merk", SATZANFANG_FREI, ids=[c[0] for c in SATZANFANG_FREI])
def test_listed_particle_at_sentence_start_passes(fid, text, merk):
    r = check(text, Fix(merk), netz=False)
    assert r.hinaus and r.entscheidung == "bereinigt", r.warnungen


SATZANFANG_ZU = [  # (id, outgoing text already masked, reported)
    ("R2-23", "[NAME_1] hat husten. De ruft morgen an.", [M("liu de hua")]),            # De: not on the list
    ("SZ1", "Frau [NAME_1] hat Fieber. Der Berg ruft an.", [M("Anna von der Berg")]),   # next word a name part
    ("SZ2", "Frau [NAME_1] hat Fieber. Von der Station kam nichts.", [M("Anna von der Berg")]),  # next: particle part
    ("SZ3", "Frau [NAME_1] hat Fieber. Der Bergs Befund fehlt.", [M("Anna von der Berg")]),     # next: part + ending
    ("SZ4", "Frau [NAME_1] hat Fieber. Der Берг ruft an.", [M("Anna von der Berg")]),          # next: other script
    ("SZ5", "Der Brief kam heute, Von Montag an gilt das.", [M("Anna von der Heide")]),         # (c) mid sentence
    ("SZ6", "Herr [NAME_1], Termin. Herr Von ruft an.", [M("Anna von der Heide")]),             # (c) mid sentence
    ("SZ7", "Frau [NAME_1], Termin. Von Montag an gilt das.", [M("Von Braun")]),                # (a) first part
    ("SZ8", "Frau [NAME_1], Termin. Le kommt morgen.", [M("Le Thi Hoa")]),                      # (a) first part
    ("SZ9", "Ms [NAME_1], sinusitis. Ten days of amoxicillin?", [M("Lena ten Brink")]),         # Ten: not listed
    ("SZ10", "Herr [NAME_1], Gicht. Van Gogh hing im Wartezimmer.", [M("Dirk van der Meer")]),  # Van: not listed
    ("SZ11", "Frau [NAME_1] hat Fieber. DER Befund fehlt.", [M("Anna von der Heide")]),        # not Title case
    ("SZ12", "Bitte Herr\tVon anrufen.", [M("Anna von der Heide")]),                            # tab is a gap
]


@pytest.mark.parametrize("fid,text,merk", SATZANFANG_ZU, ids=[c[0] for c in SATZANFANG_ZU])
def test_particle_at_sentence_start_still_blocks(fid, text, merk):
    assert reste(text, merk)
