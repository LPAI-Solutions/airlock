# PRUEFLING: core/endpruefung.py
"""Final check across Cyrillic and Latin script (decision of the client): a reported Cyrillic name part is also
found in its German, English and scientific Latin spellings, a reported Latin part in Cyrillic text. Both sides are
folded to one coarse Latin form, compared by the stem (>= 4 letters). Invented data only."""
import pytest

from core.endpruefung import reste


def M(t, a="name"):
    return {"text": t, "art": a, "person": 1}


SPERRT = [  # id, reported, outgoing text
    ("U1", "Юлия Щукина", "Julija Schtschukina hat Fieber."),                 # German
    ("U2", "Юлия Щукина", "Yulia Shchukina hat Fieber."),                      # English
    ("U3", "Юлия Щукина", "Julija Ščukina hat Fieber."),                       # scientific
    ("U4", "Юлия Щукина", "Frau Schukina ruft morgen an."),                    # stem, loose spelling
    ("U5", "Yevgeny Petrov", "Евгений Петров, 70 Jahre."),
    ("U6", "Yevgeny Petrov", "Tochter Петрова ruft an."),                      # case ending
    ("U7", "Jewgeni Petrow", "Евгений hat Husten."),
    ("U8", "Evgenij Petrov", "Звонил Евгений."),
    ("U9", "Oksana Kowaltschuk", "Termin für Оксана morgen."),
    ("U10", "Oksana Kowaltschuk", "Herr Ковальчук ruft an."),
    ("U11", "Ганна Ковальчук", "Frau Hanna Kovalchuk hat Fieber."),            # Ukrainian г -> h
    ("U12", "Юлия Щукина", "Juli ist schön."),                                 # decided fail closed: juli = stem of Julija
]


@pytest.mark.parametrize("fid,gemeldet,text", SPERRT, ids=[c[0] for c in SPERRT])
def test_other_script_spelling_blocks(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]), text


FREI = [
    ("F1", "Юлия Щукина", "Wie wird eine Erkältung bei Kindern behandelt? Termin im Juni, Zucker normal."),
    ("F2", "Yevgeny Petrov", "Позвонить завтра утром, пожалуйста."),
    ("F3", "Oksana Kowaltschuk", "Die Patientin hat seit Sonntag Kopfschmerzen und Schwindel."),
]


@pytest.mark.parametrize("fid,gemeldet,text", FREI, ids=[c[0] for c in FREI])
def test_everyday_text_stays_free(fid, gemeldet, text):
    assert reste(text, [M(gemeldet)]) == []
