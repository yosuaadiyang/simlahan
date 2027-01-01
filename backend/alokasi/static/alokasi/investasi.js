/*
 * Portal lahan & investasi: perbandingan lahan, simpan
 * lahan, simulasi biaya, dan peta gambar usulan lokasi pada formulir minat.
 * Nominal dikirim server sebagai teks dan dihitung dengan BigInt agar tepat.
 */
(function () {
  "use strict";

  var COMPARE_KEY = "simlahan-bandingkan";
  var MAX_COMPARE = 4;
  var EARTH_RADIUS = 6378137;

  // ------------------------------------------------------------ Utilitas
  function $(selector, root) { return (root || document).querySelector(selector); }
  function $$(selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); }

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function groupDigits(intPart) {
    return intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  }

  // "1234567.50" → "1.234.567,5" (desimal opsional, tanpa pembulatan float).
  function formatDecimal(text, maxDecimals) {
    if (text === null || text === undefined || text === "") { return "-"; }
    var str = String(text);
    var negative = str.charAt(0) === "-";
    if (negative) { str = str.slice(1); }
    var parts = str.split(".");
    var frac = (parts[1] || "").slice(0, maxDecimals || 0).replace(/0+$/, "");
    return (negative ? "-" : "") + groupDigits(parts[0] || "0") + (frac ? "," + frac : "");
  }

  function rupiah(text) {
    if (text === null || text === undefined || text === "") { return "-"; }
    return "Rp" + formatDecimal(roundDecimal(String(text)), 0);
  }

  function roundDecimal(text) {
    var parts = text.split(".");
    var whole = BigInt(parts[0] || "0");
    if (parts[1] && parts[1].charAt(0) >= "5") { whole += whole < BigInt(0) ? BigInt(-1) : BigInt(1); }
    return whole.toString();
  }

  // Desimal teks → BigInt berskala 10^scale.
  function toScaled(text, scale) {
    var str = String(text || "0");
    var parts = str.split(".");
    var frac = (parts[1] || "").slice(0, scale);
    while (frac.length < scale) { frac += "0"; }
    return BigInt((parts[0] || "0") + frac);
  }

  // Luas (2 desimal) × tarif (2 desimal) × tahun → rupiah bulat (teks).
  function multiplyMoney(area, rate, years) {
    var product = toScaled(area, 2) * toScaled(rate, 2) * BigInt(years || 0);
    var scale = BigInt(10000);
    var whole = product / scale;
    if ((product % scale) * BigInt(2) >= scale) { whole += BigInt(1); }
    return whole.toString();
  }

  function storageGet(key) {
    try { return JSON.parse(window.localStorage.getItem(key) || "null"); } catch (e) { return null; }
  }

  function storageSet(key, value) {
    try { window.localStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* mode privat */ }
  }

  function csrfToken() {
    var input = $("input[name=csrfmiddlewaretoken]");
    if (input) { return input.value; }
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function geodesicArea(latlngs) {
    // Luas poligon di permukaan bola (m²), cukup akurat untuk usulan lokasi.
    var area = 0;
    var n = latlngs.length;
    if (n < 3) { return 0; }
    for (var i = 0; i < n; i++) {
      var p1 = latlngs[i];
      var p2 = latlngs[(i + 1) % n];
      area += ((p2.lng - p1.lng) * Math.PI / 180) *
        (2 + Math.sin(p1.lat * Math.PI / 180) + Math.sin(p2.lat * Math.PI / 180));
    }
    return Math.abs(area * EARTH_RADIUS * EARTH_RADIUS / 2);
  }

  function baseLayers() {
    return {
      "Peta jalan": L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19, attribution: "&copy; OpenStreetMap contributors"
      }),
      "Citra satelit": L.tileLayer(
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        { maxZoom: 19, attribution: "Tiles &copy; Esri" }
      )
    };
  }

  function createMap(el, options) {
    var center = [parseFloat(el.dataset.lat || "0.87"), parseFloat(el.dataset.lng || "104.15")];
    var map = L.map(el, Object.assign({ scrollWheelZoom: true }, options || {}))
      .setView(center, parseInt(el.dataset.zoom || "12", 10));
    var layers = baseLayers();
    layers["Peta jalan"].addTo(map);
    map._slBaseLayers = layers;
    L.control.scale({ imperial: false }).addTo(map);
    return map;
  }

  function loadData(url) {
    return fetch(url, { credentials: "same-origin" }).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    });
  }

  // ------------------------------------------------------------ Bandingkan
  var compare = {
    list: function () {
      var value = storageGet(COMPARE_KEY);
      return Array.isArray(value) ? value.filter(function (c) { return typeof c === "string"; }).slice(0, MAX_COMPARE) : [];
    },
    has: function (code) { return compare.list().indexOf(code) !== -1; },
    toggle: function (code) {
      var list = compare.list();
      var index = list.indexOf(code);
      if (index !== -1) {
        list.splice(index, 1);
      } else {
        if (list.length >= MAX_COMPARE) {
          window.alert("Maksimal " + MAX_COMPARE + " lahan dapat dibandingkan sekaligus.");
          return;
        }
        list.push(code);
      }
      storageSet(COMPARE_KEY, list);
      compare.refresh();
    },
    clear: function () { storageSet(COMPARE_KEY, []); compare.refresh(); },
    refresh: function () {
      var list = compare.list();
      $$("[data-compare]").forEach(function (button) {
        var on = list.indexOf(button.dataset.compare) !== -1;
        button.setAttribute("aria-pressed", on ? "true" : "false");
      });
      var bar = $("#compare-bar");
      if (!bar) { return; }
      bar.hidden = list.length === 0;
      document.body.classList.toggle("has-compare", !bar.hidden);
      var count = $("[data-compare-count]", bar);
      if (count) { count.textContent = String(list.length); }
      var go = $("[data-compare-go]", bar);
      if (go) { go.href = bar.dataset.url + "?lahan=" + encodeURIComponent(list.join(",")); }
    }
  };

  // ------------------------------------------------------------ Simpan lahan
  function toggleSave(button) {
    var url = button.dataset.saveUrl;
    if (!url) { return; }
    button.disabled = true;
    var body = new FormData();
    body.append("csrfmiddlewaretoken", csrfToken());
    fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-Requested-With": "fetch", "X-CSRFToken": csrfToken() },
      body: body
    }).then(function (r) {
      if (!r.ok) { throw new Error("HTTP " + r.status); }
      return r.json();
    }).then(function (data) {
      $$('[data-save="' + data.code + '"]').forEach(function (b) {
        b.setAttribute("aria-pressed", data.saved ? "true" : "false");
        var label = $("span", b);
        if (label) { label.textContent = data.saved ? "Tersimpan" : "Simpan"; }
      });
    }).catch(function () {
      window.alert("Lahan tidak dapat disimpan. Muat ulang halaman lalu coba lagi.");
    }).then(function () { button.disabled = false; });
  }

  document.addEventListener("click", function (event) {
    var compareButton = event.target.closest("[data-compare]");
    if (compareButton) {
      event.preventDefault();
      compare.toggle(compareButton.dataset.compare);
      if (compareButton.closest("[data-compare-sync]")) {
        // Halaman perbandingan: tampilkan ulang dengan daftar terbaru.
        var bar = $("#compare-bar");
        var list = compare.list();
        window.location.href = bar.dataset.url + (list.length ? "?lahan=" + encodeURIComponent(list.join(",")) : "");
      }
      return;
    }
    var saveButton = event.target.closest("[data-save]");
    if (saveButton) {
      event.preventDefault();
      toggleSave(saveButton);
      return;
    }
    if (event.target.closest("[data-compare-clear]")) {
      compare.clear();
    }
  });

  // ------------------------------------------------------------ Peta kawasan
  function initZoneMap(el) {
    var map = createMap(el, { scrollWheelZoom: false });
    L.control.layers(map._slBaseLayers, null, { position: "topright" }).addTo(map);
    map.on("focus", function () { map.scrollWheelZoom.enable(); });
    map.on("blur", function () { map.scrollWheelZoom.disable(); });
    var group = L.featureGroup().addTo(map);
    if (el.dataset.geometry) {
      try {
        L.geoJSON(JSON.parse(el.dataset.geometry), {
          style: { color: "#28313c", weight: 2, dashArray: "6 6", fillOpacity: 0.04 }
        }).eachLayer(function (layer) { layer.addTo(group); });
      } catch (e) { /* batas tidak valid */ }
    }
    loadData(el.dataset.url).then(function (data) {
      var zone = el.dataset.zone;
      (data.plots.features || []).forEach(function (feature) {
        var p = feature.properties;
        if (p.zone !== zone || !feature.geometry) { return; }
        var color = p.available ? p.color : "#99a5b5";
        L.geoJSON(feature, { style: { color: color, weight: 2, fillColor: color, fillOpacity: 0.4 } })
          .bindTooltip(escapeHtml(p.code + " · " + p.name), { sticky: true })
          .on("click", function () { window.location.href = p.url; })
          .addTo(group);
      });
      if (group.getBounds().isValid()) { map.fitBounds(group.getBounds(), { padding: [20, 20], maxZoom: 16 }); }
    }).catch(function () { /* peta dasar tetap tampil */ });
  }

  // ------------------------------------------------------------ Simulasi biaya
  function initSimulator(el) {
    var scheme = $("[data-sim=scheme]", el);
    var years = $("[data-sim=years]", el);
    var total = $("[data-sim=total]", el);
    var perYear = $("[data-sim=per-year]", el);
    var hint = $("[data-sim=hint]", el);
    var area = el.dataset.area;
    var adminFee = el.dataset.adminFee || "0";

    function limits() {
      if (scheme.value === "sewa") {
        return { min: parseInt(el.dataset.leaseMin || "1", 10), max: parseInt(el.dataset.leaseMax || "99", 10), rate: el.dataset.leaseRate };
      }
      var term = parseInt(el.dataset.uwtTerm || "30", 10);
      return { min: term, max: term, rate: el.dataset.uwtRate };
    }

    function update(resetYears) {
      var lim = limits();
      years.min = String(lim.min);
      years.max = String(lim.max);
      years.readOnly = lim.min === lim.max;
      var value = parseInt(years.value, 10);
      if (resetYears || isNaN(value)) { value = lim.min; }
      value = Math.min(Math.max(value, lim.min), lim.max);
      years.value = String(value);
      var amount = multiplyMoney(area, lim.rate, value);
      var yearly = multiplyMoney(area, lim.rate, 1);
      total.textContent = rupiah(amount);
      perYear.textContent = rupiah(yearly) + " per tahun";
      if (hint) {
        hint.textContent = scheme.value === "sewa"
          ? "Masa sewa " + lim.min + (lim.max !== lim.min ? "–" + lim.max : "") + " tahun. Perkiraan, belum termasuk pajak."
          : "UWT untuk " + lim.min + " tahun" + (Number(adminFee) > 0 ? " + biaya administrasi " + rupiah(adminFee) : "") + ". Perkiraan.";
      }
    }

    scheme.addEventListener("change", function () { update(true); });
    years.addEventListener("input", function () { update(false); });
    update(true);
  }

  // ------------------------------------------------------------ Formulir minat
  function initPlotPicker(root) {
    var search = $("input[type=search]", root);
    var items = $$(".plot-option", root);
    if (!search) { return; }
    search.addEventListener("input", function () {
      var q = search.value.trim().toLowerCase();
      items.forEach(function (item) {
        item.hidden = q !== "" && item.textContent.toLowerCase().indexOf(q) === -1;
      });
    });
  }

  function initDrawMap(el) {
    var input = document.getElementById(el.dataset.input);
    var status = $("[data-draw=status]");
    var startBtn = $("[data-draw=start]");
    var finishBtn = $("[data-draw=finish]");
    var undoBtn = $("[data-draw=undo]");
    var clearBtn = $("[data-draw=clear]");
    var map = createMap(el, { scrollWheelZoom: false, doubleClickZoom: false });
    L.control.layers(map._slBaseLayers, null, { position: "topright" }).addTo(map);
    map.on("focus", function () { map.scrollWheelZoom.enable(); });
    map.on("blur", function () { map.scrollWheelZoom.disable(); });
    var reference = L.featureGroup().addTo(map);
    var drawn = L.featureGroup().addTo(map);
    var points = [];
    var drawing = false;
    var line = null;
    var polygon = null;
    var layers = {};

    // Peta bisa sempat tersembunyi (langkah formulir di ponsel).
    if (window.ResizeObserver) {
      new ResizeObserver(function () { map.invalidateSize({ pan: false }); }).observe(el);
    }

    function boxFor(code) {
      return document.querySelector('.plot-option input[data-code="' + CSS.escape(code) + '"]');
    }

    // Lahan yang dicentang tampil menonjol di peta.
    function paintSelection() {
      Object.keys(layers).forEach(function (code) {
        var item = layers[code];
        var box = boxFor(code);
        var on = Boolean(box && box.checked);
        item.layer.setStyle(on
          ? { color: "#0f2b46", weight: 3.5, fillColor: "#f5b700", fillOpacity: 0.65 }
          : { color: item.color, weight: 1.5, fillColor: item.color, fillOpacity: 0.25 });
        if (on) { item.layer.bringToFront(); }
      });
    }

    function setStatus(html) { if (status) { status.innerHTML = html; } }

    function redraw() {
      drawn.clearLayers();
      polygon = null;
      line = null;
      if (points.length >= 3 && !drawing) {
        polygon = L.polygon(points, { color: "#d97706", weight: 3, fillOpacity: 0.25 }).addTo(drawn);
      } else if (points.length) {
        line = L.polyline(points, { color: "#d97706", weight: 3, dashArray: "6 4" }).addTo(drawn);
        points.forEach(function (pt) { L.circleMarker(pt, { radius: 5, color: "#d97706", fillColor: "#fff", fillOpacity: 1, weight: 2 }).addTo(drawn); });
      }
      finishBtn.disabled = !drawing || points.length < 3;
      undoBtn.disabled = !drawing || !points.length;
      clearBtn.disabled = !points.length;
      startBtn.disabled = drawing;
    }

    function save() {
      if (points.length < 3) { input.value = ""; return; }
      var ring = points.map(function (pt) { return [Number(pt.lng.toFixed(7)), Number(pt.lat.toFixed(7))]; });
      ring.push(ring[0]);
      input.value = JSON.stringify({ type: "Polygon", coordinates: [ring] });
      var area = geodesicArea(points);
      input.dataset.luas = String(area);
      setStatus("Usulan lokasi tergambar: sekitar <strong>" + (area / 10000).toLocaleString("id-ID", { maximumFractionDigits: 2 }) + " ha</strong>. Kebutuhan luas diisi otomatis dari gambar bila dikosongkan.");
    }

    startBtn.addEventListener("click", function () {
      drawing = true;
      points = [];
      input.value = "";
      el.classList.add("is-drawing");
      setStatus("Klik di peta untuk menambah titik sudut, lalu tekan <strong>Selesai</strong> (minimal 3 titik).");
      redraw();
    });
    finishBtn.addEventListener("click", function () {
      drawing = false;
      el.classList.remove("is-drawing");
      redraw();
      save();
      if (polygon) { map.fitBounds(polygon.getBounds(), { padding: [30, 30], maxZoom: 17 }); }
    });
    undoBtn.addEventListener("click", function () { points.pop(); redraw(); });
    clearBtn.addEventListener("click", function () {
      drawing = false;
      points = [];
      input.value = "";
      el.classList.remove("is-drawing");
      setStatus("Belum ada usulan lokasi yang digambar.");
      redraw();
    });
    map.on("click", function (event) {
      if (!drawing) { return; }
      if (points.length >= 500) { return; }
      points.push(event.latlng);
      redraw();
    });

    // Gambar yang sudah ada (formulir dikirim ulang karena ada kesalahan).
    if (input.value) {
      try {
        var geometry = JSON.parse(input.value);
        var ring = geometry.type === "Polygon" ? geometry.coordinates[0] : geometry.coordinates[0][0];
        points = ring.slice(0, -1).map(function (c) { return L.latLng(c[1], c[0]); });
        redraw();
        save();
        if (polygon) { map.fitBounds(polygon.getBounds(), { padding: [30, 30], maxZoom: 17 }); }
      } catch (e) { input.value = ""; }
    } else {
      redraw();
    }

    // Lahan tersedia sebagai acuan; klik lahan untuk mencentangnya di daftar.
    if (el.dataset.url) {
      loadData(el.dataset.url).then(function (data) {
        (data.plots.features || []).forEach(function (feature) {
          var p = feature.properties;
          if (!feature.geometry) { return; }
          var color = p.available ? p.color : "#99a5b5";
          var layer = L.geoJSON(feature, { style: { color: color, weight: 1.5, fillColor: color, fillOpacity: 0.25 } })
            .bindTooltip(escapeHtml(p.code + " · " + p.name + (p.available ? "" : " (" + p.status_label + ")")), { sticky: true })
            .on("click", function (event) {
              if (drawing) { points.push(event.latlng); redraw(); return; }
              var box = boxFor(p.code);
              if (box && !box.disabled) {
                box.checked = !box.checked;
                box.dispatchEvent(new Event("change", { bubbles: true }));
              }
            })
            .addTo(reference);
          layers[p.code] = { layer: layer, color: color };
        });
        paintSelection();
        document.addEventListener("change", function (event) {
          if (event.target.closest(".plot-option")) { paintSelection(); }
        });
        // Lahan yang sudah dipilih didekatkan; selain itu tampilkan semuanya.
        var chosen = L.featureGroup(Object.keys(layers).filter(function (code) {
          var box = boxFor(code);
          return box && box.checked;
        }).map(function (code) { return layers[code].layer; }));
        var target = chosen.getLayers().length ? chosen : reference;
        if (!points.length && target.getBounds().isValid()) {
          map.fitBounds(target.getBounds(), { padding: [30, 30], maxZoom: 15 });
        }
      }).catch(function () { /* peta dasar tetap tampil */ });
    }
  }

  function initOriginToggle() {
    var origin = document.getElementById("id_capital_origin");
    var country = document.getElementById("field-origin_country");
    if (!origin || !country) { return; }
    function toggle() { country.hidden = origin.value !== "pma"; }
    origin.addEventListener("change", toggle);
    toggle();
  }

  function initSelectedCount() {
    var counter = $("[data-selected-count]");
    if (!counter) { return; }
    function update() {
      counter.textContent = String($$(".plot-option input:checked").length);
    }
    document.addEventListener("change", function (event) {
      if (event.target.closest(".plot-option")) { update(); }
    });
    update();
  }

  document.addEventListener("DOMContentLoaded", function () {
    var sync = $("[data-compare-sync]");
    if (sync) {
      // Tautan perbandingan yang dibagikan menjadi daftar bandingkan pengunjung.
      storageSet(COMPARE_KEY, sync.dataset.compareSync.split(",").filter(Boolean).slice(0, MAX_COMPARE));
    }
    compare.refresh();
    $$("[data-simulator]").forEach(initSimulator);
    $$(".plot-picker").forEach(initPlotPicker);
    initOriginToggle();
    initSelectedCount();
    if (typeof L === "undefined") { return; }
    L.Icon.Default.imagePath = document.body.dataset.leafletImages || "";
    $$("[data-map=zone]").forEach(initZoneMap);
    $$("[data-map=draw]").forEach(initDrawMap);
  });

  window.addEventListener("storage", function (event) {
    if (event.key === COMPARE_KEY) { compare.refresh(); }
  });
})();
