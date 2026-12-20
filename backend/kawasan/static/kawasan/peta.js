/* Peta internal Kerja Sama Kawasan (MapLibre). */
(function () {
  "use strict";

  var app = document.getElementById("kw-app");
  if (!app || !window.maplibregl) { return; }
  var urls = JSON.parse(document.getElementById("kw-urls").textContent);
  var csrf = (document.querySelector("input[name=csrfmiddlewaretoken]") || {}).value || "";
  var $ = function (id) { return document.getElementById(id); };

  var BASES = {
    satelit: { tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], attribution: "Esri, Maxar, Earthstar Geographics" },
    jalan: { tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], attribution: "© OpenStreetMap" }
  };
  var TRACKS = { hpl: "HPL", pl: "PL otoritas kawasan", cc: "Clean & Clear" };

  var data = null;
  var lotsById = {};
  var visibleIds = [];
  var selected = {};
  var current = null;
  var colorMode = "tahap";
  var labels = [];
  var liveTimers = {};
  var loadedOverlays = {};

  function esc(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function num(value, digits) {
    return Number(value || 0).toLocaleString("id-ID", { minimumFractionDigits: digits || 0, maximumFractionDigits: digits || 0 });
  }
  function ha(m2) { return num((m2 || 0) / 10000, 2) + " ha"; }
  // Angka kartu: nominal panjang dikecilkan & boleh patah setelah titik ribuan.
  function kpi(text) {
    var html = esc(text).replace(/\./g, ".<wbr>");
    if (text.length > 15) { return "<span class='kpi-panjang kpi-panjang--sm'>" + html + "</span>"; }
    if (text.length > 11) { return "<span class='kpi-panjang'>" + html + "</span>"; }
    return html;
  }
  function rp(value) { return "Rp" + num(value); }
  function api(url, options) {
    return fetch(url, Object.assign({ credentials: "same-origin", headers: { "X-CSRFToken": csrf } }, options || {})).then(function (response) {
      return response.json().catch(function () { return {}; }).then(function (body) {
        if (!response.ok) { throw new Error(body.error || ("Gagal memuat (" + response.status + ")")); }
        return body;
      });
    });
  }
  function toast(message, isError) {
    var box = $("kw-toast");
    if (!box) { return; }
    box.textContent = message;
    box.className = "kw-toast" + (isError ? " error" : "");
    box.hidden = false;
    clearTimeout(box._timer);
    box._timer = setTimeout(function () { box.hidden = true; }, 5000);
  }

  // ------------------------------------------------------------------ peta

  var map = new maplibregl.Map({
    container: "kw-map",
    center: [parseFloat(app.dataset.lng), parseFloat(app.dataset.lat)],
    zoom: parseFloat(app.dataset.zoom) || 11,
    maxPitch: 70,
    attributionControl: { compact: true },
    preserveDrawingBuffer: false,
    style: {
      version: 8,
      sources: {
        satelit: { type: "raster", tiles: BASES.satelit.tiles, tileSize: 256, maxzoom: 19, attribution: BASES.satelit.attribution },
        jalan: { type: "raster", tiles: BASES.jalan.tiles, tileSize: 256, maxzoom: 19, attribution: BASES.jalan.attribution }
      },
      layers: [
        { id: "latar", type: "background", paint: { "background-color": "#eef1f4" } },
        { id: "base-satelit", type: "raster", source: "satelit" },
        { id: "base-jalan", type: "raster", source: "jalan", layout: { visibility: "none" } }
      ]
    }
  });
  map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");
  map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");

  map.on("mousemove", function (event) {
    $("kw-coord").textContent = event.lngLat.lat.toFixed(6) + ", " + event.lngLat.lng.toFixed(6);
  });

  document.querySelectorAll("[data-base]").forEach(function (button) {
    button.addEventListener("click", function () {
      var base = button.getAttribute("data-base");
      document.querySelectorAll("[data-base]").forEach(function (b) { b.classList.toggle("active", b === button); });
      map.setLayoutProperty("base-satelit", "visibility", base === "satelit" ? "visible" : "none");
      map.setLayoutProperty("base-jalan", "visibility", base === "jalan" ? "visible" : "none");
    });
  });

  function empty() { return { type: "FeatureCollection", features: [] }; }

  function addPolygonLayers(id, collection, options) {
    options = options || {};
    map.addSource(id, { type: "geojson", data: collection, promoteId: options.promoteId });
    if (options.fill !== false) {
      map.addLayer({
        id: id + "-fill", type: "fill", source: id,
        filter: ["==", ["geometry-type"], "Polygon"],
        layout: { visibility: options.visible ? "visible" : "none" },
        paint: { "fill-color": options.color || ["coalesce", ["get", "color"], "#3a78d6"], "fill-opacity": options.opacity === undefined ? 0.25 : options.opacity }
      }, options.before);
    }
    map.addLayer({
      id: id + "-line", type: "line", source: id,
      filter: ["in", ["geometry-type"], ["literal", ["Polygon", "LineString"]]],
      layout: { visibility: options.visible ? "visible" : "none" },
      paint: { "line-color": options.lineColor || options.color || ["coalesce", ["get", "color"], "#3a78d6"], "line-width": options.width || 1.5, "line-dasharray": options.dash || [1, 0] }
    }, options.before);
    map.addLayer({
      id: id + "-point", type: "circle", source: id,
      filter: ["==", ["geometry-type"], "Point"],
      layout: { visibility: options.visible ? "visible" : "none" },
      paint: { "circle-radius": 4, "circle-color": options.color || ["coalesce", ["get", "color"], "#3a78d6"], "circle-stroke-color": "#fff", "circle-stroke-width": 1 }
    }, options.before);
  }

  function setVisible(id, visible) {
    ["-fill", "-line", "-point"].forEach(function (suffix) {
      if (map.getLayer(id + suffix)) { map.setLayoutProperty(id + suffix, "visibility", visible ? "visible" : "none"); }
    });
  }

  function colorExpression() {
    if (colorMode === "status") { return ["get", "status_color"]; }
    if (colorMode === "guna") { return ["get", "use_color"]; }
    if (colorMode === "polos") { return "#8c9aa8"; }
    return ["get", "stage_color"];
  }

  // ------------------------------------------------------------------ data

  function load(quiet) {
    return api(urls.data, quiet === true ? { cache: "no-store" } : undefined).then(function (body) {
      data = body;
      lotsById = {};
      data.lots.features.forEach(function (f) { lotsById[f.properties.id] = f; });
      fillFilters();
      if (!map.getSource("lots")) { buildLayers(); } else {
        map.getSource("lots").setData(data.lots);
        map.getSource("massing").setData(massing());
      }
      buildLayerList();
      applyFilters();
    }).catch(function (error) {
      // Pembaruan otomatis yang gagal (sinyal putus) tidak menimpa ringkasan.
      if (quiet !== true) { $("kw-summary").innerHTML = "<p class='kw-late'>" + esc(error.message) + "</p>"; }
    });
  }

  function fillOptions(select, rows, label) {
    var value = select.value;
    select.innerHTML = "<option value=''>" + esc(label) + "</option>" + rows.map(function (r) {
      return "<option value='" + esc(r[0]) + "'>" + esc(r[1]) + "</option>";
    }).join("");
    select.value = value;
  }

  function fillFilters() {
    fillOptions($("kw-wilayah"), data.regions_list.map(function (r) { return [r.id, r.name]; }), "Semua wilayah");
    var region = $("kw-wilayah").value;
    fillOptions($("kw-zona"), data.zones_list.filter(function (z) { return !region || String(z.region_id) === region; }).map(function (z) { return [z.id, z.name]; }), "Semua zona");
    fillOptions($("kw-tahap"), [["-1", "Belum diisi"]].concat(data.stages.map(function (s) { return [s.order, s.order + " · " + s.name]; })), "Semua tahap");
    fillOptions($("kw-guna"), data.land_uses.map(function (u) { return [u.id, u.name]; }), "Semua peruntukan");
  }

  function massing() {
    var features = [];
    data.lots.features.forEach(function (f) {
      var p = f.properties;
      if (!p.center || !p.height || visibleIds.indexOf(p.id) === -1) { return; }
      var lat = p.center[1];
      var dLat = (p.bd / 2) / 111320;
      var dLng = (p.bw / 2) / (111320 * Math.cos(lat * Math.PI / 180));
      var x = p.center[0], y = lat;
      features.push({
        type: "Feature",
        properties: { height: p.height, color: p.use_color, code: p.code },
        geometry: { type: "Polygon", coordinates: [[[x - dLng, y - dLat], [x + dLng, y - dLat], [x + dLng, y + dLat], [x - dLng, y + dLat], [x - dLng, y - dLat]]] }
      });
    });
    return { type: "FeatureCollection", features: features };
  }

  function buildLayers() {
    addPolygonLayers("regions", data.regions, { visible: true, fill: false, lineColor: "#ffffff", width: 2.5 });
    addPolygonLayers("zones", data.zones, { visible: true, fill: false, lineColor: "#fde68a", width: 1.5, dash: [3, 2] });
    addPolygonLayers("korwil", data.korwil, { visible: false, opacity: 0.12 });
    addPolygonLayers("command_plots", data.command_plots, { visible: false, opacity: 0.35 });
    addPolygonLayers("registers", data.registers, { visible: false, opacity: 0.3, width: 2 });
    addPolygonLayers("delineations", data.delineations, { visible: false, color: "#e8742a", opacity: 0.2, dash: [2, 2], width: 2 });
    map.addSource("lots", { type: "geojson", data: data.lots, promoteId: "id" });
    map.addLayer({ id: "lots-fill", type: "fill", source: "lots", paint: {
      "fill-color": colorExpression(),
      "fill-opacity": ["case", ["boolean", ["feature-state", "selected"], false], 0.75, 0.5]
    } });
    map.addLayer({ id: "lots-line", type: "line", source: "lots", paint: {
      "line-color": ["case", ["boolean", ["feature-state", "selected"], false], "#ffde59", "#ffffff"],
      "line-width": ["case", ["boolean", ["feature-state", "selected"], false], 3.5, ["boolean", ["feature-state", "current"], false], 3, 1]
    } });
    map.addSource("massing", { type: "geojson", data: empty() });
    map.addLayer({ id: "massing", type: "fill-extrusion", source: "massing", layout: { visibility: "none" }, paint: {
      "fill-extrusion-color": ["get", "color"], "fill-extrusion-height": ["get", "height"], "fill-extrusion-opacity": 0.85
    } });

    map.on("click", "lots-fill", function (event) {
      var feature = event.features && event.features[0];
      if (!feature) { return; }
      var id = feature.properties.id;
      var multi = event.originalEvent.shiftKey || event.originalEvent.ctrlKey || event.originalEvent.metaKey;
      if (multi) { toggleSelect(id); } else { openLot(id); }
    });
    map.on("mouseenter", "lots-fill", function () { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "lots-fill", function () { map.getCanvas().style.cursor = ""; });
    ["regions", "zones", "korwil", "command_plots", "registers", "delineations"].forEach(function (id) {
      ["-fill", "-line", "-point"].forEach(function (suffix) {
        if (!map.getLayer(id + suffix)) { return; }
        map.on("click", id + suffix, function (event) {
          if (map.queryRenderedFeatures(event.point, { layers: ["lots-fill"] }).length) { return; }
          popup(event, id, event.features[0].properties);
        });
      });
    });
    map.on("zoomend", renderLabels);
    map.on("moveend", refreshLive);
    var bounds = boundsOf(data.lots.features);
    if (bounds) { map.fitBounds(bounds, { padding: 30, duration: 0 }); }
  }

  function popup(event, id, p) {
    var html = "<strong>" + esc(p.title || p.name || p.number || "") + "</strong>";
    if (p.status_label || p.status) { html += "<div>" + esc(p.status_label || p.status) + "</div>"; }
    if (p.project) { html += "<div>" + esc(p.project) + "</div>"; }
    if (p.activity) { html += "<div>" + esc(p.activity) + "</div>"; }
    if (p.url) { html += "<div><a href='" + esc(p.url) + "'>Buka permintaan</a></div>"; }
    var rows = p.rows;
    if (typeof rows === "string") { try { rows = JSON.parse(rows); } catch (e) { rows = []; } }
    if (rows && rows.length) {
      html += "<table class='kw-mini'>" + rows.slice(0, 12).map(function (r) { return "<tr><th>" + esc(r[0]) + "</th><td>" + esc(r[1]) + "</td></tr>"; }).join("") + "</table>";
    }
    new maplibregl.Popup({ maxWidth: "320px" }).setLngLat(event.lngLat).setHTML(html).addTo(map);
  }

  function boundsOf(features) {
    var b = null;
    function walk(coords) {
      if (typeof coords[0] === "number") {
        if (!b) { b = [coords[0], coords[1], coords[0], coords[1]]; }
        b[0] = Math.min(b[0], coords[0]); b[1] = Math.min(b[1], coords[1]);
        b[2] = Math.max(b[2], coords[0]); b[3] = Math.max(b[3], coords[1]);
        return;
      }
      coords.forEach(walk);
    }
    features.forEach(function (f) { if (f.geometry) { walk(f.geometry.coordinates); } });
    return b ? [[b[0], b[1]], [b[2], b[3]]] : null;
  }

  // ------------------------------------------------------------------ lapisan

  function layerRow(key, label, checked, color) {
    return "<label class='kw-check'><input type='checkbox' data-layer='" + esc(key) + "'" + (checked ? " checked" : "") + "> " +
      (color ? "<i class='kw-dot' style='background:" + esc(color) + "'></i>" : "") + esc(label) + "</label>";
  }

  function buildLayerList() {
    var html = "<div class='kw-layer-group'><strong>Kawasan</strong>" +
      layerRow("lots", "Lot", true) + layerRow("labels", "Label kode lot", true) +
      layerRow("regions", "Batas wilayah (" + data.regions.features.length + ")", true) +
      layerRow("zones", "Batas zona (" + data.zones.features.length + ")", true) +
      layerRow("delineations", "Delineasi LoI (" + data.delineations.features.length + ")", false, "#e8742a") +
      layerRow("registers", "Wilayah perusahaan / booking (" + data.registers.features.length + ")", false, "#1e8a5c") + "</div>";
    if (data.korwil.features.length || data.command_plots.features.length) {
      html += "<div class='kw-layer-group'><strong>Pembebasan lahan</strong>" +
        layerRow("korwil", "Korwil (" + data.korwil.features.length + ")", false) +
        layerRow("command_plots", "Bidang penguasaan / C&C (" + data.command_plots.features.length + ")", false) + "</div>";
    }
    if (data.overlays.length) {
      html += "<div class='kw-layer-group'><strong>Lapisan referensi</strong>" + data.overlays.map(function (o) {
        return layerRow("overlay:" + o.id, o.name + " · " + o.kind, false, o.color);
      }).join("") + "</div>";
    }
    if (data.live.length) {
      html += "<div class='kw-layer-group'><strong>Lapisan langsung (ArcGIS)</strong>" + data.live.map(function (o) {
        return layerRow("live:" + o.id, o.name, false, o.color);
      }).join("") + "</div>";
    }
    $("kw-layer-list").innerHTML = html;
  }

  $("kw-layer-list").addEventListener("change", function (event) {
    var key = event.target.getAttribute("data-layer");
    if (!key) { return; }
    var on = event.target.checked;
    if (key === "lots") {
      ["lots-fill", "lots-line"].forEach(function (id) { map.setLayoutProperty(id, "visibility", on ? "visible" : "none"); });
    } else if (key === "labels") {
      renderLabels();
    } else if (key.indexOf("overlay:") === 0) {
      toggleOverlay(key.split(":")[1], on, event.target);
    } else if (key.indexOf("live:") === 0) {
      toggleLive(key.split(":")[1], on, event.target);
    } else {
      setVisible(key, on);
    }
  });

  function toggleOverlay(id, on, box) {
    var source = "ov" + id;
    if (!on) { setVisible(source, false); return; }
    if (loadedOverlays[id]) { setVisible(source, true); return; }
    box.disabled = true;
    api(urls.overlay.replace("/0.json", "/" + id + ".json")).then(function (collection) {
      addPolygonLayers(source, collection, { visible: true, opacity: 0.3, before: "lots-fill" });
      ["-fill", "-line", "-point"].forEach(function (suffix) {
        map.on("click", source + suffix, function (event) {
          if (map.queryRenderedFeatures(event.point, { layers: ["lots-fill"] }).length) { return; }
          popup(event, source, event.features[0].properties);
        });
      });
      loadedOverlays[id] = true;
    }).catch(function (error) { toast(error.message, true); box.checked = false; })
      .then(function () { box.disabled = false; });
  }

  function liveUrl(id) {
    var b = map.getBounds();
    return urls.live.replace("/0.json", "/" + id + ".json") + "?bbox=" + [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map(function (v) { return v.toFixed(4); }).join(",");
  }

  function toggleLive(id, on, box) {
    var source = "live" + id;
    if (!on) { setVisible(source, false); delete liveTimers[id]; return; }
    liveTimers[id] = true;
    var layer = data.live.filter(function (l) { return String(l.id) === String(id); })[0] || {};
    api(liveUrl(id)).then(function (collection) {
      if (map.getSource(source)) { map.getSource(source).setData(collection); setVisible(source, true); }
      else {
        addPolygonLayers(source, collection, { visible: true, color: layer.color, opacity: 0.25, before: "lots-fill" });
        ["-fill", "-line", "-point"].forEach(function (suffix) {
          map.on("click", source + suffix, function (event) {
            if (map.queryRenderedFeatures(event.point, { layers: ["lots-fill"] }).length) { return; }
            popup(event, source, event.features[0].properties);
          });
        });
      }
    }).catch(function (error) { toast(error.message, true); box.checked = false; delete liveTimers[id]; });
  }

  var liveDebounce = null;
  function refreshLive() {
    clearTimeout(liveDebounce);
    liveDebounce = setTimeout(function () {
      Object.keys(liveTimers).forEach(function (id) {
        api(liveUrl(id)).then(function (collection) { if (map.getSource("live" + id)) { map.getSource("live" + id).setData(collection); } }).catch(function () {});
      });
    }, 600);
  }

  function renderLabels() {
    labels.forEach(function (marker) { marker.remove(); });
    labels = [];
    var box = document.querySelector("[data-layer=labels]");
    if (box && !box.checked) { return; }
    if (!data || map.getZoom() < 12) { return; }
    // Lot terbesar diberi label lebih dulu; label yang bertumpuk dengan label
    // lain disembunyikan agar kode tetap terbaca (muncul saat diperbesar).
    var canvas = map.getCanvas();
    var width = canvas.clientWidth, height = canvas.clientHeight;
    var placed = [];
    visibleIds.slice().sort(function (a, b) {
      return (lotsById[b].properties.area_m2 || 0) - (lotsById[a].properties.area_m2 || 0);
    }).forEach(function (id) {
      var p = lotsById[id].properties;
      if (!p.center) { return; }
      var point = map.project(p.center);
      if (point.x < 0 || point.y < 0 || point.x > width || point.y > height) { return; }
      var half = p.code.length * 3.6 + 6;
      var box = [point.x - half, point.y - 9, point.x + half, point.y + 9];
      var clash = placed.some(function (o) { return box[0] < o[2] && box[2] > o[0] && box[1] < o[3] && box[3] > o[1]; });
      if (clash) { return; }
      placed.push(box);
      var el = document.createElement("div");
      el.className = "kw-label";
      el.textContent = p.code;
      labels.push(new maplibregl.Marker({ element: el }).setLngLat(p.center).addTo(map));
    });
  }

  // ------------------------------------------------------------------ filter & ringkasan

  function applyFilters() {
    var q = $("kw-cari").value.trim().toLowerCase();
    var region = $("kw-wilayah").value, zone = $("kw-zona").value, stage = $("kw-tahap").value, use = $("kw-guna").value;
    visibleIds = data.lots.features.filter(function (f) {
      var p = f.properties;
      if (region && String(p.region_id) !== region) { return false; }
      if (zone && String(p.zone_id) !== zone) { return false; }
      if (stage !== "" && String(p.stage_order) !== stage) { return false; }
      if (use && String(p.use_id) !== use) { return false; }
      if (q && (p.code + " " + p.name + " " + p.investor + " " + p.request + " " + p.registers.join(" ")).toLowerCase().indexOf(q) === -1) { return false; }
      return true;
    }).map(function (f) { return f.properties.id; });
    var filter = ["in", ["get", "id"], ["literal", visibleIds]];
    map.setFilter("lots-fill", filter);
    map.setFilter("lots-line", filter);
    map.getSource("massing").setData(massing());
    renderSummary();
    renderList();
    renderLegend();
    renderLabels();
  }

  function aggregate(ids) {
    var total = { lots: 0, area: 0, forest: 0, control: 0, investment: 0, workforce: 0, investors: {}, registers: {}, classes: {}, groups: {} };
    ids.forEach(function (id) {
      var p = lotsById[id].properties;
      total.lots += 1;
      total.area += p.area_m2;
      total.forest += p.forest_hpl_m2;
      total.control += p.control_m2;
      total.investment += p.investment;
      total.workforce += p.workforce;
      if (p.investor) { total.investors[p.investor] = true; }
      p.registers.forEach(function (name) { total.registers[name] = true; });
      Object.keys(p.forest || {}).forEach(function (key) { total.classes[key] = (total.classes[key] || 0) + p.forest[key]; });
      var g = total.groups[p.stage_group] || (total.groups[p.stage_group] = { color: p.stage_color, area: 0, lots: 0 });
      g.area += p.area_m2; g.lots += 1;
    });
    return total;
  }

  function stackBar(groups, area) {
    return "<div class='kw-stack'>" + Object.keys(groups).map(function (key) {
      var g = groups[key];
      return "<span style='width:" + (area ? (g.area * 100 / area) : 0).toFixed(2) + "%;background:" + esc(g.color) + "' title='" + esc(key + ": " + g.lots + " lot, " + ha(g.area)) + "'></span>";
    }).join("") + "</div><ul class='kw-legend'>" + Object.keys(groups).map(function (key) {
      var g = groups[key];
      return "<li><i style='background:" + esc(g.color) + "'></i>" + esc(key) + ": " + g.lots + " · " + ha(g.area) + "</li>";
    }).join("") + "</ul>";
  }

  function renderSummary() {
    var t = aggregate(visibleIds);
    $("kw-summary").innerHTML =
      "<div class='kw-kpis small'>" +
      "<div><b>" + num(t.lots) + "</b><span>Lot · " + ha(t.area) + "</span></div>" +
      "<div><b>" + kpi(ha(t.forest)) + "</b><span>Hutan perlu HPL</span></div>" +
      "<div><b>" + kpi(ha(t.control)) + "</b><span>C&C terukur</span></div>" +
      "<div><b>" + kpi(rp(t.investment)) + "</b><span>Rencana investasi</span></div></div>" +
      stackBar(t.groups, t.area);
  }

  function renderList() {
    $("kw-count").textContent = "(" + visibleIds.length + ")";
    var rows = visibleIds.slice().sort(function (a, b) { return lotsById[a].properties.code.localeCompare(lotsById[b].properties.code, "id", { numeric: true }); });
    $("kw-list").innerHTML = rows.map(function (id) {
      var p = lotsById[id].properties;
      return "<li data-lot='" + id + "'" + (current === id ? " class='current'" : "") + "><label class='kw-pick'><input type='checkbox' data-pick='" + id + "'" + (selected[id] ? " checked" : "") + " aria-label='Pilih " + esc(p.code) + "'></label>" +
        "<button type='button' data-open='" + id + "'><i class='kw-dot' style='background:" + esc(p.stage_color) + "'></i><b>" + esc(p.code) + "</b> " + esc(p.name) +
        "<span class='help'>" + esc([p.use, ha(p.area_m2), p.stage || "belum diisi", p.investor].filter(Boolean).join(" · ")) + "</span></button></li>";
    }).join("") || "<li class='help'>Tidak ada lot yang cocok.</li>";
  }

  function renderLegend() {
    var html = "";
    if (colorMode === "status") {
      html = Object.keys(data.status_colors).map(function (k) { var s = data.status_colors[k]; return "<li><i style='background:" + esc(s.color) + "'></i>" + esc(s.label) + "</li>"; }).join("");
    } else if (colorMode === "guna") {
      html = data.land_uses.map(function (u) { return "<li><i style='background:" + esc(u.color) + "'></i>" + esc(u.name) + "</li>"; }).join("");
    } else if (colorMode === "tahap") {
      var seen = {};
      data.stages.forEach(function (s) { if (!seen[s.group]) { seen[s.group] = s.color; } });
      html = Object.keys(seen).map(function (g) { return "<li><i style='background:" + esc(seen[g]) + "'></i>" + esc(g) + "</li>"; }).join("") + "<li><i style='background:#8c9aa8'></i>Belum diisi</li>";
    }
    $("kw-legend").innerHTML = html ? "<ul class='kw-legend'>" + html + "</ul>" : "";
  }

  ["kw-wilayah", "kw-zona", "kw-tahap", "kw-guna"].forEach(function (id) {
    $(id).addEventListener("change", function () {
      if (id === "kw-wilayah") { $("kw-zona").value = ""; fillFilters(); }
      applyFilters();
    });
  });
  var searchTimer = null;
  $("kw-cari").addEventListener("input", function () { clearTimeout(searchTimer); searchTimer = setTimeout(applyFilters, 250); });
  $("kw-warna").addEventListener("change", function () {
    colorMode = this.value;
    map.setPaintProperty("lots-fill", "fill-color", colorExpression());
    renderLegend();
  });
  $("kw-list").addEventListener("click", function (event) {
    var open = event.target.closest("[data-open]");
    if (open) { openLot(parseInt(open.getAttribute("data-open"), 10), true); }
  });
  $("kw-list").addEventListener("change", function (event) {
    var id = event.target.getAttribute("data-pick");
    if (id) { toggleSelect(parseInt(id, 10), event.target.checked); }
  });

  // ------------------------------------------------------------------ pilih banyak lot

  function toggleSelect(id, force) {
    var on = force === undefined ? !selected[id] : force;
    if (on) { selected[id] = true; } else { delete selected[id]; }
    map.setFeatureState({ source: "lots", id: id }, { selected: on });
    var box = document.querySelector("[data-pick='" + id + "']");
    if (box) { box.checked = on; }
    renderSelection();
  }

  function renderSelection() {
    var ids = Object.keys(selected).map(Number).filter(function (id) { return lotsById[id]; });
    var box = $("kw-selection");
    if (ids.length < 1) { box.hidden = true; box.innerHTML = ""; return; }
    var t = aggregate(ids);
    var codes = ids.map(function (id) { return lotsById[id].properties.code; });
    var classes = Object.keys(t.classes).sort(function (a, b) { return t.classes[b] - t.classes[a]; });
    box.hidden = false;
    box.innerHTML = "<h3>" + ids.length + " lot dipilih</h3>" +
      "<div class='kw-kpis small'><div><b>" + kpi(ha(t.area)) + "</b><span>Total luas</span></div>" +
      "<div><b>" + kpi(ha(t.forest)) + "</b><span>Hutan perlu HPL</span></div>" +
      "<div><b>" + kpi(ha(t.control)) + "</b><span>C&C terukur</span></div>" +
      "<div><b>" + kpi(rp(t.investment)) + "</b><span>Investasi · " + num(t.workforce) + " TK</span></div></div>" +
      "<p class='help'><b>Investor:</b> " + (esc(Object.keys(t.investors).join(", ")) || "–") + "<br><b>Perusahaan/booking:</b> " + (esc(Object.keys(t.registers).join(", ")) || "–") + "</p>" +
      (classes.length ? "<p class='help'><b>Kelas hutan:</b> " + classes.map(function (k) { return esc(k) + " " + ha(t.classes[k]); }).join(" · ") + "</p>" : "") +
      stackBar(t.groups, t.area) +
      "<p class='help'>" + esc(codes.join(", ")) + "</p>" +
      "<div class='kw-row'><a class='button' href='/portal/kawasan/lot-terpilih.kml?lahan=" + encodeURIComponent(codes.join(",")) + "'>KML</a>" +
      "<a class='button' target='_blank' rel='noopener' href='/portal/kawasan/lampiran-peta/?lahan=" + encodeURIComponent(codes.join(",")) + "'>Lampiran peta</a>" +
      "<button type='button' class='button' id='kw-zoom-sel'>Perbesar</button><button type='button' class='button' id='kw-clear-sel'>Bersihkan</button></div>";
    $("kw-clear-sel").addEventListener("click", function () { ids.forEach(function (id) { toggleSelect(id, false); }); });
    $("kw-zoom-sel").addEventListener("click", function () {
      var b = boundsOf(ids.map(function (id) { return lotsById[id]; }));
      if (b) { map.fitBounds(b, { padding: 40 }); }
    });
  }

  // ------------------------------------------------------------------ 3D

  var is3d = false;
  $("kw-3d").addEventListener("click", function () {
    is3d = !is3d;
    this.setAttribute("aria-pressed", is3d ? "true" : "false");
    this.classList.toggle("active", is3d);
    map.setLayoutProperty("massing", "visibility", is3d ? "visible" : "none");
    map.easeTo({ pitch: is3d ? 55 : 0, bearing: is3d ? -20 : 0, duration: 800 });
  });

  // ------------------------------------------------------------------ rincian lot

  var activeTab = "ringkas";
  var detail = null;

  document.querySelectorAll("#kw-drawer [data-tab]").forEach(function (tab) {
    tab.addEventListener("click", function () {
      activeTab = tab.getAttribute("data-tab");
      document.querySelectorAll("#kw-drawer [data-tab]").forEach(function (t) { t.classList.toggle("active", t === tab); t.setAttribute("aria-selected", t === tab ? "true" : "false"); });
      renderDetail();
    });
  });
  $("kw-d-close").addEventListener("click", function () {
    $("kw-drawer").hidden = true;
    if (current) { map.setFeatureState({ source: "lots", id: current }, { current: false }); }
    current = null;
    renderList();
  });

  // Laci rincian menutupi sisi kanan peta di layar lebar: geser fokus ke kiri.
  function drawerPadding(base) {
    var drawer = $("kw-drawer"), box = $("kw-map");
    var right = base;
    if (!drawer.hidden && drawer.offsetWidth < box.clientWidth * 0.7) { right += drawer.offsetWidth; }
    return { top: base, bottom: base, left: base, right: right };
  }

  function openLot(id, fly) {
    if (current) { map.setFeatureState({ source: "lots", id: current }, { current: false }); }
    current = id;
    map.setFeatureState({ source: "lots", id: id }, { current: true });
    $("kw-drawer").hidden = false;
    $("kw-d-title").textContent = lotsById[id] ? lotsById[id].properties.code : "";
    $("kw-d-body").innerHTML = "<p class='help'>Memuat…</p>";
    if (fly && lotsById[id]) {
      var b = boundsOf([lotsById[id]]);
      if (b) { map.fitBounds(b, { padding: drawerPadding(80), maxZoom: 16 }); }
    }
    renderList();
    api(urls.lot.replace("/0.json", "/" + id + ".json")).then(function (body) { detail = body; renderDetail(); })
      .catch(function (error) { $("kw-d-body").innerHTML = "<p class='kw-late'>" + esc(error.message) + "</p>"; });
  }

  function row(label, value) {
    return value === "" || value === null || value === undefined ? "" : "<tr><th>" + esc(label) + "</th><td>" + value + "</td></tr>";
  }

  function badge(text, color) { return "<span class='kw-badge' style='background:" + esc(color) + ";color:#fff'>" + esc(text) + "</span>"; }

  function renderDetail() {
    if (!detail) { return; }
    var d = detail;
    $("kw-d-title").textContent = d.code + " · " + d.name;
    var html = "";
    if (activeTab === "ringkas") {
      html += "<p>" + badge(d.status_label, d.status_color) + " " + badge(d.stage || "Tahap belum diisi", d.stage_color) + "</p>";
      html += "<table class='kw-mini'>" +
        row("Wilayah / zona", esc([d.region, d.zone].filter(Boolean).join(" · "))) +
        row("No. lot", esc(d.sublot)) + row("Pulau", esc(d.island)) + row("Status kawasan bebas", esc(d.free_zone)) +
        row("Peruntukan", esc(d.use || d.zoning)) + row("Kecamatan / kelurahan", esc([d.district, d.village].filter(Boolean).join(" · "))) +
        row("Luas", ha(d.area_m2)) + row("Status lahan", esc(d.plot_status)) + row("Tampil di portal", esc(d.visibility) + (d.published ? "" : " (tersembunyi)")) +
        row("Investor", esc(d.investor)) + row("Permintaan / LoI", d.request ? "<a href='" + esc(d.request_url) + "'>" + esc(d.request) + "</a>" : "") +
        row("Bidang usaha", esc(d.business_field)) + row("Rencana bangunan", esc(d.building_plan)) +
        row("Nilai investasi", d.investment ? rp(d.investment) : "") + row("Tenaga kerja", d.workforce ? num(d.workforce) : "") +
        row("Kebutuhan utilitas", esc(d.utility_needs)) +
        row("PIC internal", esc(d.pic_internal)) + row("PIC investor", esc([d.pic_investor, d.contact].filter(Boolean).join(" · "))) +
        row("Mulai / jangka", esc([d.start_date, d.term_years ? d.term_years + " tahun" : ""].filter(Boolean).join(" · "))) +
        row("Harga IPL", d.ipl_rate ? rp(d.ipl_rate) + "/m²/tahun · " + rp(d.ipl_year) + "/tahun" : "") +
        row("Perusahaan / booking", esc(d.registers.join(", "))) +
        row("Catatan internal", esc(d.note)) + "</table>";
      html += "<h4>Kawasan hutan di dalam lot</h4>" + classTable(d.forest, d.area_m2) + "<p class='help'>Perlu HPL: <b>" + ha(d.forest_hpl_m2) + "</b></p>";
      html += "<h4>Penguasaan lahan (Clean & Clear)</h4>" + classTable(d.control, d.area_m2) + "<p class='help'>Terukur: <b>" + ha(d.control_m2) + "</b> (" + num(d.control_pct, 1) + "% luas lot)" + (d.metrics_at ? " · dihitung " + esc(new Date(d.metrics_at).toLocaleString("id-ID")) : "") + "</p>";
      html += "<div class='kw-row kw-actions'>";
      if (d.can_edit) {
        html += "<a class='button' href='" + esc(d.admin_url) + "'>Ubah data lot</a><a class='button' href='" + esc(d.plot_admin_url) + "'>Ubah batas / lahan</a>";
        if (d.loi_open) { html += "<button type='button' class='button' data-act='tutup'>Tutup untuk LoI</button>"; }
        else if (d.can_open) { html += "<button type='button' class='button' data-act='buka'>Buka untuk LoI</button>"; }
        html += "<button type='button' class='button' data-act='hitung'>Hitung ulang hutan & C&C</button>";
      }
      if (d.portal_url) { html += "<a class='button' target='_blank' rel='noopener' href='" + esc(d.portal_url) + "'>Lihat di portal</a>"; }
      html += "<button type='button' class='button' data-select='" + d.id + "'>" + (selected[d.id] ? "Lepas dari pilihan" : "Tambah ke pilihan") + "</button></div>";
    } else if (activeTab === "ruang") {
      var e = d.envelope;
      if (!e) { html += "<p class='help'>Peruntukan lot belum diisi, kapasitas tidak dapat dihitung.</p>"; }
      else {
        html += "<p class='help'>Ketentuan indikatif peruntukan <b>" + esc(d.use) + "</b> (ubah di Peruntukan & intensitas ruang).</p><table class='kw-mini'>" +
          row("KDB", num(e.kdb, 1) + "%") + row("KLB", num(e.klb, 2)) + row("KDH minimum", num(e.kdh, 1) + "%") +
          row("Maks. lantai × tinggi", e.max_floors + " × " + num(e.floor_height, 1) + " m") + row("GSB", num(e.gsb, 1) + " m") +
          row("Luas tapak maks.", num(e.footprint_m2) + " m²") + row("Luas lantai (GFA) maks.", num(e.gfa_m2) + " m²") +
          row("GFA efektif", num(e.gfa_effective_m2) + " m²") + row("Jumlah lantai", e.floors + (e.limited_by_height ? " (dibatasi tinggi; KLB memungkinkan " + e.floors_by_klb + ")" : "")) +
          row("Tinggi bangunan", num(e.height_m, 1) + " m") + row("RTH minimum", num(e.rth_min_m2) + " m²") + "</table>" +
          "<button type='button' class='button' id='kw-fly3d'>Lihat 3D lot ini</button>";
      }
    } else if (activeTab === "progres") {
      html += "<div class='kw-bar'><span style='width:" + d.progress + "%'></span></div><p class='help'>" + d.progress + "% alur kerja sama</p>";
      html += "<ol class='kw-timeline'>" + d.timeline.map(function (s) {
        return "<li class='" + (s.done ? "done" : "") + (s.current ? " current" : "") + "' style='--c:" + esc(s.color) + "'><span>" + s.order + "</span>" + esc(s.name) + (s.date ? " <em>" + esc(s.date.split("-").reverse().join("-")) + "</em>" : "") + "</li>";
      }).join("") + "</ol>";
      if (d.can_stage) {
        html += "<form class='kw-form' data-form='tahap'><label>Ubah tahap <select name='tahap'><option value='-1'>Belum diisi</option>" +
          data.stages.map(function (s) { return "<option value='" + s.order + "'" + (s.order === d.stage_order ? " selected" : "") + ">" + s.order + " · " + esc(s.name) + "</option>"; }).join("") +
          "</select></label><input name='catatan' maxlength='500' placeholder='Catatan'><button class='button'>Simpan</button></form>";
      }
      Object.keys(TRACKS).forEach(function (track) {
        var steps = data.tracks[track];
        var value = d[track];
        html += "<h4>" + esc(TRACKS[track]) + "</h4><ol class='kw-steps'>" + steps.map(function (label, i) {
          return "<li class='" + (i <= value ? "done" : "") + (i === value ? " current" : "") + "'>" + esc(label) + "</li>";
        }).join("") + "</ol>";
        var note = track === "pl" ? d.pl_note : (track === "cc" ? d.cc_note : "");
        if (note) { html += "<p class='help'>" + esc(note) + "</p>"; }
        if (d.can_stage) {
          html += "<form class='kw-form' data-form='" + track + "'><select name='langkah' aria-label='Tahap " + esc(TRACKS[track]) + "'>" + steps.map(function (label, i) {
            return "<option value='" + i + "'" + (i === value ? " selected" : "") + ">" + i + " · " + esc(label) + "</option>";
          }).join("") + "</select><input name='catatan' maxlength='255' placeholder='Catatan'><button class='button'>Simpan</button></form>";
        }
      });
      html += "<h4>Riwayat</h4><ul class='kw-events'>" + (d.events.map(function (e) {
        return "<li><b>" + esc(e.track) + "</b>: " + esc(e.from ? e.from + " → " : "") + esc(e.to) + "<br><span class='help'>" + esc(e.at) + (e.by ? " · " + esc(e.by) : "") + (e.note ? " · " + esc(e.note) : "") + "</span></li>";
      }).join("") || "<li class='help'>Belum ada riwayat.</li>") + "</ul>";
      if (d.tasks.length) {
        html += "<h4>Tugas</h4><ul class='kw-events'>" + d.tasks.map(function (t) { return "<li>" + esc(t.title) + " · " + esc(t.status) + (t.due ? " · " + esc(t.due) : "") + (t.overdue ? " <b class='kw-late'>terlambat</b>" : "") + "</li>"; }).join("") + "</ul>";
      }
    } else if (activeTab === "surat") {
      html += "<ul class='kw-events'>" + (d.letters.map(function (l) {
        return "<li><b>" + esc(l.date.split("-").reverse().join("-")) + "</b> · " + esc(l.direction) + (l.number ? " · " + esc(l.number) : "") + "<br>" + esc(l.subject) +
          "<br><span class='help'>" + esc([l.party, l.stage].filter(Boolean).join(" · ")) + "</span>" +
          (l.link ? " <a href='" + esc(l.link) + "' target='_blank' rel='noopener noreferrer'>tautan</a>" : "") +
          (l.file ? " <a href='" + esc(l.file) + "' target='_blank' rel='noopener'>berkas</a>" : "") + "</li>";
      }).join("") || "<li class='help'>Belum ada surat. Tanggal tiap tahap diambil dari surat paling awal untuk tahap itu.</li>") + "</ul>";
      if (d.can_letter) {
        html += "<form class='kw-form kw-letter' data-form='surat' enctype='multipart/form-data'><h4>Catat surat</h4>" +
          "<label>Tanggal <input type='date' name='date' required value='" + new Date().toISOString().slice(0, 10) + "'></label>" +
          "<label>Arah <select name='direction'><option value='masuk'>Masuk</option><option value='keluar'>Keluar</option></select></label>" +
          "<label>Nomor <input name='number' maxlength='120'></label><label>Dari / kepada <input name='party' maxlength='255'></label>" +
          "<label>Perihal <input name='subject' maxlength='255' required></label>" +
          "<label>Tahap <select name='stage'><option value=''>—</option>" + data.stages.map(function (s) { return "<option value='" + s.order + "'>" + s.order + " · " + esc(s.name) + "</option>"; }).join("") + "</select></label>" +
          "<label>Tautan <input type='url' name='link' maxlength='500' placeholder='https://'></label>" +
          "<label>Berkas (PDF/JPG/PNG ≤10 MB) <input type='file' name='file' accept='.pdf,.jpg,.jpeg,.png'></label>" +
          "<button class='button default'>Simpan surat</button></form>";
      }
    }
    $("kw-d-body").innerHTML = html;
    var fly = $("kw-fly3d");
    if (fly) {
      fly.addEventListener("click", function () {
        if (!is3d) { $("kw-3d").click(); }
        var b = boundsOf([lotsById[d.id]]);
        if (b) { map.fitBounds(b, { padding: drawerPadding(60), maxZoom: 17, pitch: 60, bearing: -20 }); }
      });
    }
  }

  function classTable(classes, area) {
    var keys = Object.keys(classes || {});
    if (!keys.length) { return "<p class='help'>Tidak ada irisan.</p>"; }
    return "<table class='kw-mini'>" + keys.map(function (k) {
      return "<tr><th>" + esc(k) + "</th><td>" + ha(classes[k]) + " (" + num(area ? classes[k] * 100 / area : 0, 1) + "%)</td></tr>";
    }).join("") + "</table>";
  }

  $("kw-d-body").addEventListener("click", function (event) {
    var act = event.target.closest("[data-act]");
    if (act) { post({ aksi: act.getAttribute("data-act") }, act); return; }
    var pick = event.target.closest("[data-select]");
    if (pick) { toggleSelect(parseInt(pick.getAttribute("data-select"), 10)); renderDetail(); }
  });
  $("kw-d-body").addEventListener("submit", function (event) {
    var form = event.target.closest("[data-form]");
    if (!form) { return; }
    event.preventDefault();
    var body = new FormData(form);
    var kind = form.getAttribute("data-form");
    body.set("aksi", kind === "tahap" ? "tahap" : kind);
    post(body, form.querySelector("button"));
  });

  function post(values, button) {
    if (!detail) { return; }
    var body = values instanceof FormData ? values : new FormData();
    if (!(values instanceof FormData)) { Object.keys(values).forEach(function (k) { body.set(k, values[k]); }); }
    if (button) { button.disabled = true; }
    api(urls.lot.replace("/0.json", "/" + detail.id + "/aksi/"), { method: "POST", body: body }).then(function (fresh) {
      detail = fresh;
      toast("Tersimpan.");
      renderDetail();
      return load();
    }).catch(function (error) { toast(error.message, true); if (button) { button.disabled = false; } });
  }

  map.on("load", load);
  map.on("moveend", function () { if (data) { renderLabels(); } });

  // Real time (simlahan/live.js): lot/tahap yang diubah petugas lain langsung
  // tampil tanpa memuat ulang halaman; panel rincian & filter tetap.
  var liveTimer = null;
  document.addEventListener("simlahan:berubah", function (event) {
    event.preventDefault();
    clearTimeout(liveTimer);
    liveTimer = setTimeout(function () { if (data) { load(true); } }, 1000);
  });
})();
