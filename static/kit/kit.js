/* Design-Baukasten · kit.js – ohne Abhängigkeiten, offline.
   Macht: Projektdaten einsetzen, Farbwelt/Modus setzen, Logo-Monogramm,
   Upload-Feld, Demo-Chat, Listen-Auswahl. Alles optional. */
(function () {
  "use strict";
  var P = window.PROJEKT || {};
  var html = document.documentElement;

  /* ---- Monogramm: Initialen aus Name ---- */
  function initialen(name) {
    name = String(name || "?").trim();
    var woerter = name.split(/[\s\-_.]+/).filter(Boolean);
    if (woerter.length >= 2) return (woerter[0][0] + woerter[1][0]).toUpperCase();
    var gross = name.match(/[A-ZÄÖÜ]/g);                 // CamelCase → 2 Buchstaben
    if (gross && gross.length >= 2) return gross[0] + gross[1];
    return name[0].toUpperCase();
  }
  function monogramm(opt) {
    opt = opt || {};
    var t = opt.text || initialen(opt.name);
    var f = opt.farbe || "#1f4fd1", s = opt.schrift || "#ffffff";
    var form = opt.form || "rund", g = 128, fs = t.length > 1 ? 52 : 64;
    var grund = form === "quadrat" ? '<rect width="128" height="128" rx="30" fill="' + f + '"/>'
      : form === "blatt" ? '<path d="M64 0H128V64A64 64 0 0 1 64 128H0V64A64 64 0 0 1 64 0Z" fill="' + f + '"/>'
      : '<circle cx="64" cy="64" r="64" fill="' + f + '"/>';
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' + g + ' ' + g + '" role="img" aria-label="' + t + '">' +
      grund + '<text x="64" y="64" dy=".35em" text-anchor="middle" font-family="Libre Franklin, Segoe UI, sans-serif" font-weight="800" font-size="' + fs + '" letter-spacing="-2" fill="' + s + '">' + t + '</text></svg>';
  }
  function farbe(name) { return getComputedStyle(html).getPropertyValue(name).trim(); }

  /* ---- Bühnenmodus (Beamer, 8 m Lesedistanz): ?buehne=1 oder PROJEKT.buehne.
     ?buehne=0 schaltet ihn ab, auch wenn projekt.js ihn an hat. Ohne beides: nichts. */
  try {
    var bq = new URLSearchParams(location.search).get("buehne");
    if (bq === "1" || (bq !== "0" && P.buehne === true)) html.setAttribute("data-buehne", "");
  } catch (e) {}

  /* ---- Welt + Modus ---- */
  if (P.welt && !html.hasAttribute("data-welt-fest")) html.setAttribute("data-welt", P.welt);
  function setzeModus(m) {
    if (m === "geraet" || !m) m = matchMedia("(prefers-color-scheme: dark)").matches ? "dunkel" : "hell";
    html.setAttribute("data-modus", m);
    try { localStorage.setItem("kit-modus", m); } catch (e) {}
  }
  var gemerkt = null; try { gemerkt = localStorage.getItem("kit-modus"); } catch (e) {}
  if (!html.hasAttribute("data-modus")) setzeModus(gemerkt || P.modus);

  function bereit(fn) { document.readyState !== "loading" ? fn() : document.addEventListener("DOMContentLoaded", fn); }
  bereit(function () {
    /* Projektdaten einsetzen */
    document.querySelectorAll("[data-projekt]").forEach(function (el) {
      var k = el.getAttribute("data-projekt"); if (P[k]) el.textContent = P[k];
    });
    if (P.name) document.title = document.title.replace(/Projektname/g, P.name);

    /* Logo in jede .marke__logo[data-auto] */
    document.querySelectorAll(".marke__logo[data-auto]").forEach(function (el) {
      el.innerHTML = monogramm({ text: P.monogramm, name: P.name, farbe: farbe("--c-primaer"), schrift: farbe("--c-primaer-text"), form: P.logoForm });
      el.style.background = "transparent";
    });

    /* Hell/Dunkel-Knopf */
    document.querySelectorAll("[data-modus-knopf]").forEach(function (b) {
      b.addEventListener("click", function () {
        setzeModus(html.getAttribute("data-modus") === "dunkel" ? "hell" : "dunkel");
        document.querySelectorAll(".marke__logo[data-auto]").forEach(function (el) {
          el.innerHTML = monogramm({ text: P.monogramm, name: P.name, farbe: farbe("--c-primaer"), schrift: farbe("--c-primaer-text"), form: P.logoForm });
        });
      });
    });

    /* Upload-Feld: Ziehen & Ablegen, Dateinamen anzeigen, Ereignis "kit:dateien" */
    document.querySelectorAll(".upload").forEach(function (z) {
      var inp = z.querySelector("input[type=file]"), liste = z.querySelector(".upload__liste");
      function zeige(files) {
        if (!liste) return;
        liste.textContent = Array.prototype.map.call(files, function (f) { return "📄 " + f.name; }).join("  ·  ");
        z.dispatchEvent(new CustomEvent("kit:dateien", { detail: files, bubbles: true }));
      }
      ["dragenter", "dragover"].forEach(function (e) { z.addEventListener(e, function (ev) { ev.preventDefault(); z.classList.add("ueber"); }); });
      ["dragleave", "drop"].forEach(function (e) { z.addEventListener(e, function (ev) { ev.preventDefault(); z.classList.remove("ueber"); }); });
      z.addEventListener("drop", function (ev) { zeige(ev.dataTransfer.files); });
      if (inp) inp.addEventListener("change", function () { zeige(inp.files); });
    });

    /* Chat: Eingabe → Blase; Antwort liefert window.KIT_ANTWORT(text) (Promise|String) */
    document.querySelectorAll(".chat").forEach(function (c) {
      var form = c.querySelector(".chat__eingabe"), verlauf = c.querySelector(".chat__verlauf");
      if (!form || !verlauf) return;
      function blase(txt, wer) { var d = document.createElement("div"); d.className = "blase blase--" + wer; d.textContent = txt; verlauf.appendChild(d); verlauf.scrollTop = 1e9; return d; }
      form.addEventListener("submit", function (ev) {
        ev.preventDefault();
        var f = form.querySelector("input,textarea"), txt = f.value.trim(); if (!txt) return;
        blase(txt, "ich"); f.value = "";
        var t = document.createElement("div"); t.className = "blase blase--ki blase--tippt"; t.innerHTML = "<i></i><i></i><i></i>"; verlauf.appendChild(t);
        var antwort = window.KIT_ANTWORT ? window.KIT_ANTWORT(txt) : new Promise(function (r) { setTimeout(function () { r("(Hier erscheint die Antwort – KIT_ANTWORT in der Seite anschließen.)"); }, 900); });
        Promise.resolve(antwort).then(function (a) { t.remove(); blase(a, "ki"); });
      });
    });

    /* Arbeitsansicht: Eintrag wählen → Ereignis "kit:auswahl" */
    document.querySelectorAll(".geteilt").forEach(function (g) {
      g.addEventListener("click", function (ev) {
        var e = ev.target.closest(".eintrag"), z = ev.target.closest(".zurueck");
        if (z) { g.classList.remove("zeigt-detail"); return; }
        if (!e) return;
        g.querySelectorAll(".eintrag").forEach(function (x) { x.setAttribute("aria-selected", x === e ? "true" : "false"); });
        g.classList.add("zeigt-detail");
        g.dispatchEvent(new CustomEvent("kit:auswahl", { detail: e.dataset, bubbles: true }));
      });
    });
  });

  window.Kit = { monogramm: monogramm, initialen: initialen, setzeModus: setzeModus };
})();

