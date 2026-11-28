"""The door: decision + masking -> what would leave the building. Nothing is sent here.

check(text, detector) -> GateResult. Rules (fail closed):
- invalid model output or unreachable model -> "bleibt";
- "frei" but findings that exist verbatim     -> upgraded to "bereinigt" (mask them anyway);
- "bereinigt" without any verbatim finding     -> "bleibt" (we cannot prove the text is clean);
- any finding rejected (not verbatim, too weak) or overlapping findings that cannot both be masked
                                               -> "bleibt" (the model saw something we cannot locate);
- script bar (endpruefung.schrift): another script than Latin / Cyrillic in the raw input or in any reported
  finding, whatever the model said    -> "bleibt", warning "unsupported script: held back" (held, not cleaned);
  an invisible / format character there (V9) -> "bleibt", warning "invisible characters: held back";
- "bleibt"                                     -> nothing leaves (hinaus = "").
Last stage before sending (core/endpruefung.py, own code, by value, no `art` switch):
- any form of a reported finding still in the outgoing text -> "bleibt";
- safety net (netz=True, the default): the regex bar finds a detail the model did not report -> "bleibt".
  The net never masks; the reason is visible in `warnungen`.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import endpruefung
from .detect import Verdict
from .markers import Masked, mask


@dataclass
class GateResult:
    eingang: str
    entscheidung: str          # final decision after the code rules
    modell_entscheidung: str   # what the detector said
    merkmale: list             # accepted findings as dicts {text, art, person, marke}
    hinaus: str                # what would leave; "" for "bleibt"
    masked: Masked
    verdict: Verdict
    warnungen: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"eingang": self.eingang, "entscheidung": self.entscheidung,
                "modell_entscheidung": self.modell_entscheidung, "merkmale": self.merkmale,
                "hinaus": self.hinaus, "dauerMs": round(self.verdict.ms), "quelle": self.verdict.source,
                "gueltig": self.verdict.valid, "warnungen": self.warnungen}


def check(text: str, detector, netz: bool = True) -> GateResult:
    v = detector.check(text)
    warn = list(v.warnungen)
    m = mask(text, v.merkmale if v.valid else [])
    warn += m.warnungen
    ent = v.entscheidung if v.valid else "bleibt"
    schranke = endpruefung.schrift(text, v.merkmale)    # raw input + every reported finding, whatever the model said
    if schranke:
        ent = "bleibt"
        warn += schranke
    if m.zweifel and ent != "bleibt":
        ent = "bleibt"
        warn.append("a finding could not be verified or masked: kept inside")
    if ent == "frei" and m.funde:
        ent = "bereinigt"
        warn.append("model said 'frei' but pointed at details: masked anyway")
    if ent == "bereinigt" and not m.funde:
        ent = "bleibt"
        warn.append("model said 'bereinigt' without a verifiable finding: kept inside")
    if ent != "bleibt":
        kandidat = m.hinaus if ent == "bereinigt" else m.original
        gemeldet = (list(v.merkmale) if v.valid else []) + [{"text": f.text, "art": f.art} for f in m.funde]
        gruende = endpruefung.reste(kandidat, gemeldet)
        if netz and not gruende:
            gruende = endpruefung.netz(kandidat)
        if gruende:
            ent = "bleibt"
            warn += gruende
    hinaus = {"bleibt": "", "bereinigt": m.hinaus, "frei": m.original}[ent]
    merkmale = [{"text": f.text, "art": f.art, "person": f.person, "marke": f.marke} for f in m.funde]
    return GateResult(text, ent, v.entscheidung, merkmale, hinaus, m, v, warn)
