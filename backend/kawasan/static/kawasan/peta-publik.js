/* Peta kawasan publik: ketersediaan lot, kapasitas ruang, estimasi IPL,
 * unduh batas, dan pengajuan LoI. Datanya hanya data dasar dari server. */
(function () {
  "use strict";
  const S = window.SatuPeta;
  const { h, pasang, ikon, $, angka, ha, rp, rpRingkas } = S;
  S.mulaiTema();

  const wadah = $("peta");
  const url = JSON.parse($("peta-urls").textContent);
  const badan = document.body.dataset;
  const peta = S.buatPeta(wadah, { pusat: [parseFloat(badan.lng), parseFloat(badan.lat)], zoom: (parseFloat(badan.zoom) || 11) - 0.8 });
  const ada = {}; // kode -> fitur
  let data = null, warna = "status", terbuka = null, penanda = "";
  const mati = { status: new Set(), guna: new Set() };
  let zona = "";
  const pilihan = new Set();

  if (!peta) {
    $("muat").remove();
    wadah.appendChild(pasang(document.createElement("div"), h`<p>Peramban ini tidak dapat menampilkan peta interaktif (WebGL mati).</p><p>Semua lot tetap ada di daftar sebelah kiri.</p>`)).className = "sp-gagal";
  }

  const statusLot = (kunci) => data.statuses.find((s) => s.key === kunci) || { label: "", color: "#8c9aa8" };
  const kunciGuna = (p) => p.use || "Lainnya";
  const cocok = (p) => !mati.status.has(p.status) && !mati.guna.has(kunciGuna(p)) && (!zona || String(p.zone_id) === zona);
  const tampil = () => data.lots.features.filter((f) => cocok(f.properties));
  const ekspresi = () => (warna === "guna" ? ["get", "color"] : ["get", "warna_status"]);

  // ------------------------------------------------------------ data

  async function muat(diam) {
    const segar = await S.api(url.data, diam ? { cache: "no-cache" } : {});
    segar.lots.features.forEach((f) => { f.properties.warna_status = (segar.statuses.find((s) => s.key === f.properties.status) || {}).color || "#8c9aa8"; });
    data = segar;
    Object.keys(ada).forEach((k) => delete ada[k]);
    data.lots.features.forEach((f) => { ada[f.properties.code] = f; });
    isiZona();
    gambarPanel();
    if (terbuka && ada[terbuka]) { gambarKartu(); }
  }

  function susunLabel(fitur) {
    peta.labelLot = fitur.slice().sort((a, b) => b.properties.area_m2 - a.properties.area_m2)
      .map((f) => ({ teks: f.properties.code, titik: f.properties.center, kotak: S.batas([f]), utama: f.properties.code === terbuka }))
      .sort((a, b) => Number(b.utama) - Number(a.utama));
    peta.labelZona = data.zones.features.map((f) => {
      const b = S.batas([f]);
      return { teks: f.properties.name, titik: [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2] };
    });
  }

  function isiPeta() {
    if (!peta || !data) { return; }
    const fitur = tampil();
    susunLabel(fitur);
    if (!peta.map.getSource("lot")) {
      peta.tambahBidang("batas", data.boundary, { isi: false, warna: "#ff5b4d", tampil: true, tebal: 2.2, putus: [3, 2] });
      peta.tambahBidang("wilayah", data.regions, { isi: false, warna: "#ffffff", tampil: true, tebal: 2.6 });
      peta.tambahLot(data.lots, ekspresi());
      peta.tambahBidang("zona", data.zones, { isi: false, warna: "#ffe08a", tampil: true, tebal: 1.7, putus: [3, 2] });
      peta.tunjuk((p) => h`<b>${p.code}</b><span>${p.name}</span><br><i class="sp-titik" style="--c:${p.warna_status}"></i>${statusLot(p.status).label}<br>${p.use ? h`${p.use}, ` : ""}${ha(p.area_m2)}`);
    } else {
      peta.isiSumber("lot", data.lots);
      peta.isiSumber("wilayah", data.regions);
      peta.isiSumber("zona", data.zones);
      peta.isiSumber("batas", data.boundary);
    }
    peta.saringLot(["in", ["get", "code"], ["literal", fitur.map((f) => f.properties.code)]]);
    if (peta.tiga) { peta.isiSumber("massa", S.massa(fitur, (p) => p.color)); }
    peta.map.triggerRepaint();
  }

  // ------------------------------------------------------------ panel kiri

  function isiZona() {
    const pilih = $("pilih-zona");
    const nama = new Map();
    data.lots.features.forEach((f) => { if (f.properties.zone_id) { nama.set(String(f.properties.zone_id), f.properties.zone); } });
    pasang(pilih, h`<option value="">Semua zona</option>${[...nama].sort((a, b) => a[1].localeCompare(b[1], "id", { numeric: true })).map(([id, teks]) => h`<option value="${id}">${teks}</option>`)}`);
    if (!nama.has(zona)) { zona = ""; }
    pilih.value = zona;
    $("seksi-zona").hidden = nama.size < 2;
  }

  function gambarPanel() {
    const semua = data.lots.features.map((f) => f.properties);
    const fitur = tampil();
    const luas = semua.reduce((n, p) => n + p.area_m2, 0);
    $("ringkas-lot").textContent = semua.length ? `${angka(semua.length)} lot, ${ha(luas)}` : "Belum ada lot yang ditampilkan.";
    const perStatus = data.statuses.map((s) => { const lot = semua.filter((p) => p.status === s.key); return { ...s, n: lot.length, luas: lot.reduce((n, p) => n + p.area_m2, 0) }; }).filter((s) => s.n);
    pasang($("tumpuk"), perStatus.map((s) => h`<span style="--c:${s.color};flex:${Math.max(s.luas, luas / 200)}"></span>`));
    pasang($("saring-status"), perStatus.map((s) => h`<button type="button" data-status="${s.key}" aria-pressed="${!mati.status.has(s.key)}"><i class="sp-titik" style="--c:${s.color}"></i><span class="nama">${s.label}</span><span class="jumlah">${s.n}<small>${ha(s.luas)}</small></span></button>`));
    const guna = new Map();
    semua.forEach((p) => { const k = kunciGuna(p); const g = guna.get(k) || { n: 0, warna: p.color }; g.n += 1; guna.set(k, g); });
    pasang($("saring-guna"), [...guna].sort((a, b) => b[1].n - a[1].n).map(([nama, g]) => h`<button type="button" data-guna="${nama}" aria-pressed="${!mati.guna.has(nama)}"><i class="sp-titik" style="--c:${g.warna}"></i><span class="nama">${nama}</span><span class="jumlah">${g.n}</span></button>`));
    $("atur-ulang").hidden = !(mati.status.size || mati.guna.size || zona);
    $("jumlah-lot").textContent = fitur.length === semua.length ? "" : `(${fitur.length} dari ${semua.length})`;
    pasang($("daftar-lot"), fitur.length ? fitur.map((f) => f.properties).sort((a, b) => a.code.localeCompare(b.code, "id", { numeric: true })).map((p) => h`<li${p.code === terbuka ? h` class="aktif"` : ""}><button type="button" data-lot="${p.code}"><i class="sp-titik" style="--c:${warna === "guna" ? p.color : p.warna_status}"></i><span><b>${p.code}</b><small>${[p.use, statusLot(p.status).label].filter(Boolean).join(", ")}</small></span><span class="luas">${ha(p.area_m2)}</span></button></li>`) : h`<li class="sp-redup">Tidak ada lot yang cocok dengan pilihan di atas.</li>`);
    isiPeta();
  }

  $("saring-status").addEventListener("click", (kejadian) => alih(kejadian, "status", mati.status));
  $("saring-guna").addEventListener("click", (kejadian) => alih(kejadian, "guna", mati.guna));
  function alih(kejadian, nama, kumpulan) {
    const tombol = kejadian.target.closest(`[data-${nama}]`);
    if (!tombol) { return; }
    const kunci = tombol.dataset[nama];
    if (kumpulan.has(kunci)) { kumpulan.delete(kunci); } else { kumpulan.add(kunci); }
    gambarPanel();
    const lagi = [...document.querySelectorAll(`[data-${nama}]`)].find((t) => t.dataset[nama] === kunci);
    if (lagi) { lagi.focus({ preventScroll: true }); }
  }
  $("atur-ulang").addEventListener("click", () => { mati.status.clear(); mati.guna.clear(); zona = ""; $("pilih-zona").value = ""; gambarPanel(); });
  $("pilih-zona").addEventListener("change", (kejadian) => { zona = kejadian.target.value; gambarPanel(); if (peta) { peta.keKotak(S.batas(tampil())); } });
  $("mode-warna").addEventListener("click", (kejadian) => {
    const tombol = kejadian.target.closest("[data-warna]");
    if (!tombol) { return; }
    aturWarna(tombol.dataset.warna);
    gambarPanel();
    if (terbuka) { gambarKartu(); }
  });
  function aturWarna(nama) {
    warna = nama;
    document.querySelectorAll("[data-warna]").forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.warna === nama)));
    if (peta && peta.map.getSource("lot")) { peta.warnaLot(ekspresi()); }
  }
  $("daftar-lot").addEventListener("click", (kejadian) => { const t = kejadian.target.closest("[data-lot]"); if (t) { buka(t.dataset.lot, true); } });

  // ------------------------------------------------------------ kartu lot

  const kartu = $("kartu");
  function buka(kode, terbang) {
    const fitur = ada[kode];
    if (!fitur) { return; }
    if (terbuka && peta) { peta.tandai(terbuka, { buka: false }); }
    terbuka = kode;
    if (peta) { peta.tandai(kode, { buka: true }); }
    kartu.classList.remove("tinggi");
    gambarKartu();
    kartu.hidden = false;
    $("panggung").classList.add("ada-kanan");
    if (S.sempit()) { panelKiri(false); lapisan(false); }
    gambarPanel();
    if (terbang && peta) { peta.keKotak(S.batas([fitur])); }
    try { history.replaceState(null, "", `?lot=${encodeURIComponent(kode)}`); } catch (galat) { /* berkas lokal */ }
  }
  function tutup() {
    if (terbuka && peta) { peta.tandai(terbuka, { buka: false }); }
    terbuka = null;
    kartu.hidden = true;
    $("panggung").classList.remove("ada-kanan");
    try { history.replaceState(null, "", location.pathname); } catch (galat) { /* berkas lokal */ }
    gambarPanel();
  }

  function gambarKartu() {
    const f = ada[terbuka], p = f.properties, e = p.envelope, s = statusLot(p.status);
    const posisi = kartu.querySelector(".sp-panel-isi");
    const gulir = posisi && kartu.dataset.lot === p.code ? posisi.scrollTop : 0;
    kartu.dataset.lot = p.code;
    pasang(kartu, h`
      <button type="button" class="sp-pegangan" aria-label="Perbesar atau perkecil panel"></button>
      <div class="sp-panel-kepala">
        <div><h2>${p.code}</h2><p class="sp-redup sp-kecil">${p.name}</p></div>
        <button type="button" class="sp-ikon-tombol" data-kartu="tutup" aria-label="Tutup rincian">${ikon("tutup")}</button>
      </div>
      <div class="sp-aksi">
        <button type="button" data-kartu="besar">${ikon("bidik")}Lokasi</button>
        <a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&amp;destination=${p.center[1]},${p.center[0]}">${ikon("arah")}Arah</a>
        <a download href="${url.lot_kml.replace("KODE", encodeURIComponent(p.code))}" title="Unduh batas lot (KML)">${ikon("unduh")}KML</a>
        <button type="button" data-kartu="bagi">${ikon("bagi")}Bagikan</button>
        ${p.url && h`<a href="${p.url}">${ikon("berkas")}Rincian</a>`}
      </div>
      <div class="sp-panel-isi">
        <section class="sp-seksi sp-lot-kepala">
          ${S.siluet(f.geometry, warna === "guna" ? p.color : s.color)}
          <div><p class="sp-luas">${angka(p.area_m2 / 10000, 2)} <small>ha</small></p><p class="sp-redup sp-kecil sp-angka">${angka(p.area_m2)} m²</p><p style="margin-top:8px"><span class="sp-chip" style="--c:${s.color}">${s.label}</span></p></div>
        </section>
        ${p.status === "verifikasi" && h`<section class="sp-seksi"><p class="sp-info">Sudah ada pengajuan lain yang sedang diverifikasi. Anda tetap dapat mengajukan LoI.</p></section>`}
        <section class="sp-seksi"><dl class="sp-data">
          ${baris("Peruntukan", p.use)}${baris("Wilayah", p.region)}${baris("Zona", p.zone)}${baris("Pulau", p.island)}${baris("Kecamatan", p.district)}${baris("Kelurahan", p.village)}
          <dt>Koordinat</dt><dd><button type="button" class="sp-tautan sp-kecil" data-kartu="koordinat">${S.koordinat(p.center[0], p.center[1])}</button></dd>
        </dl></section>
        ${e && e.footprint_m2 > 0 && h`<section class="sp-seksi">
          <h3>Kapasitas ruang (indikatif)</h3>
          <div class="sp-ruang-bar">
            <div><span class="sp-redup">Tapak (KDB)</span><i style="--p:${e.kdb}%;--c:${p.color}"></i><b>${angka(e.kdb)}%</b></div>
            <div><span class="sp-redup">Hijau (KDH)</span><i style="--p:${e.kdh}%;--c:#3fae72"></i><b>≥ ${angka(e.kdh)}%</b></div>
          </div>
          <dl class="sp-data" style="margin-top:10px">${baris("Luas tapak", `${angka(e.footprint_m2)} m²`)}${baris("Luas lantai", `${angka(e.gfa_effective_m2)} m²`)}${baris("Lantai", `${e.floors} lantai, tinggi ${angka(e.height_m)} m`)}</dl>
          <button type="button" class="sp-tombol kecil" style="margin-top:12px" data-kartu="tiga">${ikon("kubus")}Lihat simulasi bangunan 3D</button>
        </section>`}
        ${p.rate > 0 && h`<section class="sp-seksi">
          <h3>Estimasi IPL per tahun</h3>
          <p class="sp-luas" id="ipl-hasil" title="${rp(p.area_m2 * p.rate)}">${rpRingkas(p.area_m2 * p.rate)}</p>
          <div class="sp-isian" style="margin-top:8px"><label>Luas yang dipakai: <span id="ipl-luas">seluruh lot</span><input type="range" id="ipl-geser" min="1" max="100" value="100" aria-label="Persentase luas lot yang dipakai"></label></div>
          <p class="sp-redup sp-kecil">Indikatif, ${rp(p.rate)}/m² per tahun. Nilai akhir mengikuti perjanjian.</p>
        </section>`}
      </div>
      <div class="sp-panel-kaki">
        ${p.loi ? h`<a class="sp-tombol utama lebar" href="${url.request}?lahan=${encodeURIComponent(p.code)}">${ikon("surat")}Ajukan LoI lot ini</a>` : h`<p class="sp-info" style="--c:${s.color}">Pengajuan LoI untuk lot ini belum dibuka. <a href="${url.contact}">Hubungi pengelola</a></p>`}
        ${p.loi && h`<button type="button" class="sp-tombol lebar" style="margin-top:8px" data-kartu="pilih">${ikon(pilihan.has(p.code) ? "centang" : "besar")}${pilihan.has(p.code) ? "Sudah digabung, klik untuk melepas" : "Gabung dengan lot lain"}</button>`}
      </div>`);
    kartu.querySelector(".sp-panel-isi").scrollTop = gulir;
    S.lembar(kartu);
    const geser = $("ipl-geser");
    if (geser) {
      geser.addEventListener("input", () => {
        const luas = (p.area_m2 * geser.value) / 100;
        $("ipl-luas").textContent = geser.value === "100" ? "seluruh lot" : `${geser.value}% lot (${ha(luas)})`;
        $("ipl-hasil").textContent = rpRingkas(luas * p.rate);
        $("ipl-hasil").title = rp(luas * p.rate);
      });
    }
  }
  const baris = (nama, nilai) => (nilai ? h`<dt>${nama}</dt><dd>${nilai}</dd>` : "");

  kartu.addEventListener("sp:tutup", tutup);
  kartu.addEventListener("click", (kejadian) => {
    const tombol = kejadian.target.closest("[data-kartu]");
    if (!tombol || !terbuka) { return; }
    const p = ada[terbuka].properties;
    const aksi = tombol.dataset.kartu;
    if (aksi === "tutup") { tutup(); }
    else if (aksi === "koordinat") { S.salin(`${p.center[1]}, ${p.center[0]}`, "Koordinat disalin."); }
    else if (aksi === "besar" && peta) { peta.keKotak(S.batas([ada[terbuka]]), { maxZoom: 18 }); }
    else if (aksi === "tiga" && peta) {
      if (S.sempit()) { kartu.classList.remove("tinggi"); }
      aturTiga(true);
      peta.keKotak(S.batas([ada[terbuka]]), { pitch: 60, bearing: -24, maxZoom: 17.5 });
    } else if (aksi === "pilih") { pilih(terbuka); }
    else if (aksi === "bagi") {
      const alamat = `${location.origin}${location.pathname}?lot=${encodeURIComponent(p.code)}`;
      if (navigator.share && S.sempit()) { navigator.share({ title: `Lot ${p.code}`, url: alamat }).catch(() => {}); } else { S.salin(alamat, "Tautan lot disalin."); }
    }
  });

  // ------------------------------------------------------------ gabung beberapa lot

  const MAKS = 10;
  function pilih(kode) {
    if (pilihan.has(kode)) { pilihan.delete(kode); }
    else if (pilihan.size >= MAKS) { S.pesan(`Satu permohonan memuat paling banyak ${MAKS} lot.`, true); return; }
    else { pilihan.add(kode); }
    if (peta) { peta.tandai(kode, { pilih: pilihan.has(kode) }); }
    gambarBaki();
    if (terbuka) { gambarKartu(); }
  }
  function gambarBaki() {
    const kotak = $("baki");
    const lot = [...pilihan].filter((k) => ada[k]).map((k) => ada[k].properties);
    kotak.hidden = !lot.length;
    if (!lot.length) { return; }
    const luas = lot.reduce((n, p) => n + p.area_m2, 0), ipl = lot.reduce((n, p) => n + p.area_m2 * p.rate, 0);
    const kode = encodeURIComponent(lot.map((p) => p.code).join(","));
    pasang(kotak, h`<div><b>${lot.length} lot, ${ha(luas)}</b><span class="sp-redup sp-kecil kode">${lot.map((p) => p.code).join(", ")}</span>${ipl > 0 && h`<br><span class="sp-kecil">IPL ± ${rpRingkas(ipl)}/tahun</span>`}</div>
      <a class="sp-tombol utama" href="${url.request}?lahan=${kode}">Ajukan LoI</a>
      <a class="sp-tombol" href="${url.lots_kml}?lahan=${kode}" download>${ikon("unduh")}KML</a>
      <button type="button" class="sp-ikon-tombol" id="kosongkan" aria-label="Kosongkan pilihan">${ikon("tutup")}</button>`);
    $("kosongkan").addEventListener("click", () => { [...pilihan].forEach((k) => { pilihan.delete(k); if (peta) { peta.tandai(k, { pilih: false }); } }); gambarBaki(); if (terbuka) { gambarKartu(); } });
  }

  // ------------------------------------------------------------ panel & lapisan

  function panelKiri(hidup) { $("panel-lot").classList.toggle("buka", hidup); if (hidup) { lapisan(false); } }
  function lapisan(hidup) { $("lapisan").hidden = !hidup; $("buka-lapisan").setAttribute("aria-expanded", String(hidup)); }
  function sesuaikan() { const kecil = S.sempit(); $("buka-panel").hidden = !kecil; $("tutup-panel").hidden = !kecil; }
  window.addEventListener("resize", sesuaikan); sesuaikan();
  $("buka-panel").addEventListener("click", () => panelKiri(!$("panel-lot").classList.contains("buka")));
  $("tutup-panel").addEventListener("click", () => panelKiri(false));
  $("panel-lot").addEventListener("sp:tutup", () => panelKiri(false));
  S.lembar($("panel-lot"));
  $("buka-lapisan").addEventListener("click", () => { const buka = $("lapisan").hidden; if (S.sempit()) { panelKiri(false); } lapisan(buka); });
  $("tutup-lapisan").addEventListener("click", () => lapisan(false));
  document.querySelectorAll("[data-dasar]").forEach((tombol) => tombol.addEventListener("click", () => {
    if (!peta) { return; }
    peta.aturDasar(tombol.dataset.dasar);
    document.querySelectorAll("[data-dasar]").forEach((t) => t.setAttribute("aria-pressed", String(t === tombol)));
  }));
  $("daftar-lapisan").addEventListener("change", (kejadian) => {
    const nama = kejadian.target.dataset.lapis;
    if (!peta || !nama) { return; }
    if (nama === "label") { peta.label = kejadian.target.checked; peta.map.triggerRepaint(); } else { peta.tampilkan(nama, kejadian.target.checked); }
  });
  document.addEventListener("keydown", (kejadian) => {
    if (kejadian.key !== "Escape" || (peta && peta.sibuk)) { return; }
    if (!$("lapisan").hidden) { lapisan(false); } else if (terbuka) { tutup(); }
  });

  function aturTiga(hidup) {
    if (hidup) { peta.isiSumber("massa", S.massa(tampil(), (p) => p.color)); }
    peta.aturTiga(hidup, { diam: true });
  }

  S.pencarian($("cari"), $("cari-hasil"), (kata) => {
    if (!data) { return []; }
    const hasil = [];
    if (kata) {
      data.zones.features.filter((f) => f.properties.name.toLowerCase().includes(kata)).forEach((f) => hasil.push({ judul: f.properties.name, ket: `Zona di ${f.properties.region}`, ikon: "lapisan", jalan: () => peta && peta.keKotak(S.batas([f])) }));
    }
    data.lots.features.map((f) => f.properties)
      .filter((p) => !kata || [p.code, p.name, p.use, p.region, p.zone, p.district, p.village, statusLot(p.status).label].join(" ").toLowerCase().includes(kata))
      .sort((a, b) => Number(b.loi) - Number(a.loi) || a.code.localeCompare(b.code, "id", { numeric: true }))
      .forEach((p) => hasil.push({ judul: p.code, ket: [p.use, ha(p.area_m2), statusLot(p.status).label].filter(Boolean).join(", "), warna: p.warna_status, jalan: () => { if (!cocok(p)) { $("atur-ulang").click(); } buka(p.code, true); } }));
    return hasil;
  });

  // ------------------------------------------------------------ mulai

  if (peta) {
    peta.tepi = () => {
      if (S.sempit()) { return { top: 40, left: 30, right: 74, bottom: kartu.hidden ? 60 : Math.round(wadah.clientHeight * 0.62) }; }
      return { top: 70, bottom: 90, left: 400, right: kartu.hidden ? 110 : 480 };
    };
    // Tombol 3D: isi massa bangunan sesuai saringan sebelum ditampilkan.
    document.addEventListener("click", (kejadian) => {
      if (kejadian.target.closest("[data-alat=tiga]") && !peta.tiga && data) { peta.isiSumber("massa", S.massa(tampil(), (p) => p.color)); }
    }, true);
    peta.map.on("click", (kejadian) => {
      if (peta.sibuk || !peta.map.getLayer("lot-isi")) { return; }
      const fitur = peta.map.queryRenderedFeatures(kejadian.point, { layers: ["lot-isi"] })[0];
      const a = kejadian.originalEvent;
      if (!fitur) { if (S.sempit()) { panelKiri(false); if (terbuka) { tutup(); } } lapisan(false); return; }
      const p = ada[fitur.properties.code].properties;
      if ((a.shiftKey || a.ctrlKey || a.metaKey) && p.loi) { pilih(p.code); return; }
      buka(p.code, false);
    });
  }

  const siap = peta ? new Promise((lanjut) => { peta.map.once("load", lanjut); }) : Promise.resolve();
  const selesai = () => { const el = $("muat"); if (el) { el.classList.add("lepas"); setTimeout(() => el.remove(), 400); } };
  Promise.all([S.api(url.data), siap]).then(([awal]) => {
    awal.lots.features.forEach((f) => { f.properties.warna_status = (awal.statuses.find((s) => s.key === f.properties.status) || {}).color || "#8c9aa8"; });
    data = awal;
    data.lots.features.forEach((f) => { ada[f.properties.code] = f; });
    // Kebanyakan lot berstatus sama: warna peruntukan lebih banyak bercerita.
    const terbanyak = Math.max(0, ...data.statuses.map((x) => data.lots.features.filter((f) => f.properties.status === x.key).length));
    if (terbanyak > data.lots.features.length * 0.6) { aturWarna("guna"); }
    isiZona(); gambarPanel(); selesai();
    const diminta = new URLSearchParams(location.search).get("lot");
    if (diminta && ada[diminta]) { buka(diminta, true); }
    else if (peta) {
      if (diminta) { S.pesan(`Lot ${diminta} tidak ditemukan di peta publik.`, true); }
      peta.keKotak(S.batas(data.lots.features), { duration: S.kurangGerak() ? 0 : 1600, maxZoom: 14 });
    }
    penanda = JSON.stringify(data.lots.features.map((f) => [f.properties.code, f.properties.status, f.properties.loi]));
  }).catch((galat) => { selesai(); S.pesan(galat.message, true, { label: "Muat ulang", jalan: () => location.reload() }); $("ringkas-lot").textContent = galat.message; });

  // Status lot berubah sepanjang hari: periksa ulang tiap menit selama layar
  // terlihat (server menjawab 304 bila tidak ada perubahan).
  setInterval(() => {
    if (document.hidden || !data) { return; }
    muat(true).then(() => {
      const kini = JSON.stringify(data.lots.features.map((f) => [f.properties.code, f.properties.status, f.properties.loi]));
      if (penanda && kini !== penanda) { S.pesan("Ketersediaan lot diperbarui."); }
      penanda = kini;
      gambarBaki();
    }).catch(() => { /* coba lagi menit berikutnya */ });
  }, 60000);
})();
