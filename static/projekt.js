/* =====================================================================
   VOR ORT HIER EINTRAGEN – die einzige Datei, die du anfassen musst.
   Alle Seiten und Folien lesen sie (Seiten live, Folien beim Öffnen).
   ===================================================================== */
window.PROJEKT = {
  name:  "Airlock",                                  // Produktname, kurz
  claim: "Nothing leaves the building unchecked.",   // Unterzeile im Held + Kopf der Folien
  welt:  "airlock",                    // "vertrauen" | "warm" | "frisch" | "airlock"
  modus: "dunkel",                     // "geraet" | "hell" | "dunkel"
  team:  "LPAI Solutions",             // für Fußzeile / Folie "Warum wir"
  logoForm: "quadrat",                 // "rund" | "quadrat" | "blatt"
  monogramm: "A",                      // fester Buchstabe im Logo (sonst aus name)
  /* Video-Schlusskarte: große Zahl + Unterzeile. Die gemessene Zahl kommt
     So 10:30 von Jarvis; bis dahin Platzhalter. Auch per URL einstellbar:
     video/schlusskarte.html?zahl=87%20%25&unter=... */
  buehne: false,                       // true = Bühnenmodus (Beamer): volle Breite, große Schrift; auch ?buehne=1
  schlusszahl:  "[xx %]",
  schlussunter: "[of sensitive items held back in our test set]"
};
