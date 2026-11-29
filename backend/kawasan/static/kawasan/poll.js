/* Muat ulang otomatis: beri tahu petugas bila ada permintaan investasi baru. */
(function () {
  "use strict";
  var script = document.currentScript || document.querySelector("script[data-url][src*='kawasan/poll.js']");
  if (!script || !window.fetch) { return; }
  var url = script.getAttribute("data-url");
  var board = script.getAttribute("data-board");
  var seconds = Math.max(15, parseInt(script.getAttribute("data-seconds"), 10) || 45);
  var since = new Date().toISOString();
  var timer = null;

  function show(body) {
    var box = document.getElementById("kw-toast");
    if (!box || !body.count) { return; }
    box.textContent = "";
    box.className = "kw-toast";
    var text = document.createElement("span");
    var names = (body.latest || []).map(function (r) { return r.number; }).join(", ");
    text.textContent = body.count + " permintaan investasi baru masuk" + (names ? " (" + names + ")" : "") + ". ";
    box.appendChild(text);
    if (board) {
      var link = document.createElement("a");
      link.href = board;
      link.textContent = "Buka papan alur";
      box.appendChild(link);
    }
    box.hidden = false;
  }

  function tick() {
    if (document.hidden) { schedule(); return; }
    fetch(url + "?sejak=" + encodeURIComponent(since), { credentials: "same-origin", headers: { Accept: "application/json" } })
      .then(function (response) { return response.ok ? response.json() : null; })
      .then(function (body) {
        if (!body) { return; }
        if (body.count) {
          show(body);
          since = body.now || new Date().toISOString();
          try { document.dispatchEvent(new CustomEvent("kawasan:baru", { detail: body })); } catch (e) { /* abaikan */ }
        }
      })
      .catch(function () { /* jaringan putus: coba lagi nanti */ })
      .then(schedule);
  }
  function schedule() { clearTimeout(timer); timer = setTimeout(tick, seconds * 1000); }
  schedule();
})();
