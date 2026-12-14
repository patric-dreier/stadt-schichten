/* stadt-schichten: Zaehlung der Nutzung (Umami).
   Haengt sich von AUSSEN an die Seite: das Hauptskript stadt-schichten.js bleibt unberuehrt.
   Gelesen werden nur Dinge, die das Hauptskript ohnehin ins Markup schreibt
   (data-k der Bilder, clipPath, Klasse ss-voll, Element .ssx-mosaik) sowie Klicks.
   Gemessen wird Verhalten, nie Personen: keine Cookies, keine Kennungen, keine Freitexte.
   Ohne geladenes Umami-Skript passiert nichts, die Seite laeuft unveraendert weiter. */
(function () {
  if (window.__ssZaehlung) return;
  window.__ssZaehlung = true;

  /* ---- Versand. Events vor dem Laden von Umami warten kurz in der Schlange. ---- */
  var warte = [];
  function ev(name, daten) {
    try {
      if (window.umami && window.umami.track) { window.umami.track(name, daten || {}); return; }
      if (warte.length < 40) warte.push([name, daten || {}]);
    } catch (e) {}
  }
  (function spuele() {
    if (window.umami && window.umami.track) {
      while (warte.length) { var e = warte.shift(); try { window.umami.track(e[0], e[1]); } catch (x) {} }
      return;
    }
    if (performance.now() < 20000) setTimeout(spuele, 500);
  })();

  function geraet() { return window.matchMedia('(max-width: 767px)').matches ? 'handy' : 'desktop'; }
  function klemm(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function amEnde(fn) {
    /* Nur beim wirklichen Verlassen der Seite, nicht beim Tabwechsel. Sonst meldet ein Blick
       in einen anderen Tab einen Abbruch, obwohl der Besuch danach weitergeht und sogar
       vollendet wird. Die Uhr pausiert bei verdecktem Tab ohnehin (siehe takt).
       Preis dafuer: Besuche, bei denen das Handy die Seite ohne pagehide verwirft, fehlen. */
    var ab = false;
    window.addEventListener('pagehide', function () { if (ab) return; ab = true; try { fn(); } catch (e) {} });
  }
  function slug(el, i) {
    var a = el.tagName === 'A' ? el : el.querySelector('a[href]');
    var h = (a && a.getAttribute('href')) || '';
    return h.split('?')[0].split('/').filter(Boolean).pop() || ('ort-' + (i + 1));
  }

  /* ---- Wortmarke, Sprung zur Ortsliste, Links nach draussen ---- */
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest && e.target.closest('a');
    if (!a) return;
    var h = a.getAttribute('href') || '';
    if (h === '#orte') { ev('sprung-zu-orten', { geraet: geraet() }); return; }
    if (h === '/' || /ss-wort|wortmarke|logo/i.test(a.className || '')) { ev('logo-geklickt', { von: location.pathname }); return; }
    if (/^https?:/i.test(h) && a.hostname && a.hostname !== location.hostname) ev('ausgang', { ziel: (a.hostname + a.pathname).slice(0, 120) });
  }, true);

  /* ---- Startseite: welche Orte werden gemustert, welcher geoeffnet, wie weit wird gescrollt ---- */
  function startseite() {
    var orte = [].slice.call(document.querySelectorAll('.ss-ort'));
    if (!orte.length || orte[0].getAttribute('data-ssz')) return;
    var tief = 0, t0 = performance.now();
    orte.forEach(function (o, i) {
      o.setAttribute('data-ssz', '1');
      var uhr = 0, gezaehlt = false;
      o.addEventListener('pointerenter', function (e) {
        if (e.pointerType !== 'mouse' || gezaehlt) return;
        uhr = setTimeout(function () { gezaehlt = true; ev('ort-gemustert', { ort: slug(o, i), position: i + 1 }); }, 1200);
      });
      o.addEventListener('pointerleave', function () { clearTimeout(uhr); });
      o.addEventListener('click', function () { ev('projekt-geoeffnet', { ort: slug(o, i), position: i + 1, geraet: geraet() }); });
    });
    if (window.IntersectionObserver) {
      var beo = new IntersectionObserver(function (ein) {
        for (var k = 0; k < ein.length; k++) {
          if (!ein[k].isIntersecting) continue;
          var i = orte.indexOf(ein[k].target);
          if (i + 1 > tief) tief = i + 1;
        }
      }, { threshold: 0.4 });
      orte.forEach(function (o) { beo.observe(o); });
    }
    amEnde(function () {
      if (!tief) return;
      ev('uebersicht-tiefe', {
        tiefster_ort: tief, anteil: Math.round(tief / orte.length * 100),
        sekunden: Math.round((performance.now() - t0) / 1000), geraet: geraet()
      });
    });
  }

  /* ---- Projektseite: die Zeitreise ---- */
  function reise() {
    var sec = document.querySelector('[data-ss="reise"]');
    if (!sec || sec.getAttribute('data-ssz')) return;
    var lis = sec.querySelectorAll('[data-ss="schichten"] li');
    if (lis.length < 2) return;
    var bildAlt = sec.querySelector('[data-ss="alt"]'), bildNeu = sec.querySelector('[data-ss="neu"]');
    if (!bildAlt || !bildNeu) return;
    sec.setAttribute('data-ssz', '1');

    var jahre = [].map.call(lis, function (li) { return parseInt(li.getAttribute('data-jahr'), 10); })
      .filter(function (y) { return y; }).sort(function (a, b) { return a - b; });
    var letzte = jahre.length - 1;
    var ORT = (sec.getAttribute('data-ort') || '').split(',')[0] ||
      decodeURIComponent(location.pathname.split('/').filter(Boolean).pop() || '');

    /* Fortschritt: am Schreibtisch aus der Scrollposition (wie im Hauptskript gerechnet),
       am Handy aus dem Bildindex plus dem Stand der Schnittkante (clipPath). */
    function fortschritt() {
      if (!document.documentElement.classList.contains('ss-lock')) {
        var oben = sec.getBoundingClientRect().top + window.scrollY, hub = sec.offsetHeight - window.innerHeight;
        return klemm((window.scrollY - oben) / Math.max(1, hub) * letzte, 0, letzte);
      }
      var i = parseInt(bildAlt.getAttribute('data-k'), 10); if (!(i >= 0)) i = 0;
      var m = /([\d.]+)%\s*\)/.exec(bildNeu.style.clipPath || '');
      return klemm(i + (m ? 1 - parseFloat(m[1]) / 100 : 0), 0, letzte);
    }

    var an = false, hoch = 0, jx = 0, m25 = 0, m50 = 0, m75 = 0, voll = false, umkehr = false,
        verweil = [], stempel = 0, t0 = 0, mosaikGezaehlt = false, vollGezaehlt = false;

    function marke(q) {
      if (q === 25) { if (m25) return; m25 = 1; } else if (q === 50) { if (m50) return; m50 = 1; } else { if (m75) return; m75 = 1; }
      ev('zeitreise-marke', { ort: ORT, anteil: q, jahr: jahre[jx] });
    }
    function takt() {
      if (document.visibilityState !== 'visible') { stempel = 0; return; }
      var now = performance.now(), p = fortschritt(), neu = Math.round(p);
      if (!t0) t0 = now;
      if (an && stempel) verweil[jx] = (verweil[jx] || 0) + (now - stempel);   /* erst ab Reisebeginn, sonst gewinnt immer das Startjahr */
      stempel = now; jx = klemm(neu, 0, letzte);
      if (!an && p > 0.15) { an = true; ev('zeitreise-gestartet', { ort: ORT, jahre: jahre.length, geraet: geraet() }); }
      var anteil = letzte > 0 ? p / letzte : 0;
      if (anteil >= 0.25) marke(25);
      if (anteil >= 0.5) marke(50);
      if (anteil >= 0.75) marke(75);
      if (!voll && p >= letzte - 0.03) {
        voll = true;
        ev('zeitreise-vollendet', { ort: ORT, jahre: jahre.length, sekunden: Math.round((now - t0) / 1000), geraet: geraet() });
      }
      if (p > hoch) hoch = p;
      else if (!umkehr && hoch >= 2 && p < hoch - 1) { umkehr = true; ev('jahr-zurueck', { ort: ORT, jahr: jahre[jx], geraet: geraet() }); }
    }
    var uhr = setInterval(function () { if (sec.isConnected) takt(); else clearInterval(uhr); }, 150);
    window.addEventListener('scroll', takt, { passive: true });

    /* Vollbild und Mosaik: beide aendern das Markup, das genuegt zum Mitzaehlen */
    new MutationObserver(function () {
      if (!vollGezaehlt && sec.classList.contains('ss-voll')) {
        vollGezaehlt = true; ev('vollbild', { ort: ORT, jahr: jahre[jx], geraet: geraet() });
      }
      if (!mosaikGezaehlt && sec.querySelector('.ssx-mosaik')) {
        mosaikGezaehlt = true; ev('mosaik-geoeffnet', { ort: ORT, jahr: jahre[jx], geraet: geraet() });
      }
    }).observe(sec, { attributes: true, attributeFilter: ['class'], childList: true });

    amEnde(function () {
      if (!an) return;
      var now = performance.now();
      if (stempel) { verweil[jx] = (verweil[jx] || 0) + (now - stempel); stempel = 0; }
      if (!voll) ev('zeitreise-verlassen', {
        ort: ORT, jahr: jahre[jx], anteil: Math.round(hoch / Math.max(1, letzte) * 100),
        sekunden: Math.round((now - t0) / 1000), geraet: geraet()
      });
      var best = -1, bw = 0, k;
      for (k = 0; k <= letzte; k++) if ((verweil[k] || 0) > bw) { bw = verweil[k]; best = k; }
      if (best >= 0 && bw > 1500) ev('jahr-gehalten', { ort: ORT, jahr: jahre[best], sekunden: Math.round(bw / 1000) });
    });
  }

  function boot() { startseite(); reise(); }
  new MutationObserver(boot).observe(document.documentElement, { childList: true, subtree: true });
  boot();
})();
