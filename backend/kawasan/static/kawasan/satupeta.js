/* Mesin peta bersama Kerja Sama Kawasan (MapLibre): dipakai peta publik
 * (peta-publik.js) dan ruang kerja petugas (ruang-kerja.js).
 *
 * Isi: templat HTML yang otomatis lolos-escape, format angka Indonesia, tema
 * gelap/terang, peta dasar, bingkai koordinat (garis tepi peta cetak yang
 * bergerak mengikuti peta), label lot, simulasi massa bangunan 3D, alat ukur,
 * dan kotak cari cepat. */
window.SatuPeta = (function () {
  "use strict";

  // ------------------------------------------------------------ HTML aman

  class Aman { constructor(teks) { this.teks = teks; } toString() { return this.teks; } }
  const TANDA = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  const esc = (nilai) => String(nilai === null || nilai === undefined ? "" : nilai).replace(/[&<>"']/g, (c) => TANDA[c]);
  const isi = (nilai) => {
    if (nilai === null || nilai === undefined || nilai === false) { return ""; }
    if (nilai instanceof Aman) { return nilai.teks; }
    if (Array.isArray(nilai)) { return nilai.map(isi).join(""); }
    return esc(nilai);
  };
  /** h`<b>${teks}</b>`: semua sisipan di-escape kecuali hasil h`` lain. */
  const h = (potongan, ...nilai) => new Aman(potongan.reduce((hasil, teks, i) => hasil + teks + (i < nilai.length ? isi(nilai[i]) : ""), ""));
  const pasang = (elemen, html) => { elemen.innerHTML = isi(html); return elemen; };
  const ikon = (nama) => new Aman(`<svg class="ik" aria-hidden="true"><use href="#ik-${esc(nama)}"></use></svg>`);
  const $ = (id) => document.getElementById(id);

  // ------------------------------------------------------------ angka

  const angka = (nilai, desimal = 0) => Number(nilai || 0).toLocaleString("id-ID", { minimumFractionDigits: desimal, maximumFractionDigits: desimal });
  const ha = (m2) => `${angka((m2 || 0) / 10000, 2)} ha`;
  const rp = (nilai) => `Rp${angka(nilai)}`;
  const rpRingkas = (nilai) => {
    const n = Number(nilai || 0);
    for (const [batas, satuan] of [[1e12, "triliun"], [1e9, "miliar"], [1e6, "juta"]]) {
      if (Math.abs(n) >= batas) { return `Rp${(n / batas).toLocaleString("id-ID", { maximumFractionDigits: 2 })} ${satuan}`; }
    }
    return rp(n);
  };
  const tanggal = (iso) => (iso ? iso.slice(0, 10).split("-").reverse().join("-") : "");
  const dms = (nilai, positif, negatif, detik = true) => {
    const mutlak = Math.abs(nilai);
    let total = Math.round(mutlak * (detik ? 3600 : 60));
    const d = Math.floor(total / (detik ? 3600 : 60));
    total -= d * (detik ? 3600 : 60);
    const m = detik ? Math.floor(total / 60) : total;
    const s = detik ? total % 60 : 0;
    const dua = (x) => String(x).padStart(2, "0");
    return `${d}°${dua(m)}′${detik ? `${dua(s)}″` : ""} ${nilai < 0 ? negatif : positif}`;
  };
  const koordinat = (lng, lat) => `${dms(lat, "LU", "LS")}, ${dms(lng, "BT", "BB")}`;
  const kurangGerak = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const sempit = () => window.matchMedia("(max-width: 820px)").matches;

  // ------------------------------------------------------------ jaringan & pesan

  function csrf() {
    const kolom = document.querySelector("input[name=csrfmiddlewaretoken]");
    return kolom ? kolom.value : "";
  }
  async function api(url, pilihan = {}) {
    const kepala = { Accept: "application/json" };
    if (pilihan.method && pilihan.method !== "GET") { kepala["X-CSRFToken"] = csrf(); }
    let jawaban;
    try {
      jawaban = await fetch(url, { credentials: "same-origin", ...pilihan, headers: { ...kepala, ...(pilihan.headers || {}) } });
    } catch (galat) {
      throw new Error("Tidak dapat terhubung ke server. Periksa jaringan Anda lalu coba lagi.");
    }
    const jenis = jawaban.headers.get("Content-Type") || "";
    const badan = jenis.includes("json") ? await jawaban.json().catch(() => ({})) : {};
    if (jawaban.status === 401 || (jawaban.ok && jawaban.redirected && !jenis.includes("json"))) {
      throw new Error("Sesi Anda berakhir. Muat ulang halaman lalu masuk lagi.");
    }
    if (!jawaban.ok) {
      throw new Error(badan.error || (jawaban.status === 403 ? "Akun Anda tidak berhak melakukan ini." : `Permintaan gagal (${jawaban.status}). Coba lagi.`));
    }
    return badan;
  }
  function pesan(teks, galat = false, aksi = null) {
    let kotak = $("sp-pesan");
    if (!kotak) {
      kotak = document.createElement("div");
      kotak.id = "sp-pesan";
      kotak.className = "sp-pesan";
      kotak.setAttribute("role", "status");
      kotak.setAttribute("aria-live", "polite");
    }
    // Di atas <dialog> yang sedang terbuka agar tetap terbaca.
    const wadah = document.querySelector("dialog[open]") || document.body;
    if (kotak.parentNode !== wadah) { wadah.appendChild(kotak); }
    pasang(kotak, h`<span>${teks}</span>${aksi && h`<button type="button" class="sp-tautan">${aksi.label}</button>`}`);
    if (aksi) { kotak.querySelector("button").addEventListener("click", () => { kotak.classList.remove("tampil"); aksi.jalan(); }); }
    kotak.classList.toggle("galat", galat);
    kotak.classList.add("tampil");
    clearTimeout(kotak.jeda);
    kotak.jeda = setTimeout(() => kotak.classList.remove("tampil"), galat || aksi ? 9000 : 4500);
  }

  // ------------------------------------------------------------ tema

  const KUNCI_TEMA = "satupeta-tema";
  const pendengarTema = [];
  const tema = () => document.documentElement.dataset.tema || "gelap";
  function aturTema(nilai) {
    document.documentElement.dataset.tema = nilai;
    try { localStorage.setItem(KUNCI_TEMA, nilai); } catch (galat) { /* mode privat */ }
    document.querySelectorAll("[data-tema-tombol]").forEach((tombol) => {
      const berikut = nilai === "gelap" ? "terang" : "gelap";
      pasang(tombol, ikon(nilai === "gelap" ? "matahari" : "bulan"));
      tombol.setAttribute("aria-label", `Ganti ke tema ${berikut}`);
      tombol.title = `Tema ${berikut}`;
    });
    pendengarTema.forEach((fn) => fn(nilai));
  }
  document.addEventListener("click", (kejadian) => {
    if (kejadian.target.closest("[data-tema-tombol]")) { aturTema(tema() === "gelap" ? "terang" : "gelap"); }
  });

  // ------------------------------------------------------------ geometri

  const kosong = () => ({ type: "FeatureCollection", features: [] });
  const M_LINTANG = 111320;
  const poligon = (geometri) => (!geometri ? [] : geometri.type === "Polygon" ? [geometri.coordinates] : geometri.type === "MultiPolygon" ? geometri.coordinates : []);
  function batas(fitur) {
    let b = null;
    const telusuri = (k) => {
      if (typeof k[0] === "number") {
        if (!b) { b = [k[0], k[1], k[0], k[1]]; }
        b[0] = Math.min(b[0], k[0]); b[1] = Math.min(b[1], k[1]);
        b[2] = Math.max(b[2], k[0]); b[3] = Math.max(b[3], k[1]);
      } else { k.forEach(telusuri); }
    };
    fitur.forEach((f) => { if (f && f.geometry && f.geometry.coordinates) { telusuri(f.geometry.coordinates); } });
    return b ? [[b[0], b[1]], [b[2], b[3]]] : null;
  }
  function luasCincin(cincin) {
    let jumlah = 0;
    for (let i = 0; i < cincin.length - 1; i += 1) { jumlah += cincin[i][0] * cincin[i + 1][1] - cincin[i + 1][0] * cincin[i][1]; }
    return Math.abs(jumlah) / 2;
  }
  function diDalam(x, y, cincin) {
    let dalam = false;
    for (let i = 0, j = cincin.length - 1; i < cincin.length; j = i, i += 1) {
      const [xi, yi] = cincin[i], [xj, yj] = cincin[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) { dalam = !dalam; }
    }
    return dalam;
  }
  function jarak(a, b) {
    const rad = Math.PI / 180;
    const s = Math.sin(((b[1] - a[1]) * rad) / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin(((b[0] - a[0]) * rad) / 2) ** 2;
    return 12742017.6 * Math.asin(Math.sqrt(s));
  }
  function luasTitik(titik) {
    const lat0 = titik.reduce((n, t) => n + t[1], 0) / titik.length;
    const kx = M_LINTANG * Math.cos((lat0 * Math.PI) / 180);
    return luasCincin([...titik, titik[0]].map(([x, y]) => [x * kx, y * M_LINTANG]));
  }

  /** Bentuk lot sebagai SVG kecil (utara di atas). */
  function siluet(geometri, warna, ukuran = 88) {
    const kotak = batas([{ geometry: geometri }]);
    if (!kotak) { return ""; }
    const [[x0, y0], [x1, y1]] = kotak;
    const kx = Math.cos((((y0 + y1) / 2) * Math.PI) / 180);
    const lebar = Math.max((x1 - x0) * kx, 1e-9), tinggi = Math.max(y1 - y0, 1e-9);
    const skala = (ukuran - 8) / Math.max(lebar, tinggi);
    const dx = (ukuran - lebar * skala) / 2, dy = (ukuran - tinggi * skala) / 2;
    const jalur = poligon(geometri).map((p) => p.map((c) => `M${c.map(([x, y]) => `${(dx + (x - x0) * kx * skala).toFixed(1)} ${(dy + (y1 - y) * skala).toFixed(1)}`).join("L")}Z`).join("")).join("");
    return h`<svg class="sp-siluet" viewBox="0 0 ${ukuran} ${ukuran}" aria-hidden="true"><path d="${jalur}" fill="${warna}" fill-opacity=".28" stroke="${warna}" stroke-width="1.8" stroke-linejoin="round" fill-rule="evenodd"></path></svg>`;
  }

  // Bilangan acak semu 0–1 yang selalu sama untuk lot & petak yang sama.
  function acak(teks, n) {
    let nilai = 2166136261 ^ n;
    for (let i = 0; i < teks.length; i += 1) { nilai = Math.imul(nilai ^ teks.charCodeAt(i), 16777619); }
    nilai ^= nilai >>> 15;
    nilai = Math.imul(nilai, 2246822519);
    return ((nilai ^ (nilai >>> 13)) >>> 0) / 4294967296;
  }

  const MAKS_GEDUNG = 48;
  /** Simulasi massa bangunan: tapak tidak melebihi KDB, tinggi tidak melebihi
   *  batas lantai, dan semua bangunan berada di dalam batas lot. */
  function massa(fitur, warna) {
    const hasil = [];
    fitur.forEach((f) => {
      const p = f.properties, e = p.envelope;
      if (!e || !e.height_m || !e.footprint_m2) { return; }
      const lat = p.center ? p.center[1] : 0;
      const kx = M_LINTANG * Math.cos((lat * Math.PI) / 180);
      const bagian = poligon(f.geometry).map((cincin) => ({ cincin, luas: luasTitik(cincin[0].slice(0, -1)) }));
      const total = bagian.reduce((n, b) => n + b.luas, 0) || 1;
      bagian.forEach((b, urut) => {
        const porsi = b.luas / total;
        if (porsi < 0.04) { return; }
        const [ox, oy] = b.cincin[0][0];
        const meter = b.cincin.map((c) => c.map(([x, y]) => [(x - ox) * kx, (y - oy) * M_LINTANG]));
        // Bangunan sejajar sisi terpanjang lot.
        let panjang = 0, sudut = 0;
        for (let i = 0; i < meter[0].length - 1; i += 1) {
          const vx = meter[0][i + 1][0] - meter[0][i][0], vy = meter[0][i + 1][1] - meter[0][i][1];
          if (vx * vx + vy * vy > panjang) { panjang = vx * vx + vy * vy; sudut = Math.atan2(vy, vx); }
        }
        const cos = Math.cos(sudut), sin = Math.sin(sudut);
        const putar = ([x, y]) => [x * cos + y * sin, y * cos - x * sin];
        const lokal = meter.map((c) => c.map(putar));
        const xs = lokal[0].map((t) => t[0]), ys = lokal[0].map((t) => t[1]);
        const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
        const tapak = e.footprint_m2 * porsi;
        let w = e.building_w, d = e.building_d;
        const mestinya = Math.max(1, Math.floor(tapak / (w * d)));
        const jumlah = Math.max(1, Math.min(MAKS_GEDUNG * porsi, mestinya));
        const besar = Math.min(3, Math.sqrt(mestinya / jumlah));
        w *= besar; d *= besar;
        const petak = b.luas / jumlah;
        let cw = Math.sqrt((petak * w) / d), cd = petak / cw;
        if (cw < w * 1.15) { w = cw / 1.15; }
        if (cd < d * 1.15) { d = cd / 1.15; }
        cw = Math.max(cw, 4); cd = Math.max(cd, 4);
        const sah = (x, y) => diDalam(x, y, lokal[0]) && !lokal.slice(1).some((c) => diDalam(x, y, c));
        let nomor = 0;
        for (let y = y0 + cd / 2; y < y1 && nomor < MAKS_GEDUNG; y += cd) {
          for (let x = x0 + cw / 2; x < x1 && nomor < MAKS_GEDUNG; x += cw) {
            const sudutan = [[x - w / 2, y - d / 2], [x + w / 2, y - d / 2], [x + w / 2, y + d / 2], [x - w / 2, y + d / 2]];
            if (!sudutan.every(([a, c]) => sah(a, c))) { continue; }
            const titik = sudutan.map(([a, c]) => [ox + (a * cos - c * sin) / kx, oy + (a * sin + c * cos) / M_LINTANG]);
            titik.push(titik[0]);
            const tinggi = e.height_m * (nomor === 0 ? 1 : 0.45 + 0.55 * acak(p.code, urut * 997 + nomor));
            hasil.push({ type: "Feature", properties: { kode: p.code, tinggi, warna: warna(p) }, geometry: { type: "Polygon", coordinates: [titik] } });
            nomor += 1;
          }
        }
      });
    });
    return { type: "FeatureCollection", features: hasil };
  }

  // ------------------------------------------------------------ peta

  const DASAR = {
    satelit: { nama: "Satelit", tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"], attribution: "Esri, Maxar, Earthstar Geographics" },
    jalan: { nama: "Jalan", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], attribution: "© OpenStreetMap" },
    polos: { nama: "Polos" }
  };
  const LANGKAH = [1, 0.5, 0.25, 1 / 6, 1 / 12, 1 / 30, 1 / 60, 1 / 120, 1 / 240, 1 / 360, 1 / 720, 1 / 1800, 1 / 3600];

  function buatPeta(wadah, pilihan) {
    if (!window.maplibregl) { return null; }
    let map;
    try {
      map = new maplibregl.Map({
        container: wadah,
        center: pilihan.pusat, zoom: pilihan.zoom, maxPitch: 72, minZoom: 6, maxZoom: 20,
        attributionControl: false,
        locale: { "NavigationControl.ZoomIn": "Perbesar", "NavigationControl.ZoomOut": "Perkecil", "NavigationControl.ResetBearing": "Kembalikan arah utara" },
        style: {
          version: 8,
          light: { anchor: "map", position: [1.4, 210, 35], intensity: 0.38 },
          sources: {
            satelit: { type: "raster", tiles: DASAR.satelit.tiles, tileSize: 256, maxzoom: 18, attribution: DASAR.satelit.attribution },
            jalan: { type: "raster", tiles: DASAR.jalan.tiles, tileSize: 256, maxzoom: 19, attribution: DASAR.jalan.attribution }
          },
          layers: [
            { id: "latar", type: "background", paint: { "background-color": "#0b2136" } },
            { id: "dasar-satelit", type: "raster", source: "satelit" },
            { id: "dasar-jalan", type: "raster", source: "jalan", layout: { visibility: "none" } }
          ]
        }
      });
    } catch (galat) { return null; }
    map.addControl(new maplibregl.AttributionControl({ compact: true }), "bottom-right");
    // Sumber citra terbaca dulu, lalu menciut menjadi tombol "i".
    setTimeout(() => {
      const sumber = wadah.querySelector(".maplibregl-ctrl-attrib");
      if (sumber) { sumber.classList.remove("maplibregl-compact-show"); sumber.removeAttribute("open"); }
    }, 6000);
    map.touchZoomRotate.enableRotation();
    // Siap diisi lapisan begitu gaya terbaca. Bukan "load", karena itu menunggu
    // semua ubin satelit; di jaringan lambat datanya ikut tertahan.
    const siap = new Promise((lanjut) => { map.once("style.load", lanjut); });

    const lapisan = document.createElement("canvas");
    lapisan.className = "sp-bingkai";
    lapisan.setAttribute("aria-hidden", "true");
    wadah.appendChild(lapisan);
    const g = lapisan.getContext("2d");

    const peta = { map, siap, dasar: "satelit", tiga: false, label: true, labelLot: [], labelZona: [], sibuk: false };

    // -------------------------------------------------- peta dasar

    peta.aturDasar = (nama) => {
      peta.dasar = nama;
      ["satelit", "jalan"].forEach((kunci) => map.setLayoutProperty(`dasar-${kunci}`, "visibility", kunci === nama ? "visible" : "none"));
      map.triggerRepaint();
    };
    function warnaiDasar(nilai) {
      const gelap = nilai === "gelap";
      map.setPaintProperty("latar", "background-color", gelap ? "#0b2136" : "#dfe9f1");
      map.setPaintProperty("dasar-satelit", "raster-saturation", gelap ? -0.18 : 0);
      map.setPaintProperty("dasar-satelit", "raster-brightness-max", gelap ? 0.88 : 1);
      map.setPaintProperty("dasar-jalan", "raster-saturation", gelap ? -0.75 : -0.25);
      map.setPaintProperty("dasar-jalan", "raster-brightness-max", gelap ? 0.42 : 1);
    }

    // -------------------------------------------------- bingkai koordinat + label

    function ukuranKanvas() {
      const rasio = window.devicePixelRatio || 1;
      const lebar = wadah.clientWidth, tinggi = wadah.clientHeight;
      if (lapisan.width !== Math.round(lebar * rasio) || lapisan.height !== Math.round(tinggi * rasio)) {
        lapisan.width = Math.round(lebar * rasio); lapisan.height = Math.round(tinggi * rasio);
      }
      g.setTransform(rasio, 0, 0, rasio, 0, 0);
      g.clearRect(0, 0, lebar, tinggi);
      return [lebar, tinggi];
    }

    function bingkai(lebar, tinggi) {
      const kecil = lebar < 700;
      const tebal = kecil ? 4 : 5, pita = kecil ? 4 : 20;
      const gelap = tema() === "gelap";
      const alas = gelap ? "rgba(9,26,43,.82)" : "rgba(255,255,255,.9)";
      const tinta = gelap ? "#cfe0f0" : "#22384e";
      const [satu, dua] = gelap ? ["#f5b700", "#eaf2fa"] : ["#f5b700", "#0f2b46"];
      g.fillStyle = alas;
      g.fillRect(0, 0, lebar, pita); g.fillRect(0, tinggi - pita, lebar, pita);
      g.fillRect(0, pita, pita, tinggi - 2 * pita); g.fillRect(lebar - pita, pita, pita, tinggi - 2 * pita);
      if (Math.abs(map.getBearing()) > 0.5 || map.getPitch() > 1) {
        // Peta diputar/dimiringkan: garis lintang-bujur tidak lagi sejajar tepi.
        g.fillStyle = satu; g.globalAlpha = 0.55;
        g.fillRect(0, 0, lebar, tebal); g.fillRect(0, tinggi - tebal, lebar, tebal);
        g.fillRect(0, 0, tebal, tinggi); g.fillRect(lebar - tebal, 0, tebal, tinggi);
        g.globalAlpha = 1;
        return pita;
      }
      const barat = map.unproject([0, tinggi / 2]).lng, timur = map.unproject([lebar, tinggi / 2]).lng;
      const utara = map.unproject([lebar / 2, 0]).lat, selatan = map.unproject([lebar / 2, tinggi]).lat;
      const perDerajat = lebar / Math.max(timur - barat, 1e-9);
      const langkah = LANGKAH.filter((n) => n * perDerajat >= (kecil ? 70 : 120)).pop() || 1;
      const detik = langkah < 1 / 60 - 1e-9;
      g.font = "600 10px 'Plus Jakarta Sans Variable', system-ui, sans-serif";
      g.textBaseline = "middle"; g.textAlign = "center";
      const pasangan = (n) => (((Math.round(n / langkah) % 2) + 2) % 2 ? satu : dua);
      for (let n = Math.floor(barat / langkah) * langkah; n < timur; n += langkah) {
        const a = Math.max(0, map.project([n, utara]).x), b = Math.min(lebar, map.project([n + langkah, utara]).x);
        g.fillStyle = pasangan(n);
        g.fillRect(a, 0, b - a, tebal); g.fillRect(a, tinggi - tebal, b - a, tebal);
        if (!kecil && a > 60 && a < lebar - 60) {
          g.fillStyle = tinta;
          const teks = dms(n, "BT", "BB", detik);
          g.fillText(teks, a, 13); g.fillText(teks, a, tinggi - 12);
        }
      }
      for (let n = Math.floor(selatan / langkah) * langkah; n < utara; n += langkah) {
        const bawah = Math.min(tinggi, map.project([barat, n]).y), atas = Math.max(0, map.project([barat, n + langkah]).y);
        g.fillStyle = pasangan(n);
        g.fillRect(0, atas, tebal, bawah - atas); g.fillRect(lebar - tebal, atas, tebal, bawah - atas);
        if (!kecil && bawah > 60 && bawah < tinggi - 60) {
          g.fillStyle = tinta;
          const teks = dms(n, "LU", "LS", detik);
          [[13, -Math.PI / 2], [lebar - 12, Math.PI / 2]].forEach(([x, putar]) => { g.save(); g.translate(x, bawah); g.rotate(putar); g.fillText(teks, 0, 0); g.restore(); });
        }
      }
      return pita;
    }

    function tulisLabel(lebar, tinggi, tepi) {
      if (!peta.label) { return; }
      // Zona dulu; kode lot muncul begitu muat di dalam bidangnya di layar.
      const jauh = map.getZoom() < 12.5;
      const sumber = jauh ? [...peta.labelLot.filter((l) => l.utama), ...peta.labelZona, ...peta.labelLot.filter((l) => !l.utama)] : peta.labelLot;
      const terpakai = [];
      const gelap = tema() === "gelap" || peta.dasar === "satelit";
      g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
      sumber.forEach((l) => {
        const t = map.project(l.titik);
        if (t.x < tepi || t.y < tepi || t.x > lebar - tepi || t.y > tinggi - tepi) { return; }
        g.font = `${l.utama ? 800 : 700} ${l.utama ? 13 : 11}px 'Plus Jakarta Sans Variable', system-ui, sans-serif`;
        const setengah = g.measureText(l.teks).width / 2 + 5;
        // Nama di dekat tepi layar digeser masuk supaya tidak terpotong.
        if (setengah * 2 < lebar - tepi * 2) { t.x = Math.min(Math.max(t.x, tepi + setengah), lebar - tepi - setengah); }
        if (!l.utama && l.kotak && map.project([l.kotak[1][0], l.titik[1]]).x - map.project([l.kotak[0][0], l.titik[1]]).x < setengah * 1.7) { return; }
        const kotak = [t.x - setengah, t.y - 9, t.x + setengah, t.y + 9];
        if (!l.utama && terpakai.some((o) => kotak[0] < o[2] && kotak[2] > o[0] && kotak[1] < o[3] && kotak[3] > o[1])) { return; }
        terpakai.push(kotak);
        g.lineWidth = 3.5;
        g.strokeStyle = gelap ? "rgba(7,22,37,.85)" : "rgba(255,255,255,.92)";
        g.fillStyle = l.utama ? "#ffd84d" : gelap ? "#ffffff" : "#12283d";
        if (l.utama && !gelap) { g.fillStyle = "#0b5fcc"; }
        g.strokeText(l.teks, t.x, t.y); g.fillText(l.teks, t.x, t.y);
      });
    }

    map.on("render", () => {
      const [lebar, tinggi] = ukuranKanvas();
      const kecil = lebar < 700;
      tulisLabel(lebar, tinggi, kecil ? 6 : 22);
      bingkai(lebar, tinggi);
    });
    if (document.fonts && document.fonts.ready) { document.fonts.ready.then(() => map.triggerRepaint()); }

    // -------------------------------------------------- lapisan bidang

    const PASANGAN = ["-isi", "-garis", "-titik"];
    peta.tambahBidang = (id, koleksi, o = {}) => {
      const warna = o.warna || ["coalesce", ["get", "color"], "#4c9af7"];
      const tampil = { visibility: o.tampil ? "visible" : "none" };
      const sebelum = o.sebelum && map.getLayer(o.sebelum) ? o.sebelum : undefined;
      map.addSource(id, { type: "geojson", data: koleksi });
      if (o.isi !== false) {
        map.addLayer({ id: `${id}-isi`, type: "fill", source: id, filter: ["==", ["geometry-type"], "Polygon"], layout: tampil, paint: { "fill-color": warna, "fill-opacity": o.tembus === undefined ? 0.24 : o.tembus } }, sebelum);
      }
      map.addLayer({
        id: `${id}-garis`, type: "line", source: id, filter: ["!=", ["geometry-type"], "Point"], layout: { ...tampil, "line-join": "round" },
        paint: { "line-color": o.garis || warna, "line-width": o.tebal || 1.5, ...(o.putus ? { "line-dasharray": o.putus } : {}) }
      }, sebelum);
      map.addLayer({
        id: `${id}-titik`, type: "circle", source: id, filter: ["==", ["geometry-type"], "Point"], layout: tampil,
        paint: { "circle-radius": 4, "circle-color": warna, "circle-stroke-color": "#ffffff", "circle-stroke-width": 1 }
      }, sebelum);
    };
    peta.tampilkan = (id, tampil) => PASANGAN.forEach((akhir) => { if (map.getLayer(id + akhir)) { map.setLayoutProperty(id + akhir, "visibility", tampil ? "visible" : "none"); } });
    peta.isiSumber = (id, koleksi) => { const s = map.getSource(id); if (s) { s.setData(koleksi); } };
    peta.idLapisan = (id) => PASANGAN.map((akhir) => id + akhir).filter((nama) => map.getLayer(nama));

    /** Lapisan lot: warna, sorot saat ditunjuk, garis kuning saat dipilih. */
    peta.tambahLot = (koleksi, warna, kunci = "code") => {
      map.addSource("lot", { type: "geojson", data: koleksi, promoteId: kunci });
      const keadaan = (nama) => ["boolean", ["feature-state", nama], false];
      map.addLayer({ id: "lot-isi", type: "fill", source: "lot", paint: { "fill-color": warna, "fill-opacity": ["case", keadaan("buka"), 0.78, keadaan("pilih"), 0.72, keadaan("tunjuk"), 0.68, 0.46] } });
      map.addLayer({ id: "lot-pendar", type: "line", source: "lot", layout: { "line-join": "round" }, paint: { "line-color": ["case", keadaan("buka"), "#ffd84d", keadaan("pilih"), "#ffd84d", warna], "line-width": ["case", keadaan("buka"), 12, keadaan("pilih"), 9, keadaan("tunjuk"), 8, 0], "line-blur": 8, "line-opacity": 0.85 } });
      map.addLayer({ id: "lot-garis", type: "line", source: "lot", layout: { "line-join": "round" }, paint: { "line-color": ["case", keadaan("buka"), "#ffde59", keadaan("pilih"), "#ffde59", "rgba(255,255,255,.88)"], "line-width": ["case", keadaan("buka"), 3, keadaan("pilih"), 2.6, keadaan("tunjuk"), 2, 1] } });
      map.addSource("massa", { type: "geojson", data: kosong() });
      map.addLayer({ id: "massa", type: "fill-extrusion", source: "massa", layout: { visibility: "none" }, paint: { "fill-extrusion-color": ["get", "warna"], "fill-extrusion-height": ["interpolate", ["linear"], ["zoom"], 11, ["*", ["get", "tinggi"], 10], 13.5, ["*", ["get", "tinggi"], 4], 16, ["get", "tinggi"]], "fill-extrusion-opacity": 0.9, "fill-extrusion-vertical-gradient": true } });
    };
    peta.warnaLot = (warna) => {
      map.setPaintProperty("lot-isi", "fill-color", warna);
      map.setPaintProperty("lot-pendar", "line-color", ["case", ["boolean", ["feature-state", "buka"], false], "#ffd84d", ["boolean", ["feature-state", "pilih"], false], "#ffd84d", warna]);
    };
    peta.saringLot = (syarat) => ["lot-isi", "lot-pendar", "lot-garis"].forEach((id) => map.setFilter(id, syarat));
    peta.tandai = (id, keadaan) => { if (map.getSource("lot")) { map.setFeatureState({ source: "lot", id }, keadaan); } };

    // -------------------------------------------------- tunjuk lot

    let ditunjuk = null;
    const kartu = document.createElement("div");
    kartu.className = "sp-tunjuk";
    kartu.hidden = true;
    wadah.appendChild(kartu);
    peta.tunjuk = (isiKartu) => {
      map.on("mousemove", "lot-isi", (kejadian) => {
        if (peta.sibuk || !kejadian.features.length) { return; }
        const f = kejadian.features[0];
        if (ditunjuk !== f.id) {
          if (ditunjuk !== null) { peta.tandai(ditunjuk, { tunjuk: false }); }
          ditunjuk = f.id;
          peta.tandai(f.id, { tunjuk: true });
          pasang(kartu, isiKartu(f.properties));
          map.getCanvas().style.cursor = "pointer";
        }
        kartu.hidden = false;
        const kanan = kejadian.point.x > wadah.clientWidth - 260;
        kartu.style.transform = `translate(${Math.round(kejadian.point.x + (kanan ? -16 : 16))}px, ${Math.round(kejadian.point.y + 14)}px)${kanan ? " translateX(-100%)" : ""}`;
      });
      map.on("mouseleave", "lot-isi", () => {
        if (ditunjuk !== null) { peta.tandai(ditunjuk, { tunjuk: false }); }
        ditunjuk = null; kartu.hidden = true;
        if (!peta.sibuk) { map.getCanvas().style.cursor = ""; }
      });
    };

    // -------------------------------------------------- gerak

    peta.tepi = () => ({ top: 60, right: 60, bottom: 60, left: 60 });
    peta.keKotak = (kotak, o = {}) => {
      if (!kotak) { return; }
      map.fitBounds(kotak, { padding: peta.tepi(), maxZoom: 16.5, duration: kurangGerak() ? 0 : 900, pitch: map.getPitch(), bearing: map.getBearing(), ...o });
    };
    peta.aturTiga = (hidup, o = {}) => {
      peta.tiga = hidup;
      if (map.getLayer("massa")) { map.setLayoutProperty("massa", "visibility", hidup ? "visible" : "none"); }
      document.querySelectorAll("[data-alat=tiga]").forEach((t) => { t.setAttribute("aria-pressed", String(hidup)); });
      if (!o.diam) { map.easeTo({ pitch: hidup ? 58 : 0, bearing: hidup ? -22 : 0, duration: kurangGerak() ? 0 : 900 }); }
    };

    // -------------------------------------------------- alat ukur

    const ukur = { titik: [], aktif: false };
    function gambarUkur() {
      const t = ukur.titik;
      const fitur = t.map((k) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: k } }));
      if (t.length > 1) { fitur.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: t.length > 2 ? [...t, t[0]] : t } }); }
      if (t.length > 2) { fitur.push({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[...t, t[0]]] } }); }
      if (!map.getSource("ukur")) { peta.tambahBidang("ukur", kosong(), { warna: "#ffd84d", tampil: true, tembus: 0.18, tebal: 2.5, putus: [2, 1.4] }); }
      peta.isiSumber("ukur", { type: "FeatureCollection", features: fitur });
      const kotak = $("sp-ukur");
      if (!kotak) { return; }
      let panjang = 0;
      for (let i = 1; i < t.length; i += 1) { panjang += jarak(t[i - 1], t[i]); }
      const teksJarak = panjang >= 1000 ? `${angka(panjang / 1000, 2)} km` : `${angka(panjang)} m`;
      pasang(kotak, h`<strong>${t.length < 2 ? "Ukur jarak dan luas" : teksJarak}</strong>
        <span>${t.length < 2 ? "Klik titik-titik di peta" : t.length > 2 ? `Luas ${ha(luasTitik(t))} (${angka(luasTitik(t))} m²)` : "Tambah titik ketiga untuk luas"}</span>
        <button type="button" class="sp-tombol kecil" data-ukur="mundur"${t.length ? "" : new Aman(" disabled")}>Mundur</button>
        <button type="button" class="sp-tombol kecil" data-ukur="tutup">Selesai</button>`);
      kotak.hidden = !ukur.aktif;
    }
    peta.ukur = (hidup) => {
      ukur.aktif = hidup === undefined ? !ukur.aktif : hidup;
      peta.sibuk = ukur.aktif;
      ukur.titik = [];
      map.getCanvas().style.cursor = ukur.aktif ? "crosshair" : "";
      document.querySelectorAll("[data-alat=ukur]").forEach((t) => { t.setAttribute("aria-pressed", String(ukur.aktif)); });
      if (ukur.aktif) { kartu.hidden = true; map.doubleClickZoom.disable(); } else { map.doubleClickZoom.enable(); }
      gambarUkur();
    };
    map.on("click", (kejadian) => {
      if (!ukur.aktif) { return; }
      ukur.titik.push([kejadian.lngLat.lng, kejadian.lngLat.lat]);
      gambarUkur();
    });
    document.addEventListener("click", (kejadian) => {
      const tombol = kejadian.target.closest("[data-ukur]");
      if (!tombol) { return; }
      if (tombol.dataset.ukur === "mundur") { ukur.titik.pop(); gambarUkur(); } else { peta.ukur(false); }
    });
    document.addEventListener("keydown", (kejadian) => { if (kejadian.key === "Escape" && ukur.aktif) { peta.ukur(false); } });

    // -------------------------------------------------- tombol alat

    document.addEventListener("click", (kejadian) => {
      const tombol = kejadian.target.closest("[data-alat]");
      if (!tombol) { return; }
      const alat = tombol.dataset.alat;
      if (alat === "besar") { map.zoomIn(); }
      else if (alat === "kecil") { map.zoomOut(); }
      else if (alat === "utara") { map.easeTo({ bearing: 0, pitch: peta.tiga ? map.getPitch() : 0, duration: kurangGerak() ? 0 : 500 }); }
      else if (alat === "tiga") { peta.aturTiga(!peta.tiga); }
      else if (alat === "ukur") { peta.ukur(); }
      else if (alat === "penuh") {
        if (document.fullscreenElement) { document.exitFullscreen(); }
        else if (document.documentElement.requestFullscreen) { document.documentElement.requestFullscreen().catch(() => pesan("Peramban ini tidak mengizinkan layar penuh.", true)); }
      } else if (alat === "lokasi") {
        if (!navigator.geolocation) { pesan("Perangkat ini tidak menyediakan lokasi.", true); return; }
        tombol.disabled = true;
        navigator.geolocation.getCurrentPosition((posisi) => {
          tombol.disabled = false;
          const titik = [posisi.coords.longitude, posisi.coords.latitude];
          if (!peta.saya) {
            const el = document.createElement("div");
            el.className = "sp-saya";
            peta.saya = new maplibregl.Marker({ element: el }).setLngLat(titik).addTo(map);
          } else { peta.saya.setLngLat(titik); }
          map.flyTo({ center: titik, zoom: Math.max(map.getZoom(), 14), duration: kurangGerak() ? 0 : 1200 });
        }, () => { tombol.disabled = false; pesan("Lokasi tidak dapat dibaca. Izinkan akses lokasi di peramban.", true); }, { enableHighAccuracy: true, timeout: 10000 });
      }
    });
    map.on("rotate", () => document.querySelectorAll("[data-alat=utara] .ik").forEach((el) => { el.style.transform = `rotate(${-map.getBearing()}deg)`; }));

    // Koordinat kursor (atau tengah peta di layar sentuh) dan skala.
    const papan = $("sp-koordinat");
    if (papan) {
      let titik = null;
      const tulis = () => { const c = titik || map.getCenter(); papan.textContent = koordinat(c.lng, c.lat); papan.dataset.salin = `${c.lat.toFixed(6)}, ${c.lng.toFixed(6)}`; };
      map.on("mousemove", (kejadian) => { titik = kejadian.lngLat; tulis(); });
      map.on("mouseout", () => { titik = null; tulis(); });
      map.on("move", (kejadian) => { if (!kejadian.originalEvent || window.matchMedia("(hover: none)").matches) { titik = null; } if (!titik) { tulis(); } });
      tulis();
      papan.addEventListener("click", () => salin(papan.dataset.salin, "Koordinat disalin."));
    }
    const skala = $("sp-skala");
    if (skala) {
      const tulis = () => {
        const y = wadah.clientHeight / 2, x = wadah.clientWidth / 2;
        const a = map.unproject([x - 50, y]), b = map.unproject([x + 50, y]);
        const meter = jarak([a.lng, a.lat], [b.lng, b.lat]);
        const pangkat = 10 ** Math.floor(Math.log10(meter));
        const bulat = [5, 2, 1].map((n) => n * pangkat).find((n) => n <= meter) || pangkat;
        skala.style.setProperty("--panjang", `${(bulat / meter) * 100}px`);
        skala.textContent = bulat >= 1000 ? `${angka(bulat / 1000)} km` : `${angka(bulat)} m`;
      };
      map.on("move", tulis); tulis();
    }

    siap.then(() => warnaiDasar(tema()));
    pendengarTema.push((nilai) => { if (map.isStyleLoaded() || map.getLayer("latar")) { warnaiDasar(nilai); map.triggerRepaint(); } });
    // Panel dibuka/ditutup atau HP diputar: ukuran peta mengikuti wadahnya.
    if (window.ResizeObserver) { new ResizeObserver(() => map.resize()).observe(wadah); }
    return peta;
  }

  // ------------------------------------------------------------ bantu antarmuka

  function salin(teks, kabar) {
    const cadangan = () => {
      const kolom = document.createElement("textarea");
      kolom.value = teks; kolom.style.cssText = "position:fixed;opacity:0";
      document.body.appendChild(kolom); kolom.select();
      let berhasil = false;
      try { berhasil = document.execCommand("copy"); } catch (galat) { berhasil = false; }
      kolom.remove();
      pesan(berhasil ? kabar : `Salin manual: ${teks}`, !berhasil);
    };
    if (navigator.clipboard && window.isSecureContext) { navigator.clipboard.writeText(teks).then(() => pesan(kabar), cadangan); } else { cadangan(); }
  }

  /** Kotak cari cepat: ``sumber(kata)`` → [{judul, ket, ikon, jalan}]. */
  function pencarian(kolom, daftar, sumber) {
    let pilihan = [], aktif = 0;
    const tutup = () => { daftar.hidden = true; kolom.setAttribute("aria-expanded", "false"); kolom.removeAttribute("aria-activedescendant"); };
    const gambar = () => {
      pasang(daftar, pilihan.length ? pilihan.map((p, i) => h`<li id="${daftar.id}-${i}" role="option" data-n="${i}" aria-selected="${i === aktif}">${p.warna ? h`<i class="sp-titik" style="--c:${p.warna}"></i>` : ikon(p.ikon || "cari")}<span><b>${p.judul}</b><small>${p.ket}</small></span></li>`) : h`<li class="kosong">Tidak ada yang cocok.</li>`);
      daftar.hidden = false;
      kolom.setAttribute("aria-expanded", "true");
      if (pilihan.length) {
        kolom.setAttribute("aria-activedescendant", `${daftar.id}-${aktif}`);
        const terpilih = daftar.children[aktif];
        if (terpilih && terpilih.scrollIntoView) { terpilih.scrollIntoView({ block: "nearest" }); }
      }
    };
    const cari = () => { pilihan = sumber(kolom.value.trim().toLowerCase()).slice(0, 30); aktif = 0; gambar(); };
    const jalankan = (n) => { const p = pilihan[n]; if (!p) { return; } tutup(); kolom.blur(); p.jalan(); };
    kolom.addEventListener("focus", cari);
    kolom.addEventListener("input", cari);
    kolom.addEventListener("keydown", (kejadian) => {
      if (kejadian.key === "ArrowDown" || kejadian.key === "ArrowUp") {
        kejadian.preventDefault();
        if (daftar.hidden) { cari(); return; }
        aktif = (aktif + (kejadian.key === "ArrowDown" ? 1 : -1) + pilihan.length) % Math.max(pilihan.length, 1);
        gambar();
      } else if (kejadian.key === "Enter") { kejadian.preventDefault(); jalankan(aktif); }
      else if (kejadian.key === "Escape") { kejadian.stopPropagation(); tutup(); kolom.blur(); }
    });
    daftar.addEventListener("pointerdown", (kejadian) => {
      kejadian.preventDefault();
    });
    daftar.addEventListener("click", (kejadian) => { const baris = kejadian.target.closest("[data-n]"); if (baris) { jalankan(Number(baris.dataset.n)); } });
    kolom.addEventListener("blur", () => setTimeout(tutup, 120));
    document.addEventListener("keydown", (kejadian) => {
      const mengetik = /^(INPUT|TEXTAREA|SELECT)$/.test((document.activeElement || {}).tagName || "") || document.querySelector("dialog[open]");
      if (((kejadian.ctrlKey || kejadian.metaKey) && kejadian.key.toLowerCase() === "k") || (kejadian.key === "/" && !mengetik)) {
        if (document.querySelector("dialog[open]")) { return; }
        kejadian.preventDefault(); kolom.focus(); kolom.select();
      }
    });
  }

  /** Panel yang menjadi lembar bawah di HP: ketuk/geser pegangannya. */
  function lembar(panel) {
    const pegangan = panel.querySelector(".sp-pegangan");
    if (!pegangan) { return; }
    let mulai = null;
    pegangan.addEventListener("click", () => panel.classList.toggle("tinggi"));
    panel.addEventListener("touchstart", (kejadian) => {
      mulai = kejadian.target.closest(".sp-pegangan, .sp-panel-kepala") ? kejadian.touches[0].clientY : null;
    }, { passive: true });
    panel.addEventListener("touchend", (kejadian) => {
      if (mulai === null) { return; }
      const geser = kejadian.changedTouches[0].clientY - mulai;
      mulai = null;
      if (geser < -40) { panel.classList.add("tinggi"); }
      else if (geser > 40) {
        if (panel.classList.contains("tinggi")) { panel.classList.remove("tinggi"); }
        else { panel.dispatchEvent(new CustomEvent("sp:tutup")); }
      }
    });
  }

  return {
    h, isi, esc, pasang, ikon, $, angka, ha, rp, rpRingkas, tanggal, koordinat, dms,
    api, csrf, pesan, tema, aturTema, kosong, batas, siluet, massa, luasTitik, buatPeta,
    salin, pencarian, lembar, sempit, kurangGerak, DASAR,
    mulaiTema() {
      let simpan = null;
      try { simpan = localStorage.getItem(KUNCI_TEMA); } catch (galat) { /* mode privat */ }
      aturTema(simpan === "terang" ? "terang" : "gelap");
    }
  };
})();