/* =====================================================================
   Baustein ZWEI-FENSTER (Airlock) · window.AIRLOCK
   Oben das Eingabefeld, darunter die Tür (Entscheid, Zähler, Dauer,
   Release, Stimme, Rückweg-Warnung), darunter zwei Fenster:
   links "What the cloud saw", rechts "What stays in the building".
   Der Baustein baut sein Innenleben selbst in jedes leere .zweifenster.
   Füllen: AIRLOCK.zeige({...}); Klick auf Release feuert "airlock:freigabe".
   Sicherheit: jeder fremde Text geht nur über textContent / createTextNode
   in die Seite, nie über innerHTML. Die einzigen innerHTML-Stellen setzen
   feste SVG-Zeichen aus diesem Code.
   ===================================================================== */
(function () {
  "use strict";
  var ART = { name: "Name", geburtsdatum: "Date of birth", adresse: "Address", telefon: "Phone",
    email: "Email", kennzeichen: "ID number", indirekt: "Indirect", sonstiges: "Other" };
  var WEG = {
    bleibt:    { wort: "STAYS",   unter: "Nothing left the building.",          zeichen: "stopp" },
    bereinigt: { wort: "CLEANED", unter: "Names replaced before anything went out.", zeichen: "halb" },
    frei:      { wort: "AS IS",   unter: "Nothing sensitive found.",            zeichen: "pfeil" }
  };
  /* Feste Zeichen, kein fremder Text darin. Form trägt die Bedeutung mit:
     Kreis mit Balken = gesperrt, halber Kreis = teilweise, Pfeil = durch. */
  var SVG = {
    stopp: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M5.6 18.4 18.4 5.6" stroke="currentColor" stroke-width="2.6"/></svg>',
    halb:  '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2.6"/><path d="M12 3a9 9 0 0 1 0 18Z" fill="currentColor"/></svg>',
    pfeil: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12h15M12 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
  };

  var A = window.AIRLOCK = {
    /* Muster für Platzhalter-Marken. Format bestimmt Jarvis' Code; hier nur
       das Hervorheben. Standard: ⟦…⟧, z. B. ⟦NAME_1⟧. Ersetzen mit einer
       RegExp MIT g-Flag, z. B. AIRLOCK.markenMuster = /\[\[P\d+\]\]/g */
    markenMuster: /⟦[^⟦⟧\n]{1,40}⟧/g,
    zeige: zeige,
    letzte: null
  };
  var letzteFreigabe = null;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }
  function muster() {
    var m = A.markenMuster;
    if (!(m instanceof RegExp)) m = new RegExp(String(m), "g");
    if (!m.global) m = new RegExp(m.source, m.flags + "g");
    m.lastIndex = 0; return m;
  }
  function marken(text) { return String(text || "").match(muster()) || []; }
  function personTag(p) {
    if (p == null || p === "") return "";
    return /^\d+$/.test(String(p)) ? "P" + p : String(p);
  }

  /* Text in Stücke zerlegen: [{text, treffer}] ohne Überlappung, früheste zuerst. */
  function stuecke(text, treffer) {
    treffer.sort(function (a, b) { return a.von - b.von || b.bis - a.bis; });
    var aus = [], pos = 0;
    treffer.forEach(function (t) {
      if (t.von < pos) return;                     // überlappt: weglassen
      if (t.von > pos) aus.push({ text: text.slice(pos, t.von) });
      aus.push({ text: text.slice(t.von, t.bis), treffer: t });
      pos = t.bis;
    });
    if (pos < text.length) aus.push({ text: text.slice(pos) });
    return aus;
  }
  /* Platzhalter-Marken hervorheben (linkes Fenster, Cloud-Antwort). */
  function malMarken(ziel, text) {
    ziel.textContent = "";
    text = String(text || ""); var t = [], m, re = muster();
    while ((m = re.exec(text))) { if (!m[0]) { re.lastIndex++; continue; } t.push({ von: m.index, bis: m.index + m[0].length }); }
    stuecke(text, t).forEach(function (s) {
      ziel.appendChild(s.treffer ? el("span", "zweifenster__marke", s.text) : document.createTextNode(s.text));
    });
  }
  /* Fundstellen wörtlich suchen (alle Vorkommen) und markieren. */
  function malFunde(ziel, text, merkmale, mitEtikett) {
    ziel.textContent = "";
    text = String(text || ""); var t = [];
    (merkmale || []).forEach(function (mk) {
      var such = String(mk.text || ""); if (!such) return;
      var i = text.indexOf(such);
      while (i !== -1) { t.push({ von: i, bis: i + such.length, mk: mk }); i = text.indexOf(such, i + such.length); }
    });
    stuecke(text, t).forEach(function (s) {
      if (!s.treffer) { ziel.appendChild(document.createTextNode(s.text)); return; }
      var mk = s.treffer.mk, f = el("mark", "zweifenster__fund", s.text);
      f.setAttribute("data-art", mk.art || "sonstiges");
      if (mitEtikett) {
        var e = el("span", "zweifenster__etikett",
          (ART[mk.art] || ART.sonstiges) + (personTag(mk.person) ? " · " + personTag(mk.person) : ""));
        f.appendChild(e);
      }
      ziel.appendChild(f);
    });
    return t.length;
  }

  function baue(wurzel) {
    if (wurzel._zf) return wurzel._zf;
    wurzel.textContent = "";
    var z = {};
    /* Eingang */
    var form = el("form", "zweifenster__eingang");
    var id = "zf-feld-" + Math.random().toString(36).slice(2, 8);
    var lab = el("label", "beschriftung", "What your team typed"); lab.htmlFor = id;
    z.feld = el("textarea", "feld zweifenster__feld"); z.feld.id = id; z.feld.rows = 3;
    z.feld.placeholder = "Type a question for the AI assistant…";
    var reihe = el("div", "reihe");
    var pruef = el("button", "knopf", "Check"); pruef.type = "submit";
    reihe.appendChild(pruef);
    reihe.appendChild(el("span", "leise", "Checked by a small model inside the building before anything goes out."));
    form.appendChild(lab); form.appendChild(z.feld); form.appendChild(reihe);
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      wurzel.dispatchEvent(new CustomEvent("airlock:pruefen", { detail: { eingang: z.feld.value }, bubbles: true }));
    });

    /* Tür */
    var tuer = el("div", "zweifenster__tuer");
    z.urteil = el("div", "zweifenster__urteil"); z.urteil.setAttribute("role", "status"); z.urteil.setAttribute("aria-live", "polite");
    z.zeichen = el("span", "zweifenster__zeichen");
    var uText = el("span", "zweifenster__urteiltext");
    z.wort = el("span", "zweifenster__wort"); z.unter = el("span", "zweifenster__unter");
    uText.appendChild(z.wort); uText.appendChild(z.unter);
    z.urteil.appendChild(z.zeichen); z.urteil.appendChild(uText);
    var zahlen = el("div", "zweifenster__zahlen");
    z.zaehler = el("span", "zweifenster__zaehler"); z.dauer = el("span", "zweifenster__dauer");
    zahlen.appendChild(z.zaehler); zahlen.appendChild(z.dauer);
    z.knopf = el("button", "knopf knopf--gross zweifenster__freigabe", "Release"); z.knopf.type = "button";
    z.knopf.addEventListener("click", function () {
      var d = A.letzte; if (!d || d.entscheidung === "bleibt") return;
      letzteFreigabe = String(d.hinaus || "");
      z.knopf.disabled = true; z.knopf.textContent = "Released ✓";
      z.wartet.textContent = "Released by you. Waiting for the cloud answer…";
      wurzel.dispatchEvent(new CustomEvent("airlock:freigabe", { bubbles: true,
        detail: { entscheidung: d.entscheidung, hinaus: d.hinaus, anzahl: (d.merkmale || []).length, zeit: Date.now() } }));
    });
    z.wartet = el("span", "zweifenster__wartet leise");
    var knopfZeile = el("div", "zweifenster__knopfzeile"); knopfZeile.appendChild(z.knopf); knopfZeile.appendChild(z.wartet);
    tuer.appendChild(z.urteil); tuer.appendChild(zahlen); tuer.appendChild(knopfZeile);

    /* Stimme: eine eigene Zeile. Siehe Begründung in zeige(). */
    z.stimme = el("p", "zweifenster__stimme");
    z.stimme.appendChild(el("b", null, "Voice says: "));
    z.stimmeText = el("span"); z.stimme.appendChild(z.stimmeText);

    /* Rückweg-Warnzeile */
    z.warnung = el("div", "zweifenster__warnung"); z.warnung.setAttribute("role", "alert");

    /* Zwei Fenster */
    var fenster = el("div", "zweifenster__fenster");
    var li = el("section", "zweifenster__seite zweifenster__seite--cloud");
    var liKopf = el("div", "zweifenster__kopf");
    liKopf.appendChild(el("h3", null, "What the cloud saw")); z.liAbz = el("span", "abzeichen"); liKopf.appendChild(z.liAbz);
    li.appendChild(liKopf);
    z.liGesendet = el("div", "zweifenster__zwischen", "Sent"); li.appendChild(z.liGesendet);
    z.hinaus = el("div", "zweifenster__text");
    z.leer = el("div", "leer zweifenster__leer");
    z.leer.appendChild(el("span", "zweifenster__leerzeichen")); z.leer.firstChild.innerHTML = SVG.stopp;
    z.leer.appendChild(el("strong", null, "Nothing left the building"));
    z.leer.appendChild(el("span", "leise", "The cloud saw nothing of this request."));
    li.appendChild(z.hinaus); li.appendChild(z.leer);
    z.liAntwortTitel = el("div", "zweifenster__zwischen", "Cloud replied");
    z.antwortCloud = el("div", "zweifenster__text zweifenster__text--antwort");
    li.appendChild(z.liAntwortTitel); li.appendChild(z.antwortCloud);

    var re = el("section", "zweifenster__seite zweifenster__seite--haus");
    var reKopf = el("div", "zweifenster__kopf");
    reKopf.appendChild(el("h3", null, "What stays in the building")); reKopf.appendChild(el("span", "abzeichen", "local only"));
    re.appendChild(reKopf);
    re.appendChild(el("div", "zweifenster__zwischen", "Original"));
    z.original = el("div", "zweifenster__text");
    re.appendChild(z.original);
    z.liste = el("ul", "zweifenster__liste");
    re.appendChild(z.liste);
    re.appendChild(el("div", "zweifenster__zwischen", "Answer, names restored in the building"));
    z.antwortHaus = el("div", "zweifenster__text zweifenster__text--antwort");
    re.appendChild(z.antwortHaus);

    fenster.appendChild(li); fenster.appendChild(re);
    wurzel.appendChild(form); wurzel.appendChild(tuer); wurzel.appendChild(z.stimme);
    wurzel.appendChild(z.warnung); wurzel.appendChild(fenster);
    wurzel._zf = z; return z;
  }

  function zeige(d, wurzel) {
    d = d || {};
    wurzel = wurzel || document.querySelector(".zweifenster");
    if (!wurzel) throw new Error("AIRLOCK.zeige: kein .zweifenster in der Seite");
    var z = baue(wurzel);
    var weg = WEG[d.entscheidung] ? d.entscheidung : "bleibt";   // Unbekannt = sicherer Weg
    var mk = Array.isArray(d.merkmale) ? d.merkmale : [];
    var hinaus = weg === "bleibt" ? "" : String(d.hinaus != null ? d.hinaus : d.eingang || "");
    var gibtAus = weg !== "bleibt";
    /* Explizites freigegeben:false (Server: gesendet:false) schlägt den gemerkten Klick. */
    var frei = gibtAus && (d.freigegeben === true || (d.freigegeben !== false && letzteFreigabe !== null && letzteFreigabe === hinaus));
    var abgewiesen = gibtAus && !frei && d.freigegeben === false;
    /* d.fehler: Cloud-Aufruf gescheitert, nothing came back. Der Satz kommt vom Server und sagt, ob der
       maskierte Text hinausging; ohne ihn bleibt "nothing was sent" stehen. */
    var fehl = abgewiesen && d.fehler ? String(d.fehler) : "";
    A.letzte = { entscheidung: weg, hinaus: hinaus, merkmale: mk };
    wurzel.setAttribute("data-weg", weg);
    wurzel.toggleAttribute("data-wartet", gibtAus && !frei);
    if (!frei) letzteFreigabe = null;

    z.feld.value = String(d.eingang || "");

    /* Tür */
    z.zeichen.innerHTML = SVG[WEG[weg].zeichen];
    z.wort.textContent = WEG[weg].wort;
    z.unter.textContent = WEG[weg].unter;
    var n = mk.length;
    z.zaehler.textContent = weg === "bleibt"
      ? (n === 1 ? "1 item found, nothing sent" : n + " items found, nothing sent")
      : (n === 1 ? "1 item held back" : n + " items held back");
    z.dauer.textContent = typeof d.dauerMs === "number" ? "checked in " + Math.round(d.dauerMs) + " ms" : "";
    z.knopf.hidden = !gibtAus;
    z.knopf.disabled = frei;
    z.knopf.textContent = frei ? "Released ✓" : "Release";
    z.wartet.textContent = !gibtAus ? "Nothing to release."
      : frei ? "Released by you." : fehl ? fehl
      : abgewiesen ? "Release did not go through: nothing was sent. See the warning."
      : "Nothing has been sent yet. Review the left window, then release.";

    /* Linkes Fenster: was hinausging (oder hinausginge) */
    z.hinaus.hidden = !gibtAus; z.leer.hidden = gibtAus;
    z.liAbz.className = "abzeichen" + (gibtAus && !frei ? " abzeichen--mittel" : "");
    z.liAbz.textContent = !gibtAus ? "nothing sent" : frei ? "sent" : fehl ? "no answer" : abgewiesen ? "not sent" : "not sent yet";
    z.liGesendet.textContent = !gibtAus ? "Sent" : frei ? "Sent" : fehl ? "Cloud call failed" : abgewiesen ? "Not sent" : "Would go out after your release";
    if (gibtAus) malMarken(z.hinaus, hinaus); else { z.hinaus.textContent = ""; z.antwortCloud.textContent = ""; }
    z.liAntwortTitel.hidden = z.antwortCloud.hidden = !gibtAus;
    if (frei && d.antwortCloud) malMarken(z.antwortCloud, d.antwortCloud);
    else z.antwortCloud.textContent = frei ? "Waiting for the cloud answer…"
      : fehl ? "Cloud call failed: nothing came back." : "Appears after you release.";
    z.antwortCloud.classList.toggle("zweifenster__text--wartet", !(frei && d.antwortCloud));

    /* Rechtes Fenster: Original mit Fundstellen + Liste + Antwort im Haus */
    malFunde(z.original, d.eingang, mk, true);
    z.liste.textContent = "";
    mk.forEach(function (m) {
      var li = el("li");
      li.appendChild(el("span", "zweifenster__etikett", (ART[m.art] || ART.sonstiges) + (personTag(m.person) ? " · " + personTag(m.person) : "")));
      li.appendChild(document.createTextNode(" " + String(m.text || "")));
      if (String(d.eingang || "").indexOf(String(m.text || "")) === -1) li.appendChild(el("span", "zweifenster__nichtgefunden", " (not found verbatim)"));
      z.liste.appendChild(li);
    });
    z.liste.hidden = !mk.length;
    if (!gibtAus) {
      z.antwortHaus.textContent = d.antwortHaus ? String(d.antwortHaus) : "No cloud answer. This request is handled inside the building.";
      z.antwortHaus.classList.toggle("zweifenster__text--wartet", !d.antwortHaus);
    } else if (frei && d.antwortHaus) {
      malFunde(z.antwortHaus, d.antwortHaus, mk, false);
      z.antwortHaus.classList.remove("zweifenster__text--wartet");
    } else {
      z.antwortHaus.textContent = "Appears after the answer comes back.";
      z.antwortHaus.classList.add("zweifenster__text--wartet");
    }

    /* Rückweg: jede Marke muss genau einmal zurückkommen. Was der Code von
       Jarvis meldet (d.warnungen), steht immer da. Zusätzlich prüft der
       Baustein selbst, was er sehen kann: Marken, die nach dem Zurücksetzen
       noch im Haus-Text stehen, und Marken in der Cloud-Antwort, die nie
       hinausgingen. Lieber eine sichtbare Warnung als ein stiller Fehler. */
    var warn = (Array.isArray(d.warnungen) ? d.warnungen : []).map(String);
    if (frei && d.antwortHaus) {
      var rest = marken(d.antwortHaus);
      if (rest.length) warn.push(rest.length + " placeholder(s) not restored: " + rest.join(", "));
    }
    if (frei && d.antwortCloud) {
      var raus = marken(hinaus);
      marken(d.antwortCloud).forEach(function (m) {
        if (raus.indexOf(m) === -1) warn.push("Cloud answer contains a placeholder that never went out: " + m);
      });
    }

    /* Stimme: Die Sprachausgabe ist ein Cloud-Dienst. Was sie spricht, verlässt
       das Haus. Deshalb spricht sie NIE den zurückgesetzten Text mit echten
       Namen (antwortHaus), sondern nur die Platzhalter-Fassung oder eine
       Statusmeldung. Der Baustein erzwingt das: enthält d.stimme eine
       Fundstelle wörtlich, wird sie verworfen, durch die Statusmeldung
       ersetzt und eine Warnung gezeigt. */
    var status = !gibtAus ? "Request kept in the building. Nothing was sent."
      : fehl ? fehl
      : abgewiesen ? "Release did not go through. Nothing was sent."
      : !frei ? "Waiting for your release."
      : weg === "bereinigt" ? (n === 1 ? "One item held back, answer released." : wortZahl(n) + " items held back, answer released.")
      : "Answer released.";
    /* Vor der Freigabe spricht die Stimme nur den Status, nie eine Antwort. */
    var stimme = (frei || !gibtAus) && d.stimme != null && String(d.stimme).trim() ? String(d.stimme) : status;
    var leck = mk.some(function (m) { var t = String(m.text || "").trim(); return t && stimme.toLowerCase().indexOf(t.toLowerCase()) !== -1; });
    if (leck) { warn.push("Voice text contained an item from the building. Replaced by a status message."); stimme = status; }
    z.stimmeText.textContent = stimme;

    z.warnung.textContent = "";
    z.warnung.className = "zweifenster__warnung" + (warn.length ? " zweifenster__warnung--an" : "");
    if (warn.length) {
      z.warnung.appendChild(el("strong", null, "⚠ Return path check: "));
      warn.forEach(function (w, i) { if (i) z.warnung.appendChild(document.createTextNode(" · ")); z.warnung.appendChild(document.createTextNode(w)); });
    } else if (frei && weg === "bereinigt" && d.antwortHaus) {
      z.warnung.appendChild(el("span", "zweifenster__ok", "✓ Return path checked: all placeholders restored."));
    }
    return { weg: weg, freigegeben: frei, warnungen: warn };
  }
  function wortZahl(n) {
    var w = ["Zero","One","Two","Three","Four","Five","Six","Seven","Eight","Nine","Ten","Eleven","Twelve"];
    return w[n] || String(n);
  }

  /* Leere .zweifenster beim Laden aufbauen (leerer Grundzustand). */
  function start() { document.querySelectorAll(".zweifenster").forEach(function (w) { if (!w._zf) baue(w); }); }
  document.readyState !== "loading" ? start() : document.addEventListener("DOMContentLoaded", start);
})();
