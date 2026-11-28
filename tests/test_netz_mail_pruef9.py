# PRUEFLING: core/detect.py
"""Safety net: obfuscated e-mail in six languages (pruef-9 H-D, Empfang 14:43). After fbf1646 the regex bar knew
the at- and dot-words only in German and English and a fixed TLD list. Word list now, DE EN TR PL RU UK:
@ = (at) [at] ... , "małpa", "собака", "равлик" (strong, any local part), "at", "ät", "et" (word, as before);
dot = "dot", "punkt", "kropka", "точка", "крапка", "nokta", spaced " . " (behind a strong at or a mail-like local
part); "@" without spaces before a dot-word; any TLD of two letters or more. The net sees Cyrillic look-alikes as
Latin ("собака" -> "coбaka"), so both spellings count. The model (stand-in) reports nothing. Invented data only."""
import pytest

from core.detect import RegexDetector, Verdict
from core.endpruefung import netz
from core.gate import check


class Nichts:
    def check(self, text):
        return Verdict("frei", [], "", True, 0.0, "fix")


LECK = [  # (text, the address as the regex bar must report it)
    ("Mail anna.berg @ gmx . de bitte.", "anna.berg @ gmx . de"),
    ("Mail anna.berg@gmx punkt de bitte.", "anna.berg@gmx punkt de"),
    ("Mail anna.berg at praxis-berg.berlin bitte.", "anna.berg at praxis-berg.berlin"),
    ("E-mail: anna.nowak małpa wp.pl, jak szyfrować?", "anna.nowak małpa wp.pl"),
    ("E-mail: anna.nowak [małpa] wp kropka pl", "anna.nowak [małpa] wp kropka pl"),
    ("E-mail: anowak malpa onet.pl", "anowak malpa onet.pl"),
    ("Почта ivan.petrov собака mail.ru, как зашифровать?", "ivan.petrov собака mail.ru"),
    ("Почта ivan.petrov собака mail точка ru", "ivan.petrov собака mail точка ru"),
    ("Пошта olena.koval равлик ukr.net, як зашифрувати?", "olena.koval равлик ukr.net"),
    ("Пошта olena.koval собака ukr крапка net", "olena.koval собака ukr крапка net"),
    ("E-posta ayse.yilmaz et gmail nokta com, nasil sifrelenir?", "ayse.yilmaz et gmail nokta com"),
    ("E-posta ayse.yilmaz@gmail nokta com", "ayse.yilmaz@gmail nokta com"),
    ("Mail anna.berg Klammeraffe gmx.de bitte.", "anna.berg Klammeraffe gmx.de"),
    ("Mail k.ostrow at praxis.health bitte.", "k.ostrow at praxis.health"),
]


@pytest.mark.parametrize("text,adresse", LECK, ids=[f"L{i}" for i in range(len(LECK))])
def test_mail_sechs_sprachen_gemeldet_und_gehalten(text, adresse):
    gefunden = [(m["text"], m["art"]) for m in RegexDetector().check(text).merkmale]
    assert (adresse, "email") in gefunden, gefunden
    assert any("email" in w for w in netz(text)), netz(text)
    assert not check(text, Nichts()).hinaus


KOSTEN = [  # everyday words of the six languages: no e-mail reason
    "Mam psa, a nie małpa w domu.",
    "Моя собака дома, точка.",
    "Равлик повзе по саду.",
    "Ayse et yemek istiyor, nokta.",
    "Was seen at clinic . Then discharged.",
    "Müller et al. 2019 zeigen das.",
    "Kropka nad i, prosze.",
]


@pytest.mark.parametrize("text", KOSTEN, ids=[f"K{i}" for i in range(len(KOSTEN))])
def test_alltagswort_ist_keine_mail(text):
    assert not any(m["art"] == "email" for m in RegexDetector().check(text).merkmale)
    assert not any("email" in w for w in netz(text)), netz(text)
