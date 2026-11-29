/* Peta rekap siap cetak: lot diwarnai tahap kerja sama, lalu jadi gambar. */
(function () {
  "use strict";
  var box = document.getElementById("rekap-peta");
  var button = document.getElementById("rekap-cetak");
  var image = document.getElementById("rekap-gambar");
  if (!box || !window.maplibregl) { if (button) { button.disabled = false; button.textContent = "Cetak"; button.onclick = function () { window.print(); }; } return; }

  function ready(label) {
    button.disabled = false;
    button.textContent = label || "Cetak";
  }
  button.addEventListener("click", function () { window.print(); });

  var map = new maplibregl.Map({
    container: box,
    center: [parseFloat(box.dataset.lng), parseFloat(box.dataset.lat)],
    zoom: parseFloat(box.dataset.zoom) || 11,
    preserveDrawingBuffer: true,
    attributionControl: { compact: false },
    interactive: true,
    style: {
      version: 8,
      sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap" } },
      layers: [{ id: "latar", type: "background", paint: { "background-color": "#f2f2f2" } }, { id: "osm", type: "raster", source: "osm", paint: { "raster-saturation": -0.6 } }]
    }
  });

  function snapshot() {
    try { image.src = map.getCanvas().toDataURL("image/png"); } catch (e) { /* kanvas tercemar: cetak peta langsung */ }
    ready("Cetak");
  }

  function walk(coords, b) {
    if (typeof coords[0] === "number") {
      b[0] = Math.min(b[0], coords[0]); b[1] = Math.min(b[1], coords[1]);
      b[2] = Math.max(b[2], coords[0]); b[3] = Math.max(b[3], coords[1]);
      return;
    }
    coords.forEach(function (c) { walk(c, b); });
  }

  map.on("load", function () {
    map.resize();
    fetch(box.dataset.url, { credentials: "same-origin" }).then(function (r) { if (!r.ok) { throw new Error(); } return r.json(); }).then(function (data) {
      var region = box.dataset.region;
      var lots = data.lots.features.filter(function (f) { return !region || String(f.properties.region_id) === region; });
      var collection = { type: "FeatureCollection", features: lots };
      map.addSource("lots", { type: "geojson", data: collection });
      map.addLayer({ id: "lots", type: "fill", source: "lots", paint: { "fill-color": ["get", "stage_color"], "fill-opacity": 0.7 } });
      map.addLayer({ id: "lots-line", type: "line", source: "lots", paint: { "line-color": "#333", "line-width": 0.6 } });
      var b = [180, 90, -180, -90];
      lots.forEach(function (f) { if (f.geometry) { walk(f.geometry.coordinates, b); } });
      if (b[0] <= b[2]) { map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 30, duration: 0 }); }
      map.once("idle", snapshot);
    }).catch(function () { ready("Cetak (peta gagal dimuat)"); });
  });
  setTimeout(function () { if (button.disabled) { snapshot(); } }, 15000);
})();
