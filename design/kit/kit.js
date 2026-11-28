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
      el.innerHTML = monogramm({ name: P.name, farbe: farbe("--c-primaer"), schrift: farbe("--c-primaer-text"), form: P.logoForm });
      el.style.background = "transparent";
    });

    /* Hell/Dunkel-Knopf */
    document.querySelectorAll("[data-modus-knopf]").forEach(function (b) {
      b.addEventListener("click", function () {
        setzeModus(html.getAttribute("data-modus") === "dunkel" ? "hell" : "dunkel");
        document.querySelectorAll(".marke__logo[data-auto]").forEach(function (el) {
          el.innerHTML = monogramm({ name: P.name, farbe: farbe("--c-primaer"), schrift: farbe("--c-primaer-text"), form: P.logoForm });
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
