/* SimLahan real time: pantau versi data di server dan beri tahu layar saat berubah.
 *
 * Server menaikkan versi topik ("<app>.<model>") setiap data disimpan/dihapus
 * (utils/realtime.py). Skrip ini menanyakan versi tiap beberapa detik selama
 * layar terlihat (permintaan sangat ringan), langsung saat layar kembali
 * dibuka/fokus/daring, dan berhenti saat tab disembunyikan.
 *
 *   SimLahanLive.watch(["operasi", "asetlahan.task"], function (topics) {...},
 *                      { since: <ms server>, background: false });
 *   SimLahanLive.every(60000, fn)  // jaring pengaman: hanya saat layar terlihat
 *
 * Tanpa pemanggil JS, tag <script data-live-topics="..."> (panel admin) memuat
 * ulang halaman daftar saat aman (tidak sedang mengetik/memilih), atau
 * menampilkan tombol "Muat ulang" bila tidak aman.
 */
(function () {
  "use strict";
  if (window.SimLahanLive) { return; }

  var script = document.currentScript;
  var endpoint = (script && script.getAttribute("data-live-url")) || "/akun/realtime/";
  var interval = 3000;
  var HIDDEN_INTERVAL = 30000;
  var MAX_BACKOFF = 60000;
  var watchers = [];
  var timer = null;
  var inflight = false;
  var again = false;
  var fails = 0;
  var lastPoll = 0;
  var kickPending = false;

  function matches(selectors, topic) {
    for (var i = 0; i < selectors.length; i++) {
      var s = selectors[i];
      if (topic === s || topic.indexOf(s + ".") === 0) { return true; }
    }
    return false;
  }

  function wanted() {
    var all = {};
    watchers.forEach(function (w) { w.selectors.forEach(function (s) { all[s] = true; }); });
    return Object.keys(all).sort();
  }

  function needsBackground() {
    return watchers.some(function (w) { return w.background; });
  }

  function schedule(delay) {
    clearTimeout(timer);
    timer = null;
    if (!watchers.length) { return; }
    if (delay === undefined) {
      if (document.hidden && !needsBackground()) { return; }
      delay = document.hidden ? HIDDEN_INTERVAL : interval;
      if (fails) { delay = Math.min(MAX_BACKOFF, delay * Math.pow(2, Math.min(fails, 5))); }
    }
    timer = setTimeout(poll, delay);
  }

  function dispatch(data, clientNow) {
    var versions = data.versions || {};
    watchers.slice().forEach(function (w) {
      if (w.stopped) { return; }
      var since = w.since;
      if (since === null) {
        // Waktu server saat watch() dipanggil, diperkirakan dari jam server.
        since = data.now - (clientNow - w.startedAt);
      }
      var changed = [];
      Object.keys(versions).forEach(function (topic) {
        if (!matches(w.selectors, topic)) { return; }
        var version = versions[topic];
        var seen = w.seen[topic];
        if (seen === undefined ? version > since : version !== seen) { changed.push(topic); }
        w.seen[topic] = version;
      });
      w.since = since;
      if (changed.length) {
        try { w.callback(changed); } catch (error) { if (window.console) { console.error(error); } }
      }
    });
  }

  function poll() {
    clearTimeout(timer);
    timer = null;
    if (!watchers.length) { return; }
    if (inflight) { again = true; return; }
    if (navigator.onLine === false) { schedule(); return; }
    var topics = wanted();
    if (!topics.length) { return; }
    inflight = true;
    lastPoll = Date.now();
    var url = endpoint + (endpoint.indexOf("?") === -1 ? "?" : "&") + "topik=" + encodeURIComponent(topics.join(","));
    fetch(url, { credentials: "same-origin", cache: "no-store", headers: { "Accept": "application/json" } })
      .then(function (response) {
        if (response.status === 401 || response.status === 403) {
          // Sesi berakhir: halaman sendiri yang menangani; jangan membanjiri server.
          fails = 5;
          return null;
        }
        if (!response.ok) { throw new Error(String(response.status)); }
        var type = response.headers.get("Content-Type") || "";
        if (type.indexOf("json") === -1) { throw new Error("bukan JSON"); }
        return response.json();
      })
      .then(function (data) {
        if (!data) { return; }
        fails = 0;
        if (data.interval) { interval = Math.max(2000, Math.min(60000, data.interval * 1000)); }
        dispatch(data, Date.now());
      })
      .catch(function () { fails += 1; })
      .then(function () {
        inflight = false;
        if (again) { again = false; poll(); return; }
        schedule();
      });
  }

  var nudgeTimer = null;
  function nudge() {
    // Layar kembali terlihat/fokus/daring: periksa segera (digabung bila beruntun).
    if (document.hidden) { return; }
    clearTimeout(nudgeTimer);
    nudgeTimer = setTimeout(function () {
      if (Date.now() - lastPoll < 800) { schedule(); return; }
      fails = Math.min(fails, 1);
      poll();
    }, 150);
  }

  document.addEventListener("visibilitychange", function () {
    if (document.hidden) { schedule(); } else { nudge(); }
  });
  window.addEventListener("focus", nudge);
  window.addEventListener("online", function () { fails = 0; nudge(); });
  window.addEventListener("pageshow", function (event) { if (event.persisted) { nudge(); } });

  function watch(selectors, callback, options) {
    options = options || {};
    var watcher = {
      selectors: (selectors || []).map(function (s) { return String(s).toLowerCase(); }).filter(Boolean),
      callback: callback,
      since: typeof options.since === "number" && options.since > 0 ? options.since : null,
      startedAt: Date.now(),
      seen: {},
      background: !!options.background,
      stopped: false
    };
    watchers.push(watcher);
    // Daftar pemantau berubah: tanya segera agar data yang berubah sejak
    // halaman dirender ikut terdeteksi (pendaftaran beruntun digabung).
    if (!kickPending) {
      kickPending = true;
      setTimeout(function () { kickPending = false; poll(); }, 0);
    }
    return {
      stop: function () {
        watcher.stopped = true;
        watchers = watchers.filter(function (w) { return w !== watcher; });
        if (!watchers.length) { clearTimeout(timer); timer = null; }
      },
      check: nudge
    };
  }

  function every(ms, fn) {
    // Jaring pengaman berkala (perubahan massal tanpa sinyal, data berbasis
    // waktu seperti "petugas online"): hanya saat layar terlihat; saat layar
    // kembali dibuka dan sudah lewat jadwal, dijalankan segera.
    var last = Date.now();
    var handle = null;
    function run() {
      last = Date.now();
      try { fn(); } catch (error) { if (window.console) { console.error(error); } }
    }
    function plan() {
      clearTimeout(handle);
      if (document.hidden) { return; }
      handle = setTimeout(function () { run(); plan(); }, Math.max(0, ms - (Date.now() - last)));
    }
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden && Date.now() - last >= ms) { run(); }
      plan();
    });
    plan();
    return { stop: function () { clearTimeout(handle); handle = null; plan = function () {}; } };
  }

  window.SimLahanLive = { watch: watch, every: every, check: nudge };

  // ------------------------------------------------------------ Halaman umum (panel admin)

  var topicsAttr = script && script.getAttribute("data-live-topics");
  if (!topicsAttr) { return; }

  var RELOAD_GAP = 10000;
  var storageKey = "sl-live:" + location.pathname + location.search;
  var dirty = false;

  function readState() {
    try { return JSON.parse(window.sessionStorage.getItem(storageKey)) || {}; } catch (e) { return {}; }
  }
  function writeState(state) {
    try { window.sessionStorage.setItem(storageKey, JSON.stringify(state)); } catch (e) { /* mode privat */ }
  }

  document.addEventListener("input", function (event) {
    if (event.target && event.target.closest && event.target.closest("form")) { dirty = true; }
  }, true);
  document.addEventListener("change", function (event) {
    var target = event.target;
    if (!target || !target.closest || !target.closest("form")) { return; }
    // Kotak centang aksi daftar dicek terpisah (bisa dikosongkan lagi).
    if (target.classList && (target.classList.contains("action-select") || target.id === "action-toggle")) { return; }
    dirty = true;
  }, true);

  function safeToReload() {
    if (dirty) { return false; }
    var active = document.activeElement;
    if (active && active !== document.body && (/^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName) || active.isContentEditable)) { return false; }
    if (document.querySelector("input.action-select:checked, dialog[open]")) { return false; }
    var selection = window.getSelection ? String(window.getSelection()) : "";
    return !selection;
  }

  var banner = null;
  function showBanner() {
    if (banner) { banner.hidden = false; return; }
    banner = document.createElement("div");
    banner.setAttribute("role", "status");
    banner.className = "sl-live-banner";
    var s = banner.style;
    s.position = "fixed"; s.left = "50%"; s.bottom = "18px"; s.transform = "translateX(-50%)";
    s.zIndex = "10000"; s.display = "flex"; s.alignItems = "center"; s.gap = "10px";
    s.padding = "8px 10px 8px 16px"; s.borderRadius = "999px"; s.background = "#0b5fcc"; s.color = "#fff";
    s.boxShadow = "0 6px 24px rgba(15,23,42,.25)"; s.font = "500 14px/1.3 system-ui, sans-serif"; s.maxWidth = "calc(100vw - 24px)";
    var text = document.createElement("span");
    text.textContent = "Ada data terbaru.";
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = "Muat ulang";
    var b = button.style;
    b.border = "0"; b.borderRadius = "999px"; b.padding = "6px 14px"; b.background = "#fff"; b.color = "#0b5fcc";
    b.font = "600 13px/1 system-ui, sans-serif"; b.cursor = "pointer";
    button.addEventListener("click", function () { location.reload(); });
    var close = document.createElement("button");
    close.type = "button";
    close.setAttribute("aria-label", "Tutup");
    close.textContent = "×";
    var c = close.style;
    c.border = "0"; c.background = "transparent"; c.color = "#fff"; c.font = "600 18px/1 system-ui, sans-serif"; c.cursor = "pointer";
    close.addEventListener("click", function () { banner.hidden = true; });
    banner.appendChild(text);
    banner.appendChild(button);
    banner.appendChild(close);
    document.body.appendChild(banner);
  }

  var pending = null;
  function reloadOrBanner(firstPoll) {
    var state = readState();
    var now = Date.now();
    // Halaman yang menulis data saat dibuka akan memicu dirinya sendiri; setelah
    // dua kali beruntun, cukup tampilkan tombol agar tidak memuat ulang terus.
    if (state.loop >= 2) { showBanner(); return; }
    if (!safeToReload()) { showBanner(); return; }
    var wait = state.at ? RELOAD_GAP - (now - state.at) : 0;
    if (wait > 0) {
      clearTimeout(pending);
      pending = setTimeout(function () { reloadOrBanner(false); }, wait);
      return;
    }
    var recent = state.at && now - state.at < RELOAD_GAP * 3;
    writeState({ at: now, loop: firstPoll && recent ? (state.loop || 0) + 1 : 0 });
    location.reload();
  }

  var firstPoll = true;
  var changedEarly = false;
  watch(topicsAttr.split(","), function () {
    if (firstPoll) { changedEarly = true; }
    var event;
    try {
      event = new CustomEvent("simlahan:berubah", { cancelable: true, detail: {} });
    } catch (e) { event = null; }
    var handled = event && !document.dispatchEvent(event);
    if (!handled) { reloadOrBanner(firstPoll); }
  }, { since: parseInt(script.getAttribute("data-live-since"), 10) || 0 });
  // Perubahan yang terdeteksi segera setelah dimuat ulang ditandai agar "muat
  // ulang beruntun" dapat dikenali; halaman yang tenang mengosongkan tanda itu.
  setTimeout(function () {
    firstPoll = false;
    if (!changedEarly) {
      var state = readState();
      if (state.loop) { state.loop = 0; writeState(state); }
    }
  }, 8000);
})();
