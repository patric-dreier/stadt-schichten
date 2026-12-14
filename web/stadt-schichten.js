/* stadt-schichten: Startseite (Titel, Sprung zur Liste) und Projektseite (Zeitreise, Vollbild, Mosaik).
   Desktop: neues Jahr kommt von rechts an der Schnittkante herein; das aktuelle Jahr wird weggeschoben und sammelt sich links.
   Handy: Bild hochkant, neues Jahr von unten, der Finger steuert (feste Buehne, keine springenden Browserleisten).
   Die Jahrgaenge kommen aus der Liste [data-ss="schichten"] li (CMS "Zeitschichten"). */
(function () {
  if (window.__ss2) return;
  window.__ss2 = true;
  var STEP_VH = 80, PX_PRO_JAHR = 0.26, TRAEGHEIT = 220, HALT = 0.12, MAGNET = 0.35, MAGNET_R = 180;
  var wurzel = document.documentElement;
  var X = '<svg viewBox="0 0 61.12 61.12" aria-hidden="true"><path d="M60.06 1.06 1.06 60.06M1.06 1.06 60.06 60.06" fill="none" stroke="currentColor" stroke-width="3"/></svg>';

  function clamp(v, a, b) { return Math.min(b, Math.max(a, v)); }
  function neu(tag, cls) { var e = document.createElement(tag); if (cls) e.className = cls; return e; }
  function knopfX(name) { var b = neu('button', 'ssx-x'); b.type = 'button'; b.setAttribute('aria-label', name); b.innerHTML = X; return b; }

  /* Smoothscroll (nur breite Fenster) */
  function lenisLaden(los) {
    if (window.Lenis) return los();
    var s = document.getElementById('ss-lenis');
    if (!s) {
      s = neu('script'); s.id = 'ss-lenis'; s.src = 'https://cdn.jsdelivr.net/npm/lenis@1.3.4/dist/lenis.min.js';
      document.head.appendChild(s);
    }
    s.addEventListener('load', los);
  }
  function lenisAn(cb) {   /* Projektseite: senkrecht, ganzes Fenster */
    lenisLaden(function () {
      if (window.matchMedia('(max-width: 767px)').matches || !document.querySelector('[data-ss="reise"]')) return;
      if (!window.__ssLenis) window.__ssLenis = new window.Lenis({ autoRaf: true, lerp: 0.085, wheelMultiplier: 0.9 });
      if (cb) window.__ssLenis.on('scroll', cb);
    });
  }

  /* "Spreebogen, Berlin-Tiergarten" -> SPREEBOGEN—berlin-tiergarten; "mit" bleibt klein */
  function titel(el) {
    var t = el.textContent.trim();
    if (el.getAttribute('data-fmt') || !t || t.charAt(0) === '$') return;
    el.setAttribute('data-fmt', '1');
    var i = t.indexOf(', ');
    function span(s, klein) { var e = neu('span'); e.textContent = s; if (klein) e.style.textTransform = 'lowercase'; el.appendChild(e); }
    el.textContent = '';
    (i < 0 ? t : t.slice(0, i)).split(/\b(mit)\b/).forEach(function (s) { if (s) span(s, s === 'mit'); });
    if (i >= 0) { el.appendChild(document.createTextNode('—')); el.appendChild(neu('wbr')); span(t.slice(i + 2), true); }
  }

  var seite = null;   /* die laufende Startseite */

  /* Startseite: ab 768 px liegen die Orte nebeneinander. Mausrad und Trackpad bewegen die Seite quer. */
  function start(sec) {
    sec.setAttribute('data-ss-init', '1');
    var breit = window.matchMedia('(min-width: 768px)'), len = null;
    function stopp() { if (len) { len.destroy(); len = null; } }
    function lauf() {
      if (!breit.matches) return stopp();
      if (window.__ssLenis) { window.__ssLenis.destroy(); window.__ssLenis = null; }
      lenisLaden(function () {
        if (len || !breit.matches || !sec.isConnected) return;
        len = new window.Lenis({ wrapper: sec, content: sec.querySelector('.ss-orte'), orientation: 'horizontal', gestureOrientation: 'both', autoRaf: true, lerp: 0.085, wheelMultiplier: 0.9 });
      });
    }
    function gehe(x) {
      x = clamp(x, 0, sec.scrollWidth - sec.clientWidth);
      if (len) len.scrollTo(x); else sec.scrollTo({ left: x, behavior: 'smooth' });
    }
    function mitte(z) { return z.getBoundingClientRect().left - sec.getBoundingClientRect().left + sec.scrollLeft - (sec.clientWidth - z.offsetWidth) / 2; }
    function rad(e) {   /* Ersatz, falls Lenis nicht laedt */
      if (len || !breit.matches || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      e.preventDefault(); sec.scrollLeft += e.deltaY;
    }
    function taste(e) {
      if (!breit.matches || e.altKey || e.metaKey || e.ctrlKey) return;
      var d = { ArrowRight: 1, ArrowDown: 1, PageDown: 1, ' ': 1, ArrowLeft: -1, ArrowUp: -1, PageUp: -1 }[e.key];
      if (d && e.shiftKey && e.key === ' ') d = -1;
      if (e.key === 'Home') gehe(0);
      else if (e.key === 'End') gehe(sec.scrollWidth);
      else if (d) {
        var x = len ? len.targetScroll : sec.scrollLeft;
        var halte = [0].concat(Array.prototype.map.call(sec.querySelectorAll('.ss-ort'), mitte));
        var weiter = halte.filter(function (h) { return d > 0 ? h > x + 10 : h < x - 10; });
        if (weiter.length) gehe(d > 0 ? weiter[0] : weiter[weiter.length - 1]);
      } else return;
      e.preventDefault();
    }
    var a = sec.querySelector('a[href="#orte"]');
    if (a) a.addEventListener('click', function (e) {
      var z = sec.querySelector('.ss-ort');
      if (!z) return;
      e.preventDefault(); e.stopPropagation();
      if (breit.matches) return gehe(mitte(z));
      var off = -Math.max(64, window.innerWidth * 135 / 1728);
      window.scrollTo({ top: z.getBoundingClientRect().top + window.scrollY + off, behavior: 'smooth' });
    });
    sec.addEventListener('wheel', rad, { passive: false });
    window.addEventListener('keydown', taste);
    breit.addEventListener('change', lauf);
    seite = { sec: sec, weg: function () { stopp(); window.removeEventListener('keydown', taste); breit.removeEventListener('change', lauf); } };
    lauf();
  }

  function reise(sec) {
    var J = Array.prototype.map.call(sec.querySelectorAll('[data-ss="schichten"] li'), function (li) {
      return [parseInt(li.getAttribute('data-jahr'), 10), li.getAttribute('data-src')];
    }).filter(function (y) { return y[0] && y[1]; }).sort(function (a, b) { return a[0] - b[0]; });
    if (J.length < 2) return;
    sec.setAttribute('data-ss-init', '1');
    var q = function (s) { return sec.querySelector('[data-ss="' + s + '"]'); };
    var bild = q('bild'), imgAlt = q('alt'), imgNeu = q('neu'), text = q('text'), buehne = sec.querySelector('.ss-stage');
    var knopfM = sec.querySelector('[data-ss-btn="mosaik"]'), knopfV = sec.querySelector('[data-ss-btn="voll"]');
    var ORT = (sec.getAttribute('data-ort') || '').split(',')[0];
    var mitte = q('mitte');
    if (mitte) mitte.textContent = mitte.textContent.replace(/^Mitte\s+/, '');

    /* je Jahr eine grosse Marke (aktuell / neu) und eine kleine (vergangen), damit weich ueberblendet werden kann */
    var marks = J.map(function (y) {
      function el(cls, html) {
        var m = neu('div', cls);
        m.setAttribute('aria-hidden', 'true'); m.innerHTML = html; m.style.opacity = '0';
        buehne.appendChild(m);
        return m;
      }
      return {
        g: el('sm', '<i class="sm-i"></i><i class="sm-m"></i><i class="sm-a"></i><b class="sm-j">' + y[0] + '</b>'),
        k: el('sm klein', '<i class="sm-kl"></i><b class="sm-kj">' + y[0] + '</b>')
      };
    });
    var zu = knopfX('Vollbild schließen');
    buehne.appendChild(zu);

    var mq = window.matchMedia('(max-width: 767px)'), mobil = null, voll = false, offen = null, tot = false;
    var vz = { ziel: 0, ist: 0, v: 0, drag: false, y: 0, mt: 0, t: 0, raf: 0 };   /* Handy: virtueller Scrollfortschritt */
    var cache = {}, shownA = -1, shownB = -1, wJahr = 40, hJahr = 30, mausX = null, mag = 0, magRaf = 0, cutBasis = 0, letztesK = 1, letztesBu = '', raf = 0;

    function ssu() { return Math.min(window.innerWidth / 1728, window.innerHeight / 1117); }
    function setzeSsh() { wurzel.style.setProperty('--ssh', (buehne.clientHeight / 100) + 'px'); }
    function scrollP() {
      var top = sec.getBoundingClientRect().top + window.scrollY, max = sec.offsetHeight - window.innerHeight;
      return clamp((window.scrollY - top) / Math.max(1, max) * (J.length - 1), 0, J.length - 1);
    }
    function modus() {
      var war = mobil;
      mobil = mq.matches;
      if (mobil) {
        if (war === false) vz.ziel = vz.ist = scrollP();
        if (window.__ssLenis) { window.__ssLenis.destroy(); window.__ssLenis = null; }
        wurzel.classList.add('ss-lock'); window.scrollTo(0, 0);
        sec.style.height = window.innerHeight + 'px'; setzeSsh();
      } else {
        wurzel.classList.remove('ss-lock'); wurzel.style.removeProperty('--ssh');
        sec.style.height = ((J.length - 1) * STEP_VH + 100) + 'vh';
        if (war) {
          var top = sec.getBoundingClientRect().top + window.scrollY;
          window.scrollTo(0, top + vz.ist / (J.length - 1) * (sec.offsetHeight - window.innerHeight));
        }
        lenisAn(plan);
        if (text) text.style.opacity = '';
      }
    }
    function messen() {
      var p = marks[0].g.querySelector('.sm-j');
      wJahr = p.offsetWidth || 40; hJahr = p.offsetHeight || 30;
    }
    function laden(k) { if (k < 0 || k >= J.length || cache[k]) return; var im = new Image(); im.decoding = 'async'; im.src = J[k][1]; cache[k] = im; if (im.decode) im.decode().catch(function () {}); }
    function setze(img, k) { if (img.getAttribute('data-k') == k) return; img.setAttribute('data-k', k); img.src = J[k][1]; img.alt = 'Luftbild ' + ORT + ' ' + J[k][0]; }
    function glatt(t) { t = clamp(t, 0, 1); return t * t * (3 - 2 * t); }
    function weich(t) { return glatt((t - HALT) / (1 - 2 * HALT)); }
    function stil(m, tr, op) {   /* nur schreiben, wenn sich etwas aendert; Unsichtbares gar nicht zeichnen */
      var o = op.toFixed(3);
      if (m._o !== o) { m._o = o; m.style.opacity = o; m.style.visibility = +o ? 'visible' : 'hidden'; }
      if (+o && m._t !== tr) { m._t = tr; m.style.transform = tr; }
    }
    function setz(m, achse, v, op, flip) {
      stil(m, (achse === 'y' ? 'translateY(' : 'translateX(') + v.toFixed(1) + 'px)', op);
      m.classList.toggle('flip', !!flip);
    }
    function reihe(n, x0, x1, abstand, schrift) {   /* Reihe der vergangenen Jahre; wird enger, bei Platzmangel nur jede m-te Zahl */
      var sp = Math.min(abstand, (x1 - x0) / Math.max(1, n)), kf = clamp(sp / schrift, 0.75, 1);
      if (Math.abs(kf - letztesK) > 0.004) { buehne.style.setProperty('--ss-k', kf.toFixed(3)); letztesK = kf; }
      var jede = Math.max(1, Math.ceil(schrift * kf / sp - 0.02));
      return function (m, j, op) {
        stil(m, 'translateX(' + (x0 + j * sp).toFixed(1) + 'px)', op);
        m.classList.toggle('ohne', j % jede !== 0);
      };
    }
    function weg() {
      tot = true;
      window.removeEventListener('scroll', plan); window.removeEventListener('resize', groesse);
      window.removeEventListener('wheel', rad); window.removeEventListener('keydown', taste);
      wurzel.classList.remove('ss-lock', 'ss-voll-an');
      if (window.__ssLenis) window.__ssLenis.start();
    }

    function render() {
      if (tot) return;
      if (!sec.isConnected) { weg(); return; }
      var p = mobil ? clamp(vz.ist, 0, J.length - 1) : scrollP();
      var i = Math.min(Math.floor(p), J.length - 2), t = weich(p - i);
      if (i !== shownA) { setze(imgAlt, i); shownA = i; }
      if (i + 1 !== shownB) { setze(imgNeu, i + 1); shownB = i + 1; }
      [-1, 1, 2, 3].forEach(function (d) { laden(i + d); });
      var u = ssu(), r = bild.getBoundingClientRect(), s = buehne.getBoundingClientRect(), k, m, g, kleine;
      if (!mobil) {
        var bu = (voll ? s.height - 222 * u : r.bottom - s.top).toFixed(1) + 'px';
        if (bu !== letztesBu) { letztesBu = bu; buehne.style.setProperty('--bu', bu); }
        var L = r.left, R = r.right, W = r.width;
        var strich = Math.max(1.5, 2 * u), ruhe = Math.max(0, L - strich);   /* Ruheplatz: ganz links, knapp ausserhalb des Bildes */
        cutBasis = L + (1 - t) * W;
        var cut = clamp(cutBasis + mag, L, R);
        imgNeu.style.clipPath = 'inset(0 0 0 ' + ((cut - L) / W * 100) + '%)';
        /* Die neue Marke faehrt auf der Bildkante herein; kurz vor dem Ruheplatz schiebt sie die aktuelle nach links weg */
        var abst = wJahr + 30 * u, neuX = Math.max(ruhe, cut - strich), altX = Math.min(ruhe, neuX - abst);
        var opE = clamp((R - cut) / (48 * u), 0, 1), flip = voll || ruhe < wJahr + 24 * u;
        g = clamp((ruhe + abst - Math.max(ruhe, cutBasis - strich)) / abst, 0, 1);
        var x0 = window.innerWidth * 58 / 1728;
        kleine = reihe(i + g, x0, Math.max(x0 + 20, ruhe - wJahr - 32 * u), Math.max(15, 26 * u), Math.max(11, 16 * u));
        for (k = 0; k < marks.length; k++) {
          m = marks[k];
          if (k > i + 1) { setz(m.g, 'x', R, 0, flip); stil(m.k, '', 0); }
          else if (k === i + 1) { setz(m.g, 'x', neuX, opE, flip); stil(m.k, '', 0); }
          else if (k === i) { setz(m.g, 'x', altX, 1 - g * g, flip); kleine(m.k, k, g * g); }
          else { setz(m.g, 'x', ruhe, 0, flip); kleine(m.k, k, 1); }
        }
      } else {
        /* Handy: Kante waagerecht, neues Bild kommt von unten; Ruheplatz ist die Bildoberkante */
        var T = r.top, B = r.bottom, H = r.height, sm = H / 860, cutY = B - t * H;
        imgNeu.style.clipPath = 'inset(0 0 0 ' + ((1 - t) * 100) + '%)';   /* Bild um 90 Grad gedreht: lokal links = oben */
        var abstM = hJahr + 14 * sm, neuY = Math.max(T, cutY), altY = Math.min(T, neuY - abstM);
        var opM = clamp((B - cutY) / (24 * sm), 0, 1);
        g = clamp((T + abstM - neuY) / abstM, 0, 1);
        kleine = reihe(i + g, 30, window.innerWidth - 24, 22 * window.innerWidth / 393, 13);
        for (k = 0; k < marks.length; k++) {
          m = marks[k];
          if (k > i + 1) { setz(m.g, 'y', B, 0, voll); stil(m.k, '', 0); }
          else if (k === i + 1) { setz(m.g, 'y', neuY, opM, voll); stil(m.k, '', 0); }
          else if (k === i) { setz(m.g, 'y', altY, 1 - g * g, voll); kleine(m.k, k, g * g); }
          else { setz(m.g, 'y', T, 0, voll); kleine(m.k, k, 1); }
        }
        if (text) text.style.opacity = (i === 0 ? clamp(1 - t * 4, 0, 1) : 0).toFixed(3);
      }
    }
    function plan() { if (!raf) raf = requestAnimationFrame(function () { raf = 0; render(); if (mausX !== null && !magRaf) magRaf = requestAnimationFrame(magSchritt); }); }
    function groesse() {
      if (mq.matches !== mobil) modus(); else if (mobil) { sec.style.height = window.innerHeight + 'px'; setzeSsh(); }
      messen(); plan();
    }

    /* ---- Vollbild und Mosaik ---- */
    function setVoll(an) {
      if (an === voll) return;
      voll = an; mag = 0;
      sec.classList.toggle('ss-voll', an); wurzel.classList.toggle('ss-voll-an', an);
      messen(); render();
      if (an) zu.focus({ preventScroll: true }); else if (knopfV) knopfV.focus({ preventScroll: true });
    }
    function mosaik(an) {
      if (!an) {
        if (!offen) return;
        offen.remove(); offen = null;
        if (window.__ssLenis) window.__ssLenis.start();
        if (knopfM) knopfM.focus({ preventScroll: true });
        return;
      }
      if (offen) return;
      setVoll(false);
      var d = neu('div', 'ssx-mosaik'), x = knopfX('Übersicht schließen'), raster = neu('div', 'ssx-raster');
      d.tabIndex = -1; d.setAttribute('data-lenis-prevent', ''); d.setAttribute('role', 'dialog'); d.setAttribute('aria-label', 'Mosaik-Übersicht ' + ORT);
      J.forEach(function (y) {
        var fig = neu('figure'), im = neu('img'), c = neu('figcaption');
        im.loading = 'lazy'; im.decoding = 'async'; im.alt = 'Luftbild ' + ORT + ' ' + y[0]; im.src = y[1]; c.textContent = y[0];
        fig.appendChild(im); fig.appendChild(c); raster.appendChild(fig);
      });
      d.appendChild(x); d.appendChild(raster); sec.appendChild(d); offen = d;
      x.addEventListener('click', function () { mosaik(false); });
      if (window.__ssLenis) window.__ssLenis.stop();
      d.focus({ preventScroll: true });
    }
    zu.addEventListener('click', function () { setVoll(false); });
    if (knopfV) knopfV.addEventListener('click', function () { mosaik(false); setVoll(true); });
    if (knopfM) knopfM.addEventListener('click', function () { mosaik(!offen); });

    /* ---- Leicht magnetische Kante (nur Maus) ---- */
    function magSchritt() {
      magRaf = 0;
      var an = mausX !== null && !mobil, dx = an ? mausX - cutBasis : 0, ziel = dx * MAGNET * Math.exp(-Math.abs(dx) / MAGNET_R);
      mag += (ziel - mag) * 0.14;
      if (Math.abs(ziel - mag) < 0.2) mag = ziel;
      render();
      if (mag !== ziel) magRaf = requestAnimationFrame(magSchritt);   /* steht die Kante, ruht auch die Schleife */
    }
    bild.addEventListener('pointermove', function (e) { if (e.pointerType !== 'mouse') return; mausX = e.clientX; if (!magRaf) magRaf = requestAnimationFrame(magSchritt); });
    bild.addEventListener('pointerleave', function () { mausX = null; if (!magRaf) magRaf = requestAnimationFrame(magSchritt); });

    /* ---- Handy: Finger steuert den Fortschritt (mit Traegheit und Glaettung) ---- */
    function kick() { if (!vz.raf) { vz.t = performance.now(); vz.raf = requestAnimationFrame(vStep); } }
    function vStep(now) {
      vz.raf = 0;
      var dtR = Math.max(1, now - vz.t), dt = Math.min(100, dtR); vz.t = now;
      if (!vz.drag && vz.v) {
        vz.ziel = clamp(vz.ziel + vz.v * dt, 0, J.length - 1);
        vz.v *= Math.pow(0.5, dt / TRAEGHEIT);
        if (Math.abs(vz.v) < 0.00002 || vz.ziel <= 0 || vz.ziel >= J.length - 1) vz.v = 0;
      }
      vz.ist += (vz.ziel - vz.ist) * (1 - Math.exp(-Math.min(300, dtR) / 70));
      if (Math.abs(vz.ziel - vz.ist) < 0.0008) vz.ist = vz.ziel;
      render();
      if (vz.drag || vz.v || vz.ist !== vz.ziel) vz.raf = requestAnimationFrame(vStep);
    }
    buehne.addEventListener('touchstart', function (e) {
      if (!mobil || !e.touches.length) return;
      vz.drag = true; vz.y = e.touches[0].clientY; vz.mt = performance.now(); vz.v = 0; kick();
    }, { passive: true });
    buehne.addEventListener('touchmove', function (e) {
      if (!mobil || !vz.drag) return;
      e.preventDefault();
      var y = e.touches[0].clientY, now = performance.now(), d = (vz.y - y) / Math.max(160, window.innerHeight * PX_PRO_JAHR), dt = Math.max(1, now - vz.mt);
      vz.ziel = clamp(vz.ziel + d, 0, J.length - 1); vz.v = vz.v * 0.5 + (d / dt) * 0.5;
      vz.y = y; vz.mt = now; kick();
    }, { passive: false });
    var ende = function () { if (!vz.drag) return; vz.drag = false; if (performance.now() - vz.mt > 90) vz.v = 0; kick(); };
    buehne.addEventListener('touchend', ende, { passive: true });
    buehne.addEventListener('touchcancel', ende, { passive: true });
    function rad(e) {   /* schmale Desktop-Fenster */
      if (!mobil || offen) return;
      e.preventDefault(); vz.v = 0;
      vz.ziel = clamp(vz.ziel + e.deltaY / (window.innerHeight * 0.6), 0, J.length - 1); kick();
    }
    function taste(e) {
      if (!sec.isConnected) { weg(); return; }
      if (e.key === 'Escape') { if (offen) mosaik(false); else setVoll(false); return; }
      if (!mobil || offen) return;
      var d = { ArrowDown: 1, PageDown: 1, ArrowUp: -1, PageUp: -1 }[e.key];
      if (e.key === 'Home') vz.ziel = 0; else if (e.key === 'End') vz.ziel = J.length - 1;
      else if (d) vz.ziel = clamp(Math.round(vz.ziel) + d, 0, J.length - 1); else return;
      e.preventDefault(); vz.v = 0; kick();
    }
    window.addEventListener('scroll', plan, { passive: true });
    window.addEventListener('resize', groesse);
    window.addEventListener('wheel', rad, { passive: false });
    window.addEventListener('keydown', taste);
    modus(); laden(0); laden(1); laden(2); messen(); render();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { if (!tot) groesse(); });
  }

  function boot() {
    if (seite && !seite.sec.isConnected) { seite.weg(); seite = null; }
    Array.prototype.forEach.call(document.querySelectorAll('[data-ss-titel]'), titel);
    var s = document.querySelector('[data-ss="start"]:not([data-ss-init])');
    if (s && s.querySelector('.ss-ort')) start(s);
    var r = document.querySelector('[data-ss="reise"]:not([data-ss-init])');
    if (r) reise(r);
    if (!document.querySelector('[data-ss="reise"]')) wurzel.classList.remove('ss-lock', 'ss-voll-an');
  }
  new MutationObserver(boot).observe(wurzel, { childList: true, subtree: true });
  boot();
})();
