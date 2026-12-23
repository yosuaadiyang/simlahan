/* Ruang kerja kawasan (petugas): satu layar untuk peta, permohonan, tugas,
 * Korwil, lapisan, dan rincian lot. Dialog besarnya (papan alur, rekap,
 * register, impor) ada di ruang-dialog.js. */
window.RuangKerja = (function () {
  "use strict";
  const S = window.SatuPeta;
  const { h, pasang, ikon, $, angka, ha, rp, rpRingkas, tanggal } = S;
  S.mulaiTema();

  const baca = (id) => JSON.parse($(id).textContent);
  const K = { url: baca("rk-urls"), hak: baca("rk-hak"), topik: baca("rk-topik"), jenis: baca("rk-jenis"), data: null, kerja: null, ada: {}, pendengar: [] };
  const badan = document.body.dataset;
  const wadah = $("peta"), panel = $("panel-kerja"), isiPanel = $("isi-panel"), kartu = $("kartu"), panggung = $("panggung");
  const peta = K.peta = S.buatPeta(wadah, { pusat: [parseFloat(badan.lng), parseFloat(badan.lat)], zoom: (parseFloat(badan.zoom) || 11) - 0.8 });
  if (!peta) {
    pasang(wadah.appendChild(document.createElement("div")), h`<p>Peramban ini tidak dapat menampilkan peta interaktif (WebGL mati).</p><p>Panel permohonan, tugas, dan rekap tetap bisa dipakai.</p>`).className = "sp-gagal";
  }
  const isiUrl = (nama, nilai) => K.url[nama].replace(/\/0(?=[./])/, `/${nilai}`).replace("NOMOR", encodeURIComponent(nilai));
  K.isiUrl = isiUrl;
  const urut = (a, b) => String(a).localeCompare(String(b), "id", { numeric: true });
  const gabung = (...bagian) => bagian.filter(Boolean).join(", ");
  const kini = () => new Date();
  const jam = () => kini().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });

  // ------------------------------------------------------------ kategori warna

  const KATEGORI = {
    tahap: { kunci: (p) => p.stage_group, warna: (p) => p.stage_color, ekspresi: ["get", "stage_color"] },
    status: { kunci: (p) => p.status_label, warna: (p) => p.status_color, ekspresi: ["get", "status_color"] },
    guna: { kunci: (p) => p.use || "Belum diisi", warna: (p) => p.use_color, ekspresi: ["get", "use_color"] }
  };
  let mode = "tahap";
  const mati = { tahap: new Set(), status: new Set(), guna: new Set() };
  const saring = { wilayah: "", zona: "" };
  const pilihan = K.pilihan = new Set();
  let modePilih = false;
  let aktif = "kawasan";
  let terbuka = null, rinci = null, tabLot = "ringkas";
  const semuaLot = () => K.data.lots.features.map((f) => f.properties);
  const cocok = (p) => Object.keys(mati).every((m) => !mati[m].has(KATEGORI[m].kunci(p))) && (!saring.wilayah || String(p.region_id) === saring.wilayah) && (!saring.zona || String(p.zone_id) === saring.zona);
  const tampil = () => K.data.lots.features.filter((f) => cocok(f.properties));

  function aturWarna(nama) {
    mode = nama;
    if (peta && peta.map.getSource("lot")) { peta.warnaLot(KATEGORI[mode].ekspresi); if (peta.tiga) { isiMassa(); } }
    gambarPanel();
    if (terbuka) { gambarKartu(); }
  }

  // ------------------------------------------------------------ muat data

  async function muatPeta(diam) {
    const segar = await S.api(K.url.data, diam ? { cache: "no-store" } : {});
    K.data = segar;
    K.ada = {};
    segar.lots.features.forEach((f) => { K.ada[f.properties.id] = f; });
    [...pilihan].forEach((id) => { if (!K.ada[id]) { pilihan.delete(id); } });
    gambarPanel(); waktu();
    if (peta) { await peta.siap; }
    gambarPeta(); gambarBaki();
  }
  async function muatKerja(diam) {
    const lama = K.kerja ? new Set(K.kerja.requests.map((r) => r.number)) : null;
    K.kerja = await S.api(K.url.work, diam ? { cache: "no-store" } : {});
    if (lama) {
      const baru = K.kerja.requests.filter((r) => !lama.has(r.number));
      if (baru.length) { S.pesan(baru.length === 1 ? `Permohonan baru: ${baru[0].company}, ${baru[0].project}` : `${baru.length} permohonan baru masuk.`, false, { label: "Buka", jalan: () => (baru.length === 1 ? K.bukaPermohonan(baru[0].number) : bukaPanel("permohonan")) }); }
    }
    lencana(); gambarPanel(); waktu();
    K.pendengar.forEach((fn) => fn());
  }
  K.muatPeta = muatPeta; K.muatKerja = muatKerja;
  K.muatSemua = () => Promise.all([muatPeta(true), muatKerja(true)]);
  function waktu() { $("waktu-data").textContent = `Data ${jam()}`; }
  function lencana() {
    const baru = K.kerja.requests.filter((r) => r.status === "diajukan").length;
    const tugas = K.kerja.tasks.filter((t) => t.mine && t.status !== "selesai").length;
    [[$("jumlah-baru"), baru], [document.querySelector("#tab-permohonan .sp-lencana"), K.kerja.requests.length], [document.querySelector("#tab-tugas .sp-lencana"), tugas]].forEach(([el, n]) => { el.textContent = n > 99 ? "99+" : n; el.hidden = !n; });
    $("lonceng").title = baru ? `${baru} permohonan baru belum ditinjau` : "Tidak ada permohonan baru";
  }

  // ------------------------------------------------------------ peta

  const LAPISAN = [
    ["boundary", "Batas wilayah kerja", { isi: false, warna: "#ff5b4d", tampil: true, tebal: 2.2, putus: [3, 2] }],
    ["regions", "Wilayah", { isi: false, warna: "#ffffff", tampil: true, tebal: 2.6 }],
    ["zones", "Zona", { isi: false, warna: "#ffe08a", tampil: true, tebal: 1.7, putus: [3, 2] }],
    ["korwil", "Wilayah Korwil", { tampil: false, tembus: 0.2, tebal: 2 }],
    ["command_plots", "Bidang pembebasan lahan", { tampil: false, tembus: 0.45, tebal: 1 }],
    ["registers", "Area perusahaan terdaftar", { tampil: false, tembus: 0.3, tebal: 2.4 }],
    ["delineations", "Usulan area dari investor", { warna: "#d26bff", tampil: false, tembus: 0.25, tebal: 2.4, putus: [2, 1.5] }]
  ];
  const nyala = {};
  LAPISAN.forEach(([kunci, , o]) => { nyala[kunci] = o.tampil; });
  const tambahan = {}; // id lapisan referensi/langsung yang sudah dimuat -> tampil

  function gambarPeta() {
    if (!peta || !K.data) { return; }
    const fitur = tampil();
    susunLabel(fitur);
    if (!peta.map.getSource("lot")) {
      const bawah = ["korwil", "command_plots"];
      LAPISAN.filter(([k]) => bawah.includes(k)).forEach(([k, , o]) => peta.tambahBidang(k, K.data[k], o));
      peta.tambahLot(K.data.lots, KATEGORI[mode].ekspresi, "id");
      LAPISAN.filter(([k]) => !bawah.includes(k)).forEach(([k, , o]) => peta.tambahBidang(k, K.data[k], o));
      peta.tunjuk((p) => h`<b>${p.code}</b><span>${p.name}</span><br><i class="sp-titik" style="--c:${p.stage_color}"></i>${p.stage || "Tahap belum diisi"}<br>${p.use ? h`${p.use}, ` : ""}${ha(p.area_m2)}${p.investor && h`<br>${p.investor}`}`);
    } else {
      peta.isiSumber("lot", K.data.lots);
      LAPISAN.forEach(([k]) => peta.isiSumber(k, K.data[k]));
    }
    peta.saringLot(["in", ["get", "id"], ["literal", fitur.map((f) => f.properties.id)]]);
    if (peta.tiga) { isiMassa(); }
    if (terbuka) { peta.tandai(terbuka, { buka: true }); }
    pilihan.forEach((id) => peta.tandai(id, { pilih: true }));
    peta.map.triggerRepaint();
  }
  const isiMassa = () => peta.isiSumber("massa", S.massa(tampil(), KATEGORI[mode].warna));
  function susunLabel(fitur) {
    peta.labelLot = fitur.slice().sort((a, b) => b.properties.area_m2 - a.properties.area_m2)
      .filter((f) => f.properties.center)
      .map((f) => ({ teks: f.properties.code, titik: f.properties.center, kotak: S.batas([f]), utama: f.properties.id === terbuka }))
      .sort((a, b) => Number(b.utama) - Number(a.utama));
    peta.labelZona = K.data.zones.features.map((f) => { const b = S.batas([f]); return { teks: f.properties.name, titik: [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2] }; });
  }

  // ------------------------------------------------------------ panel kiri

  const PANEL = {};
  function bukaPanel(nama) {
    const sama = nama === aktif;
    aktif = nama;
    document.querySelectorAll("#rel [data-panel]").forEach((t) => { const ya = t.dataset.panel === nama; t.setAttribute("aria-selected", String(ya)); t.tabIndex = ya ? 0 : -1; });
    panel.setAttribute("aria-labelledby", `tab-${nama}`);
    panel.classList.add("buka");
    panggung.classList.add("ada-kiri");
    if (S.sempit() && terbuka) { tutupLot(); }
    if (!sama) { isiPanel.scrollTop = 0; }
    gambarPanel();
  }
  K.bukaPanel = bukaPanel;
  function tutupPanel() { panel.classList.remove("buka"); panggung.classList.remove("ada-kiri"); document.querySelectorAll("#rel [data-panel]").forEach((t) => t.setAttribute("aria-selected", "false")); }
  $("rel").addEventListener("click", (kejadian) => {
    const t = kejadian.target.closest("[data-panel]");
    if (!t) { return; }
    if (t.dataset.panel === aktif && panel.classList.contains("buka")) { tutupPanel(); } else { bukaPanel(t.dataset.panel); }
  });
  $("rel").addEventListener("keydown", (kejadian) => {
    const tab = [...document.querySelectorAll("#rel [data-panel]")];
    const i = tab.indexOf(document.activeElement);
    const geser = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[kejadian.key];
    if (i < 0 || !geser) { return; }
    kejadian.preventDefault();
    tab[(i + geser + tab.length) % tab.length].focus();
  });
  panel.addEventListener("sp:tutup", tutupPanel);
  S.lembar(panel);

  function gambarPanel() {
    if (!panel.classList.contains("buka")) { return; }
    const gulir = isiPanel.querySelector(".sp-panel-isi");
    const posisi = gulir && isiPanel.dataset.nama === aktif ? gulir.scrollTop : 0;
    // Jangan menimpa kotak cari yang sedang diketik saat data disegarkan.
    const fokus = isiPanel.contains(document.activeElement) ? document.activeElement : null;
    const ingat = fokus && fokus.id ? { id: fokus.id, a: fokus.selectionStart, b: fokus.selectionEnd } : null;
    isiPanel.dataset.nama = aktif;
    const siap = aktif === "kawasan" || aktif === "lapisan" ? K.data : K.kerja;
    pasang(isiPanel, siap ? PANEL[aktif]() : kepala("Memuat…", ""));
    const baru = isiPanel.querySelector(".sp-panel-isi");
    if (baru) { baru.scrollTop = posisi; }
    if (ingat && $(ingat.id)) { $(ingat.id).focus({ preventScroll: true }); try { $(ingat.id).setSelectionRange(ingat.a, ingat.b); } catch (galat) { /* bukan kolom teks */ } }
  }
  K.gambarPanel = gambarPanel;
  const kepala = (judul, ket, tombol) => h`<div class="sp-panel-kepala"><div><h2>${judul}</h2>${ket && h`<p class="sp-redup sp-kecil">${ket}</p>`}</div>${tombol}<button type="button" class="sp-ikon-tombol" data-aksi="tutup-panel" aria-label="Tutup panel">${ikon("tutup")}</button></div>`;
  const pilihOpsi = (id, label, kosong, daftar, nilai) => h`<label class="sp-hanya-baca" for="${id}">${label}</label><select class="sp-kolom" id="${id}"><option value="">${kosong}</option>${daftar.map(([v, t]) => h`<option value="${v}"${String(v) === String(nilai) ? h` selected` : ""}>${t}</option>`)}</select>`;

  // ---------------------------------------- Kawasan

  function jumlahkan(daftar) {
    const t = { luas: 0, hpl: 0, bebas: 0, investasi: 0, pekerja: 0, hutan: {}, perusahaan: new Set() };
    daftar.forEach((p) => {
      t.luas += p.area_m2; t.hpl += p.forest_hpl_m2; t.bebas += p.control_m2; t.investasi += p.investment; t.pekerja += p.workforce;
      p.registers.forEach((n) => t.perusahaan.add(n)); if (p.investor) { t.perusahaan.add(p.investor); }
      Object.entries(p.forest || {}).forEach(([k, v]) => { t.hutan[k] = (t.hutan[k] || 0) + v; });
    });
    return t;
  }

  PANEL.kawasan = () => {
    const semua = semuaLot(), lihat = tampil().map((f) => f.properties), t = jumlahkan(lihat), k = KATEGORI[mode];
    const dalamArea = semua.filter((p) => (!saring.wilayah || String(p.region_id) === saring.wilayah) && (!saring.zona || String(p.zone_id) === saring.zona));
    const kelompok = new Map();
    dalamArea.forEach((p) => { const n = k.kunci(p), g = kelompok.get(n) || { n: 0, luas: 0, warna: k.warna(p), urut: mode === "tahap" ? p.stage_order : 0 }; g.n += 1; g.luas += p.area_m2; g.urut = Math.min(g.urut, mode === "tahap" ? p.stage_order : 0); kelompok.set(n, g); });
    const daftar = [...kelompok].sort((a, b) => (mode === "tahap" ? a[1].urut - b[1].urut : b[1].luas - a[1].luas));
    const total = dalamArea.reduce((n, p) => n + p.area_m2, 0);
    const disaring = saring.wilayah || saring.zona || Object.values(mati).some((s) => s.size);
    const zona = K.data.zones_list.filter((z) => !saring.wilayah || String(z.region_id) === saring.wilayah).sort((a, b) => urut(a.name, b.name));
    return h`${kepala("Kawasan", `${angka(lihat.length)}${lihat.length === semua.length ? "" : ` dari ${angka(semua.length)}`} lot tampil`)}
      <div class="sp-panel-isi">
        <section class="sp-seksi"><div class="sp-kpi">
          <div><b>${ha(t.luas)}</b><span>Luas</span></div>
          <div title="${rp(t.investasi)}"><b>${t.investasi ? rpRingkas(t.investasi) : "Rp0"}</b><span>Nilai investasi</span></div>
          <div><b>${angka(t.pekerja)}</b><span>Tenaga kerja</span></div>
          <div><b>${t.luas ? angka((t.bebas * 100) / t.luas, 1) : 0}%</b><span>Lahan dikuasai</span></div>
        </div>
        <div class="sp-kisi" style="margin-top:14px"><button type="button" class="sp-tombol kecil" data-buka="rekap">${ikon("grafik")}Rekap</button><button type="button" class="sp-tombol kecil" data-buka="papan">${ikon("papan")}Papan alur</button></div></section>
        <section class="sp-seksi">
          <div class="sp-ruas" role="group" aria-label="Warna lot menurut">${[["tahap", "Tahap"], ["status", "Ketersediaan"], ["guna", "Peruntukan"]].map(([v, n]) => h`<button type="button" data-warna="${v}" aria-pressed="${v === mode}">${n}</button>`)}</div>
          <div class="sp-tumpuk" style="margin:12px 0 6px" aria-hidden="true">${daftar.map(([, g]) => h`<span style="--c:${g.warna};flex:${Math.max(g.luas, total / 200)}"></span>`)}</div>
          <div class="sp-saring" role="group" aria-label="Saring lot">${daftar.map(([nama, g]) => h`<button type="button" data-saring="${nama}" aria-pressed="${!mati[mode].has(nama)}"><i class="sp-titik" style="--c:${g.warna}"></i><span class="nama">${nama}</span><span class="jumlah">${g.n}<small>${ha(g.luas)}</small></span></button>`)}</div>
        </section>
        <section class="sp-seksi">
          <div class="sp-seksi-kepala"><h3>Daftar lot</h3>${disaring && h`<button type="button" class="sp-tautan sp-kecil" data-aksi="hapus-saring">Tampilkan semua</button>`}</div>
          ${K.data.regions_list.length || K.data.zones_list.length ? h`<div class="sp-kisi" style="margin-bottom:8px"><div>${pilihOpsi("pilih-wilayah", "Wilayah", "Semua wilayah", K.data.regions_list.map((r) => [r.id, r.name]), saring.wilayah)}</div><div>${pilihOpsi("pilih-zona", "Zona", "Semua zona", zona.map((z) => [z.id, z.name]), saring.zona)}</div></div>` : ""}
          <ul class="sp-daftar">${lihat.sort((a, b) => urut(a.code, b.code)).map((p) => h`<li${p.id === terbuka ? h` class="aktif"` : ""}><button type="button" data-lot="${p.id}"${modePilih ? h` aria-pressed="${pilihan.has(p.id)}"` : ""}><i class="sp-titik${pilihan.has(p.id) ? " pilih" : ""}" style="--c:${k.warna(p)}"></i><span><b>${p.code}</b><small>${p.investor || gabung(p.use, p.stage) || p.name}</small></span><span class="luas">${ha(p.area_m2)}</span></button></li>`)}${!lihat.length && h`<li class="sp-redup">${semua.length ? "Tidak ada lot yang cocok dengan saringan." : "Belum ada lot. Impor berkas KMZ, SHP, atau GeoJSON dari tab Lapisan."}</li>`}</ul>
        </section>
      </div>`;
  };

  // ---------------------------------------- Permohonan

  const saringMohon = { kata: "", status: "", direktorat: "" };
  const cocokMohon = (r) => (!saringMohon.status || r.status === saringMohon.status) && (!saringMohon.direktorat || String(r.directorate_id) === saringMohon.direktorat) && (!saringMohon.kata || [r.number, r.company, r.project, r.sector, r.plots.join(" ")].join(" ").toLowerCase().includes(saringMohon.kata.toLowerCase()));
  K.kartuMohon = (r) => h`<button type="button" class="rk-kartu" data-mohon="${r.number}"><span class="rk-kartu-atas"><b>${r.company}</b><span class="sp-redup sp-kecil">${r.days ? `${r.days} hari` : "hari ini"}</span></span><span>${r.project}</span><span class="sp-redup sp-kecil">${r.number}${r.plots.length ? `, ${r.plots.length > 3 ? `${r.plots.length} lot` : r.plots.join(", ")}` : r.drawn ? ", area digambar" : ""}</span><span class="rk-maju"><i style="--p:${r.progress}%"></i><span class="sp-kecil">${gabung(r.step, r.directorate)}</span></span></button>`;
  PANEL.permohonan = () => {
    const daftar = K.kerja.requests, lihat = daftar.filter(cocokMohon);
    const status = new Map(daftar.map((r) => [r.status, r.status_label]));
    return h`${kepala("Permohonan LoI", daftar.length ? `${daftar.length} sedang berjalan, ${daftar.filter((r) => r.status === "diajukan").length} baru` : "Tidak ada yang sedang berjalan")}
      <div class="sp-panel-isi">
        <section class="sp-seksi">
          <button type="button" class="sp-tombol utama lebar" data-buka="papan">${ikon("papan")}Buka papan alur</button>
          <div class="rk-saring"><label class="sp-hanya-baca" for="cari-mohon">Cari permohonan</label><input class="sp-kolom" type="search" id="cari-mohon" placeholder="Nomor, perusahaan, proyek, atau lot" value="${saringMohon.kata}"></div>
          <div class="sp-kisi">
            <div>${pilihOpsi("mohon-status", "Status", "Semua status", [...status], saringMohon.status)}</div>
            <div>${pilihOpsi("mohon-direktorat", "Direktorat", "Semua direktorat", K.kerja.directorates.map((d) => [d.id, d.label]), saringMohon.direktorat)}</div>
          </div>
        </section>
        <section class="sp-seksi"><div class="rk-tumpukan">${lihat.map(K.kartuMohon)}${!lihat.length && h`<p class="sp-redup">${daftar.length ? "Tidak ada permohonan yang cocok." : "Permohonan LoI dari portal akan muncul di sini begitu dikirim."}</p>`}</div></section>
        <section class="sp-seksi"><h3>Beban per direktorat</h3>${bebanKerja()}</section>
      </div>`;
  };
  const bebanKerja = () => {
    const maks = Math.max(1, ...K.kerja.workload.map((w) => w.requests + w.tasks));
    return h`<ul class="rk-beban">${K.kerja.workload.map((w) => h`<li><span title="${w.name}">${w.label}</span><i style="--a:${(w.requests * 100) / maks}%;--b:${(w.tasks * 100) / maks}%"></i><small>${w.requests} permohonan, ${w.tasks} tugas${w.overdue ? h`, <b class="rk-telat">${w.overdue} telat</b>` : ""}</small></li>`)}</ul>`;
  };
  K.bebanKerja = bebanKerja;

  // ---------------------------------------- Tugas

  let lingkup = "saya";
  PANEL.tugas = () => {
    const semua = K.kerja.tasks;
    const isiLingkup = { saya: (t) => t.mine && t.status !== "selesai", semua: (t) => t.status !== "selesai", telat: (t) => t.overdue, selesai: (t) => t.status === "selesai" };
    const lihat = semua.filter(isiLingkup[lingkup]);
    return h`${kepala("Tugas tim", `${semua.filter(isiLingkup.saya).length} tugas untuk Anda, ${semua.filter(isiLingkup.telat).length} terlambat`)}
      <div class="sp-panel-isi">
        <section class="sp-seksi">
          <div class="sp-ruas" role="group" aria-label="Tugas">${[["saya", "Saya"], ["semua", "Semua"], ["telat", "Telat"], ["selesai", "Selesai"]].map(([v, n]) => h`<button type="button" data-lingkup="${v}" aria-pressed="${v === lingkup}">${n}</button>`)}</div>
          ${K.hak.tugas && h`<button type="button" class="sp-tombol lebar" style="margin-top:10px" data-buka="tugas">${ikon("besar")}Tugas baru</button>`}
        </section>
        <section class="sp-seksi"><ul class="rk-tugas">${lihat.map((t) => h`<li${t.overdue ? h` class="telat"` : ""}>
          <div><b>${t.title}</b><small>${gabung(t.assignee || t.directorate || "Belum ada PIC", t.due && `tenggat ${tanggal(t.due)}`)}${t.overdue && h` <b class="rk-telat">terlambat</b>`}</small>${t.note && h`<small>${t.note}</small>`}
          ${(t.request || t.lot) && h`<span class="sp-baris">${t.request && h`<button type="button" class="sp-tautan sp-kecil" data-mohon="${t.request}">${t.request}</button>`}${t.lot && h`<button type="button" class="sp-tautan sp-kecil" data-lot="${t.lot_id}">Lot ${t.lot}</button>`}</span>`}</div>
          ${t.can_update ? h`<select class="sp-kolom kecil" data-status-tugas="${t.id}" aria-label="Status tugas ${t.title}">${K.kerja.task_statuses.map((s) => h`<option value="${s.key}"${s.key === t.status ? h` selected` : ""}>${s.label}</option>`)}</select>` : h`<span class="sp-chip">${t.status_label}</span>`}</li>`)}
          ${!lihat.length && h`<li class="sp-redup">${{ saya: "Tidak ada tugas untuk Anda saat ini.", semua: "Tidak ada tugas terbuka.", telat: "Tidak ada tugas yang terlambat.", selesai: "Belum ada tugas yang selesai dua minggu terakhir." }[lingkup]}</li>`}</ul></section>
      </div>`;
  };

  // ---------------------------------------- Korwil

  PANEL.korwil = () => {
    const daftar = K.kerja.korwil;
    const keluarga = daftar.reduce((n, k) => n + k.families, 0), bebas = daftar.reduce((n, k) => n + k.released, 0);
    const kendali = new Map();
    daftar.forEach((k) => k.control.forEach((c) => { const g = kendali.get(c.key) || { ...c, n: 0, area_ha: 0 }; g.n += c.n; g.area_ha += c.area_ha; kendali.set(c.key, g); }));
    return h`${kepala("Pembebasan lahan", daftar.length ? `${daftar.length} Koordinator Wilayah` : "")}
      <div class="sp-panel-isi">${!daftar.length ? h`<section class="sp-seksi"><p class="sp-redup">Akun Anda tidak punya akses ke data Koordinator Wilayah, atau belum ada Korwil yang terdaftar.</p></section>` : h`
        <section class="sp-seksi"><div class="sp-kpi"><div><b>${angka(keluarga)}</b><span>Warga terdata</span></div><div><b>${keluarga ? angka((bebas * 100) / keluarga, 1) : 0}%</b><span>${angka(bebas)} sudah bebas</span></div></div>
          ${bilahKendali([...kendali.values()])}
          <label class="sp-lapis" style="margin-top:6px"><input type="checkbox" data-lapis="korwil"${nyala.korwil ? h` checked` : ""}><span>Tampilkan wilayah Korwil di peta</span></label>
          <label class="sp-lapis"><input type="checkbox" data-lapis="command_plots"${nyala.command_plots ? h` checked` : ""}><span>Tampilkan bidang pembebasan</span></label>
        </section>
        <section class="sp-seksi">${daftar.map((k) => h`<details class="rk-korwil" data-korwil="${k.id}"><summary><i class="sp-titik" style="--c:${k.color}"></i><span><b>${k.code} ${k.name}</b><small>${k.coordinator || "Koordinator belum ditetapkan"}</small></span><span class="luas">${angka(k.released_pct, 0)}%</span></summary>
          <dl class="sp-data"><dt>Warga terdata</dt><dd>${angka(k.families)}</dd><dt>Sudah bebas</dt><dd>${angka(k.released)}</dd><dt>Mendukung</dt><dd>${angka(k.support_pct, 1)}%</dd>${k.villages && h`<dt>Kampung</dt><dd>${k.villages}</dd>`}</dl>
          ${bilahKendali(k.control)}
          ${k.drawn && h`<button type="button" class="sp-tombol kecil" data-ke-korwil="${k.code}">${ikon("bidik")}Lihat di peta</button>`}</details>`)}</section>`}
      </div>`;
  };
  const bilahKendali = (daftar) => {
    const jumlah = daftar.reduce((n, c) => n + c.n, 0);
    if (!jumlah) { return h`<p class="sp-redup sp-kecil" style="margin-top:8px">Belum ada bidang lahan tercatat.</p>`; }
    return h`<div class="sp-tumpuk" style="margin-top:12px" aria-hidden="true">${daftar.filter((c) => c.n).map((c) => h`<span style="--c:${c.color};flex:${c.n}"></span>`)}</div><ul class="rk-legenda">${daftar.map((c) => h`<li><i class="sp-titik" style="--c:${c.color}"></i>${c.label}<b>${angka(c.n)} bidang, ${angka(c.area_ha, 1)} ha</b></li>`)}</ul>`;
  };

  // ---------------------------------------- Lapisan

  PANEL.lapisan = () => {
    const d = K.data, jenis = new Map();
    d.overlays.forEach((o) => { if (!jenis.has(o.kind)) { jenis.set(o.kind, []); } jenis.get(o.kind).push(o); });
    const baris = (kunci, nama, hidup, warna, n) => h`<label class="sp-lapis"><input type="checkbox" data-lapis="${kunci}"${hidup ? h` checked` : ""}>${warna && h`<i class="sp-titik" style="--c:${warna}"></i>`}<span>${nama}</span>${n !== undefined && h`<small>${n}</small>`}</label>`;
    const bisaImpor = K.hak.impor_lapisan || K.hak.impor_lot || K.hak.impor_batas;
    return h`${kepala("Lapisan peta", "Peta dasar, batas, dan data referensi")}
      <div class="sp-panel-isi">
        ${bisaImpor && h`<section class="sp-seksi"><button type="button" class="sp-tombol utama lebar" data-buka="impor">${ikon("unggah")}Impor KMZ, SHP, atau GeoJSON</button></section>`}
        <section class="sp-seksi"><h3>Peta dasar</h3><div class="sp-ruas" role="group" aria-label="Peta dasar">${Object.entries(S.DASAR).map(([v, x]) => h`<button type="button" data-dasar="${v}" aria-pressed="${peta ? peta.dasar === v : false}">${x.nama}</button>`)}</div>
          <div class="sp-isian" style="margin-top:12px"><label>Kepekatan warna lot<input type="range" id="pekat" min="10" max="90" value="${pekat}"></label></div></section>
        <section class="sp-seksi"><h3>Data kawasan</h3>
          ${LAPISAN.filter(([kunci]) => K.hak.korwil || !["korwil", "command_plots"].includes(kunci)).map(([kunci, nama]) => baris(kunci, nama, nyala[kunci], "", d[kunci].features.length))}
          ${baris("label", "Kode lot di peta", peta ? peta.label : true, "")}</section>
        ${[...jenis].map(([nama, daftar]) => h`<section class="sp-seksi"><h3>${nama}</h3>${daftar.map((o) => h`<div class="rk-lapis">${baris(`ref-${o.id}`, o.name, tambahan[`ref-${o.id}`], o.color)}${o.removable && K.hak.hapus_lapisan && h`<button type="button" class="sp-ikon-tombol" data-hapus-lapisan="${o.id}" data-nama="${o.name}" aria-label="Hapus lapisan ${o.name}">${ikon("tutup")}</button>`}</div>`)}</section>`)}
        ${d.live.length > 0 && h`<section class="sp-seksi"><h3>Lapisan langsung</h3>${d.live.map((o) => baris(`live-${o.id}`, o.name, tambahan[`live-${o.id}`], o.color))}<p class="sp-redup sp-kecil">Diambil dari server penyedianya mengikuti area yang terlihat.</p></section>`}
      </div>`;
  };
  let pekat = 46;

  const urlLangsung = (id) => { const b = peta.map.getBounds(); return `${isiUrl("live", id)}?bbox=${[b.getWest(), b.getSouth(), b.getEast(), b.getNorth()].map((v) => v.toFixed(4)).join(",")}`; };
  async function alihLapisan(kotak) {
    const nama = kotak.dataset.lapis, hidup = kotak.checked;
    if (!peta) { return; }
    if (nama === "label") { peta.label = hidup; peta.map.triggerRepaint(); return; }
    if (nama in nyala) { nyala[nama] = hidup; peta.tampilkan(nama, hidup); return; }
    const [macam, id] = nama.split("-");
    if (peta.map.getSource(nama)) {
      tambahan[nama] = hidup; peta.tampilkan(nama, hidup);
      if (macam === "live" && hidup) { segarkanLangsung(); }
      return;
    }
    if (!hidup) { return; }
    kotak.disabled = true;
    try {
      const koleksi = await S.api(macam === "ref" ? isiUrl("overlay", id) : urlLangsung(id));
      const info = (macam === "ref" ? K.data.overlays : K.data.live).find((o) => String(o.id) === id) || {};
      if (!peta.map.getSource(nama)) { peta.tambahBidang(nama, koleksi, { warna: ["coalesce", ["get", "color"], info.color || "#4c9af7"], tampil: true, sebelum: "lot-isi" }); }
      tambahan[nama] = true;
      if (macam === "ref") { const b = S.batas(koleksi.features); if (b && !didalamLayar(b)) { peta.keKotak(b); } }
      if (!koleksi.features.length) { S.pesan(`Tidak ada objek ${info.name || ""} di area ini.`); }
    } catch (galat) { kotak.checked = false; S.pesan(galat.message, true); }
    kotak.disabled = false;
  }
  const didalamLayar = (b) => { const l = peta.map.getBounds(); return b[0][0] < l.getEast() && b[1][0] > l.getWest() && b[0][1] < l.getNorth() && b[1][1] > l.getSouth(); };
  let jedaLangsung = null;
  function segarkanLangsung() {
    clearTimeout(jedaLangsung);
    jedaLangsung = setTimeout(() => Object.keys(tambahan).filter((n) => n.startsWith("live-") && tambahan[n]).forEach((n) => S.api(urlLangsung(n.slice(5))).then((koleksi) => peta.isiSumber(n, koleksi)).catch(() => { /* layanan luar: coba lagi saat peta digeser */ })), 700);
  }

  // ---------------------------------------- kejadian panel

  document.addEventListener("click", async (kejadian) => {
    const t = kejadian.target.closest("[data-lot],[data-mohon],[data-warna],[data-saring],[data-aksi],[data-lingkup],[data-dasar],[data-ke-korwil],[data-hapus-lapisan]");
    if (!t) { return; }
    const d = t.dataset;
    if (d.lot) {
      const id = Number(d.lot);
      if (modePilih && isiPanel.contains(t) && aktif === "kawasan") { pilihLot(id); return; }
      const dialog = t.closest("dialog");
      if (dialog) { dialog.close(); }
      bukaLot(id, true);
    } else if (d.mohon) { K.bukaPermohonan(d.mohon); }
    else if (d.warna) { aturWarna(d.warna); }
    else if (d.saring) { const s = mati[mode]; if (s.has(d.saring)) { s.delete(d.saring); } else { s.add(d.saring); } gambarPeta(); gambarPanel(); const lagi = [...isiPanel.querySelectorAll("[data-saring]")].find((x) => x.dataset.saring === d.saring); if (lagi) { lagi.focus({ preventScroll: true }); } }
    else if (d.aksi === "hapus-saring") { hapusSaring(); }
    else if (d.aksi === "tutup-panel") { tutupPanel(); }
    else if (d.lingkup) { lingkup = d.lingkup; gambarPanel(); }
    else if (d.dasar && peta) { peta.aturDasar(d.dasar); gambarPanel(); }
    else if (d.keKorwil && peta) {
      const f = K.data.korwil.features.find((x) => x.properties.code === d.keKorwil);
      if (f) { nyala.korwil = true; peta.tampilkan("korwil", true); if (S.sempit()) { tutupPanel(); } peta.keKotak(S.batas([f])); gambarPanel(); }
    } else if (d.hapusLapisan) {
      if (!(await K.yakin(`Hapus lapisan ${d.nama}?`, "Lapisan ini hilang dari peta semua petugas. Berkas aslinya tetap ada di perangkat Anda.", "Hapus lapisan"))) { return; }
      try {
        const jawab = await S.api(isiUrl("layer_delete", d.hapusLapisan), { method: "POST" });
        const nama = `ref-${d.hapusLapisan}`;
        peta.tampilkan(nama, false); delete tambahan[nama];
        await muatPeta(true); S.pesan(jawab.message);
      } catch (galat) { S.pesan(galat.message, true); }
    }
  });
  function hapusSaring() { Object.values(mati).forEach((s) => s.clear()); saring.wilayah = ""; saring.zona = ""; gambarPeta(); gambarPanel(); }
  isiPanel.addEventListener("change", async (kejadian) => {
    const t = kejadian.target;
    if (t.dataset.lapis) { alihLapisan(t); }
    else if (t.id === "pilih-wilayah" || t.id === "pilih-zona") {
      if (t.id === "pilih-wilayah") { saring.wilayah = t.value; saring.zona = ""; } else { saring.zona = t.value; }
      gambarPeta(); gambarPanel();
      if (peta && tampil().length) { peta.keKotak(S.batas(tampil())); }
    } else if (t.id === "mohon-status") { saringMohon.status = t.value; gambarPanel(); }
    else if (t.id === "mohon-direktorat") { saringMohon.direktorat = t.value; gambarPanel(); }
    else if (t.dataset.statusTugas) {
      const isi = new FormData(); isi.set("status", t.value); t.disabled = true;
      try { const jawab = await S.api(isiUrl("task_status", t.dataset.statusTugas), { method: "POST", body: isi }); S.pesan(jawab.message); await muatKerja(true); } catch (galat) { S.pesan(galat.message, true); gambarPanel(); }
    }
  });
  isiPanel.addEventListener("input", (kejadian) => {
    if (kejadian.target.id === "cari-mohon") { saringMohon.kata = kejadian.target.value; gambarPanel(); }
    else if (kejadian.target.id === "pekat" && peta && peta.map.getLayer("lot-isi")) {
      pekat = Number(kejadian.target.value);
      const p = pekat / 100, keadaan = (n) => ["boolean", ["feature-state", n], false];
      peta.map.setPaintProperty("lot-isi", "fill-opacity", ["case", keadaan("buka"), Math.min(1, p + 0.3), keadaan("pilih"), Math.min(1, p + 0.24), keadaan("tunjuk"), Math.min(1, p + 0.2), p]);
    }
  });
  document.addEventListener("toggle", (kejadian) => { if (kejadian.target.id === "menu-akun" && kejadian.target.open) { setTimeout(() => document.addEventListener("click", tutupMenu, { once: true }), 0); } }, true);
  const tutupMenu = () => { $("menu-akun").open = false; };
  $("muat-ulang").addEventListener("click", () => K.muatSemua().then(() => S.pesan("Data sudah yang terbaru."), (galat) => S.pesan(galat.message, true)));
  $("lonceng").addEventListener("click", () => { if (K.kerja) { saringMohon.status = K.kerja.requests.some((r) => r.status === "diajukan") ? "diajukan" : ""; saringMohon.direktorat = ""; saringMohon.kata = ""; } aktif = ""; bukaPanel("permohonan"); });

  // ------------------------------------------------------------ rincian lot

  const JALUR = { hpl: "Hak pengelolaan (HPL)", pl: "PL otoritas kawasan", cc: "Clean & Clear" };
  async function bukaLot(id, terbang) {
    const f = K.ada[id];
    if (!f) { S.pesan("Lot itu sudah tidak ada di data kawasan.", true); return; }
    if (terbuka && peta) { peta.tandai(terbuka, { buka: false }); }
    if (terbuka !== id) { rinci = null; tabLot = "ringkas"; kartu.classList.remove("tinggi"); }
    terbuka = id;
    if (!cocok(f.properties)) { hapusSaring(); }
    if (peta) { peta.tandai(id, { buka: true }); susunLabel(tampil()); peta.map.triggerRepaint(); }
    if (S.sempit()) { tutupPanel(); }
    panggung.classList.add("ada-kanan");
    kartu.hidden = false;
    gambarKartu(); gambarPanel();
    if (terbang && peta && f.geometry) { peta.keKotak(S.batas([f])); }
    try { history.replaceState(null, "", `?lot=${encodeURIComponent(f.properties.code)}`); } catch (galat) { /* berkas lokal */ }
    try { const segar = await S.api(isiUrl("lot", id), { cache: "no-store" }); if (terbuka === id) { rinci = segar; gambarKartu(); } } catch (galat) { S.pesan(galat.message, true); }
  }
  K.bukaLot = bukaLot;
  function tutupLot() {
    if (terbuka && peta) { peta.tandai(terbuka, { buka: false }); }
    terbuka = null; rinci = null; kartu.hidden = true;
    panggung.classList.remove("ada-kanan");
    if (peta && K.data) { susunLabel(tampil()); peta.map.triggerRepaint(); }
    try { history.replaceState(null, "", location.pathname); } catch (galat) { /* berkas lokal */ }
    gambarPanel();
  }
  kartu.addEventListener("sp:tutup", tutupLot);

  const baris = (nama, nilai) => (nilai || nilai === 0 ? h`<dt>${nama}</dt><dd>${nilai}</dd>` : "");
  const kelas = (daftar, luas, kosong) => { const k = Object.entries(daftar || {}).sort((a, b) => b[1] - a[1]); return k.length ? h`<div class="sp-ruang-bar lebar">${k.map(([n, v]) => h`<div><span>${n}</span><i style="--p:${luas ? Math.min(100, (v * 100) / luas) : 0}%"></i><b>${ha(v)}</b></div>`)}</div>` : h`<p class="sp-redup sp-kecil">${kosong}</p>`; };

  const TAB = {
    ringkas: (d) => h`
      <section class="sp-seksi"><dl class="sp-data">
        ${baris("Peruntukan", d.use || d.zoning)}${baris("Wilayah", d.region)}${baris("Zona", d.zone)}${baris("Nomor lot", d.sublot)}${baris("Pulau", d.island)}${baris("Kawasan bebas", d.free_zone)}${baris("Kecamatan", d.district)}${baris("Kelurahan", d.village)}${baris("Status lahan", d.plot_status)}${baris("Tampil di portal", d.visibility)}
        ${d.center && h`<dt>Koordinat</dt><dd><button type="button" class="sp-tautan sp-kecil" data-kartu="koordinat">${S.koordinat(d.center[0], d.center[1])}</button></dd>`}
      </dl></section>
      <section class="sp-seksi"><h3>Investor dan rencana usaha</h3>${d.investor || d.request || d.registers.length || d.business_field || d.investment ? h`<dl class="sp-data">
        ${baris("Investor", d.investor)}${d.request && h`<dt>Permohonan</dt><dd><button type="button" class="sp-tautan" data-mohon="${d.request}">${d.request}</button></dd>`}${baris("Terdaftar", d.registers.join(", "))}${baris("Bidang usaha", d.business_field)}${baris("Rencana bangunan", d.building_plan)}${baris("Nilai investasi", d.investment ? rp(d.investment) : "")}${baris("Tenaga kerja", d.workforce ? angka(d.workforce) : "")}${baris("Utilitas", d.utility_needs)}${baris("PIC investor", gabung(d.pic_investor, d.contact))}${baris("PIC internal", d.pic_internal)}${baris("Mulai", tanggal(d.start_date))}${baris("Jangka waktu", d.term_years ? `${d.term_years} tahun` : "")}
      </dl>` : h`<p class="sp-redup sp-kecil">Belum ada investor untuk lot ini.</p>`}</section>
      ${d.ipl_rate > 0 && h`<section class="sp-seksi"><h3>IPL per tahun</h3><p class="sp-luas" title="${rp(d.ipl_year)}">${rpRingkas(d.ipl_year)}</p><p class="sp-redup sp-kecil">${rp(d.ipl_rate)}/m² per tahun</p></section>`}
      <section class="sp-seksi"><h3>Kawasan hutan di dalam lot</h3>${kelas(d.forest, d.area_m2, "Tidak beririsan dengan kawasan hutan.")}${d.forest_hpl_m2 > 0 && h`<p class="sp-info" style="margin-top:10px">Perlu proses HPL: <b>${ha(d.forest_hpl_m2)}</b></p>`}</section>
      <section class="sp-seksi"><h3>Penguasaan lahan</h3>${kelas(d.control, d.area_m2, "Belum ada data penguasaan di dalam lot.")}<p class="sp-redup sp-kecil" style="margin-top:8px">Terukur ${ha(d.control_m2)} (${angka(d.control_pct, 1)}% luas lot)${d.metrics_at && `, dihitung ${new Date(d.metrics_at).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })}`}.</p>${d.can_edit && h`<button type="button" class="sp-tombol kecil" style="margin-top:8px" data-aksi-lot="hitung">${ikon("segar")}Hitung ulang</button>`}</section>
      ${d.note && h`<section class="sp-seksi"><h3>Catatan internal</h3><p class="rk-catatan">${d.note}</p></section>`}`,
    ruang: (d) => {
      const e = d.envelope;
      if (!e) { return h`<section class="sp-seksi"><p class="sp-redup">Isi peruntukan lot dulu untuk menghitung kapasitas bangunannya.</p></section>`; }
      return h`<section class="sp-seksi"><p class="sp-redup sp-kecil">Ketentuan indikatif untuk peruntukan ${d.use}.</p>
        <div class="sp-ruang-bar" style="margin-top:12px"><div><span class="sp-redup">Tapak (KDB)</span><i style="--p:${e.kdb}%;--c:${d.use_color}"></i><b>${angka(e.kdb)}%</b></div><div><span class="sp-redup">Hijau (KDH)</span><i style="--p:${e.kdh}%;--c:#3fae72"></i><b>≥ ${angka(e.kdh)}%</b></div></div></section>
        <section class="sp-seksi"><div class="sp-kpi"><div><b>${angka(e.footprint_m2)} m²</b><span>Tapak maksimum</span></div><div><b>${angka(e.gfa_effective_m2)} m²</b><span>Luas lantai efektif</span></div><div><b>${e.floors} lantai</b><span>${angka(e.height_m, 1)} m tinggi</span></div><div><b>${angka(e.rth_min_m2)} m²</b><span>Ruang hijau minimum</span></div></div></section>
        <section class="sp-seksi"><dl class="sp-data">${baris("KLB", angka(e.klb, 2))}${baris("Luas lantai menurut KLB", `${angka(e.gfa_m2)} m²`)}${baris("Batas lantai", `${e.max_floors} lantai, @ ${angka(e.floor_height, 1)} m`)}${baris("Garis sempadan", `${angka(e.gsb, 1)} m`)}</dl>
        ${e.limited_by_height && h`<p class="sp-info" style="margin-top:10px">Jumlah lantai dibatasi ketentuan tinggi. KLB sebenarnya memungkinkan ${e.floors_by_klb} lantai.</p>`}
        <button type="button" class="sp-tombol utama lebar" style="margin-top:14px" data-kartu="tiga">${ikon("kubus")}Lihat simulasi bangunan 3D</button></section>`;
    },
    progres: (d) => h`<section class="sp-seksi"><div class="sp-seksi-kepala"><h3>Tahap kerja sama</h3><b class="sp-angka">${d.progress}%</b></div>
        <ol class="rk-tahap">${d.timeline.map((s) => h`<li class="${s.current ? "kini" : s.done ? "sudah" : ""}" style="--c:${s.color}"><button type="button" data-tahap="${s.order}"${d.can_stage ? "" : h` disabled`} title="${d.can_stage ? "Pindahkan lot ke tahap ini" : ""}"><span>${s.name}</span>${s.date && h`<time>${tanggal(s.date)}</time>`}</button></li>`)}</ol>
        ${d.can_stage && h`<p class="sp-redup sp-kecil">Klik salah satu tahap untuk memindahkan lot ke sana.</p>`}</section>
      ${Object.entries(JALUR).map(([j, nama]) => h`<section class="sp-seksi"><h3>${nama}</h3><div class="rk-langkah" role="group" aria-label="${nama}">${K.data.tracks[j].map((label, i) => h`<button type="button" class="${i <= d[j] ? "sudah" : ""}" aria-pressed="${i === d[j]}" data-jalur="${j}" data-langkah="${i}" data-label="${label}"${d.can_stage ? "" : h` disabled`} title="${label}"><i></i></button>`)}</div><p class="sp-kecil"><b>${K.data.tracks[j][d[j]] || "Belum diisi"}</b>${(j === "pl" ? d.pl_note : j === "cc" ? d.cc_note : "") && h`<br><span class="sp-redup">${j === "pl" ? d.pl_note : d.cc_note}</span>`}</p></section>`)}
      ${d.tasks.length > 0 && h`<section class="sp-seksi"><h3>Tugas</h3><ul class="rk-riwayat">${d.tasks.map((t) => h`<li><b>${t.title}</b><small>${gabung(t.status, t.due && `tenggat ${tanggal(t.due)}`)}${t.overdue && h` <b class="rk-telat">terlambat</b>`}</small></li>`)}</ul></section>`}
      <section class="sp-seksi"><h3>Riwayat</h3>${d.events.length ? h`<ul class="rk-riwayat">${d.events.map((e) => h`<li><b>${e.track}: ${e.to}</b><small>${e.from && `sebelumnya ${e.from}, `}${gabung(e.at, e.by)}</small>${e.note && h`<small>${e.note}</small>`}</li>`)}</ul>` : h`<p class="sp-redup sp-kecil">Belum ada perubahan tercatat.</p>`}</section>`,
    surat: (d) => h`<section class="sp-seksi">${d.letters.length ? h`<ul class="rk-riwayat">${d.letters.map((l) => h`<li><b>${l.subject}</b><small>${gabung(`Surat ${String(l.direction).toLowerCase()}`, tanggal(l.date), l.number, l.party)}</small>${l.stage && h`<small>Tahap ${l.stage}</small>`}<span class="sp-baris">${l.file && h`<a class="sp-kecil" href="${l.file}?lihat=1" target="_blank" rel="noopener">Buka berkas</a>`}${l.link && /^https?:/.test(l.link) && h`<a class="sp-kecil" href="${l.link}" target="_blank" rel="noopener noreferrer">Buka tautan</a>`}</span></li>`)}</ul>` : h`<p class="sp-redup sp-kecil">Belum ada surat. Tanggal tiap tahap diambil dari surat paling awal untuk tahap itu.</p>`}</section>
      ${d.can_letter && h`<section class="sp-seksi"><h3>Catat surat</h3><form id="form-surat" class="sp-isian dua">
        <label>Tanggal<input type="date" name="date" required value="${new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10)}"></label>
        <label>Arah<select name="direction"><option value="masuk">Masuk</option><option value="keluar">Keluar</option></select></label>
        <label class="penuh">Perihal<input name="subject" maxlength="255" required></label>
        <label>Nomor<input name="number" maxlength="120"></label><label>Dari atau kepada<input name="party" maxlength="255"></label>
        <label class="penuh">Tahap<select name="stage"><option value="">Tidak terkait tahap</option>${K.data.stages.map((s) => h`<option value="${s.order}">${s.order}. ${s.name}</option>`)}</select></label>
        <label class="penuh">Tautan<input type="url" name="link" maxlength="500" placeholder="https://"></label>
        <label class="penuh">Berkas<input type="file" name="file" accept=".pdf,.jpg,.jpeg,.png"><small>PDF, JPG, atau PNG, maksimal 10 MB</small></label>
        <button type="submit" class="sp-tombol utama penuh">Simpan surat</button></form></section>`}`
  };

  function gambarKartu() {
    const f = K.ada[terbuka];
    if (!f) { tutupLot(); return; }
    const p = f.properties, d = rinci || p;
    const lama = kartu.querySelector(".sp-panel-isi");
    const gulir = lama && kartu.dataset.isi === `${p.id}-${tabLot}` ? lama.scrollTop : 0;
    // Formulir surat yang sedang diisi tidak ikut tergambar ulang.
    if (rinci && tabLot === "surat" && kartu.dataset.isi === `${p.id}-surat` && [...kartu.querySelectorAll("#form-surat [name=subject], #form-surat [name=number], #form-surat [name=party]")].some((x) => x.value)) { return; }
    kartu.dataset.isi = rinci ? `${p.id}-${tabLot}` : "";
    const terpilih = pilihan.has(p.id);
    pasang(kartu, h`<button type="button" class="sp-pegangan" aria-label="Perbesar atau perkecil panel"></button>
      <div class="sp-panel-kepala rk-lot-kepala">${f.geometry && S.siluet(f.geometry, KATEGORI[mode].warna(p), 56)}<div><h2>${p.code}</h2><p class="sp-redup sp-kecil">${p.name}</p><p class="sp-kecil"><b class="sp-angka">${ha(p.area_m2)}</b></p></div><button type="button" class="sp-ikon-tombol" data-kartu="tutup" aria-label="Tutup rincian">${ikon("tutup")}</button></div>
      <div class="rk-chip"><span class="sp-chip" style="--c:${p.stage_color}">${p.stage || "Tahap belum diisi"}</span>${p.status_label !== p.stage && h`<span class="sp-chip" style="--c:${p.status_color}">${p.status_label}</span>`}</div>
      <div class="sp-aksi">
        <button type="button" data-kartu="besar">${ikon("bidik")}Lokasi</button>
        <button type="button" data-kartu="pilih" aria-pressed="${terpilih}">${ikon(terpilih ? "centang" : "besar")}${terpilih ? "Dipilih" : "Pilih"}</button>
        ${rinci && d.can_edit && h`<button type="button" data-kartu="ubah">${ikon("pena")}Ubah</button>`}
        <a download href="${K.url.lots_kml}?lahan=${encodeURIComponent(p.code)}">${ikon("unduh")}KML</a>
        ${p.center && h`<a target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&amp;destination=${p.center[1]},${p.center[0]}">${ikon("arah")}Arah</a>`}
      </div>
      <div class="sp-tab" role="tablist" aria-label="Rincian lot">${[["ringkas", "Ringkasan"], ["ruang", "Ruang dan 3D"], ["progres", "Progres"], ["surat", `Surat${rinci && rinci.letters.length ? ` (${rinci.letters.length})` : ""}`]].map(([v, n]) => h`<button type="button" role="tab" data-tab-lot="${v}" aria-selected="${v === tabLot}">${n}</button>`)}</div>
      <div class="sp-panel-isi" role="tabpanel">${rinci ? TAB[tabLot](d) : h`<section class="sp-seksi"><p class="sp-redup">Memuat rincian…</p></section>`}</div>
      ${rinci && (d.can_edit || d.portal_url) ? h`<div class="sp-panel-kaki sp-baris">
        ${d.can_edit && (d.loi_open ? h`<button type="button" class="sp-tombol kecil" data-aksi-lot="tutup">Tutup untuk LoI</button>` : d.can_open ? h`<button type="button" class="sp-tombol utama kecil" data-aksi-lot="buka">Buka untuk LoI</button>` : "")}
        ${d.can_edit && h`<a class="sp-tombol kecil" href="${d.plot_admin_url}">${ikon("lot")}Batas lahan</a>`}
        ${d.portal_url && h`<a class="sp-tombol kecil" href="${d.portal_url}" target="_blank" rel="noopener">Lihat di portal</a>`}</div>` : ""}`);
    kartu.querySelector(".sp-panel-isi").scrollTop = gulir;
    S.lembar(kartu);
  }

  async function aksiLot(isi, kabar, tombol) {
    const id = terbuka;
    const badanForm = isi instanceof FormData ? isi : new FormData();
    if (!(isi instanceof FormData)) { Object.entries(isi).forEach(([k, v]) => badanForm.set(k, v)); }
    if (tombol) { tombol.disabled = true; }
    try {
      const segar = await S.api(isiUrl("lot_action", id), { method: "POST", body: badanForm });
      if (isi instanceof FormData) { kartu.dataset.isi = ""; }
      if (terbuka === id) { rinci = segar; gambarKartu(); }
      S.pesan(kabar);
      await muatPeta(true);
      if (terbuka === id) { gambarKartu(); }
      return true;
    } catch (galat) { S.pesan(galat.message, true); if (tombol) { tombol.disabled = false; } return false; }
  }
  kartu.addEventListener("click", async (kejadian) => {
    const t = kejadian.target.closest("[data-kartu],[data-tab-lot],[data-aksi-lot],[data-tahap],[data-jalur]");
    if (!t || !terbuka) { return; }
    const p = K.ada[terbuka].properties, f = K.ada[terbuka], d = t.dataset;
    if (d.tabLot) { tabLot = d.tabLot; gambarKartu(); const x = kartu.querySelector(`[data-tab-lot="${tabLot}"]`); if (x) { x.focus({ preventScroll: true }); } }
    else if (d.kartu === "tutup") { tutupLot(); }
    else if (d.kartu === "besar" && peta && f.geometry) { peta.keKotak(S.batas([f]), { maxZoom: 18 }); }
    else if (d.kartu === "koordinat") { S.salin(`${p.center[1]}, ${p.center[0]}`, "Koordinat disalin."); }
    else if (d.kartu === "pilih") { pilihLot(p.id); }
    else if (d.kartu === "ubah") { K.ubahLot(p.id); }
    else if (d.kartu === "tiga" && peta) { isiMassa(); peta.aturTiga(true, { diam: true }); kartu.classList.remove("tinggi"); peta.keKotak(S.batas([f]), { pitch: 60, bearing: -24, maxZoom: 17.5 }); }
    else if (d.aksiLot) { aksiLot({ aksi: d.aksiLot }, { hitung: "Hutan dan penguasaan dihitung ulang.", buka: "Lot dibuka untuk LoI.", tutup: "Lot ditutup untuk LoI." }[d.aksiLot], t); }
    else if (d.tahap !== undefined) {
      const s = rinci.timeline.find((x) => String(x.order) === d.tahap);
      if (s.current) { return; }
      const catatan = await K.yakin(`Pindahkan ${p.code} ke tahap ${s.name}?`, "Perubahan tercatat di riwayat lot dengan nama Anda.", "Simpan tahap", true);
      if (catatan !== false) { aksiLot({ aksi: "tahap", tahap: d.tahap, catatan }, `${p.code} sekarang di tahap ${s.name}.`); }
    } else if (d.jalur) {
      if (Number(d.langkah) === rinci[d.jalur]) { return; }
      const catatan = await K.yakin(`${JALUR[d.jalur]}: ${d.label}?`, `Lot ${p.code} dipindahkan ke langkah ini dan tercatat di riwayat.`, "Simpan langkah", true);
      if (catatan !== false) { aksiLot({ aksi: d.jalur, langkah: d.langkah, catatan }, "Langkah disimpan."); }
    }
  });
  kartu.addEventListener("submit", (kejadian) => {
    if (kejadian.target.id !== "form-surat") { return; }
    kejadian.preventDefault();
    const isi = new FormData(kejadian.target); isi.set("aksi", "surat");
    aksiLot(isi, "Surat dicatat.", kejadian.target.querySelector("[type=submit]"));
  });
  K.perbaruiLot = (segar) => { if (terbuka === segar.id) { rinci = segar; gambarKartu(); } };

  // ------------------------------------------------------------ pilih banyak lot

  function pilihLot(id, nilai) {
    const ya = nilai === undefined ? !pilihan.has(id) : nilai;
    if (ya) { pilihan.add(id); } else { pilihan.delete(id); }
    if (peta) { peta.tandai(id, { pilih: ya }); }
    gambarBaki(); gambarPanel();
    if (terbuka === id) { gambarKartu(); }
  }
  function gambarBaki() {
    const kotak = $("baki"), daftar = [...pilihan].map((id) => K.ada[id].properties);
    kotak.hidden = !daftar.length && !modePilih;
    if (kotak.hidden) { return; }
    if (!daftar.length) { pasang(kotak, h`<div><b>Pilih banyak lot</b><span class="sp-redup sp-kecil">Klik lot di peta atau di daftar untuk menjumlahkannya.</span></div><button type="button" class="sp-tombol kecil" data-baki="selesai">Selesai</button>`); return; }
    const t = jumlahkan(daftar), hutan = Object.entries(t.hutan).sort((a, b) => b[1] - a[1]);
    pasang(kotak, h`<div class="rk-baki-isi"><b>${daftar.length} lot, ${ha(t.luas)}</b><span class="sp-redup sp-kecil kode">${daftar.map((p) => p.code).join(", ")}</span></div>
      <dl class="rk-baki-angka"><div><dt>Investasi</dt><dd title="${rp(t.investasi)}">${rpRingkas(t.investasi)}</dd></div><div><dt>Tenaga kerja</dt><dd>${angka(t.pekerja)}</dd></div><div><dt>Perlu HPL</dt><dd title="${hutan.map(([k, v]) => `${k} ${ha(v)}`).join(", ")}">${ha(t.hpl)}</dd></div><div><dt>Dikuasai</dt><dd>${ha(t.bebas)}</dd></div><div><dt>Perusahaan</dt><dd title="${[...t.perusahaan].join(", ")}">${t.perusahaan.size}</dd></div></dl>
      <div class="sp-baris"><button type="button" class="sp-tombol kecil" data-baki="lihat">${ikon("bidik")}Lihat</button><a class="sp-tombol kecil" download href="${K.url.lots_kml}?lahan=${encodeURIComponent(daftar.map((p) => p.code).join(","))}">${ikon("unduh")}KML</a><a class="sp-tombol kecil" target="_blank" rel="noopener" href="${K.url.attachment}?lahan=${encodeURIComponent(daftar.map((p) => p.code).join(","))}">${ikon("cetak")}Lampiran</a><button type="button" class="sp-ikon-tombol" data-baki="kosong" aria-label="Kosongkan pilihan">${ikon("tutup")}</button></div>`);
  }
  $("baki").addEventListener("click", (kejadian) => {
    const t = kejadian.target.closest("[data-baki]");
    if (!t) { return; }
    if (t.dataset.baki === "lihat" && peta) { peta.keKotak(S.batas([...pilihan].map((id) => K.ada[id]))); return; }
    [...pilihan].forEach((id) => { if (peta) { peta.tandai(id, { pilih: false }); } });
    pilihan.clear(); aturPilih(false); gambarBaki(); gambarPanel(); if (terbuka) { gambarKartu(); }
  });
  function aturPilih(hidup) { modePilih = hidup; $("mode-pilih").setAttribute("aria-pressed", String(hidup)); }
  $("mode-pilih").addEventListener("click", () => { aturPilih(!modePilih); gambarBaki(); gambarPanel(); });

  // ------------------------------------------------------------ klik di peta

  function sembul(kejadian, id, p) {
    const daftar = typeof p.rows === "string" ? JSON.parse(p.rows) : p.rows || [];
    const isi = { regions: h`<b>${p.name}</b>`, zones: h`<b>${p.name}</b><br>${p.region}`, boundary: h`<b>${p.name}</b>`, korwil: h`<b>${p.name}</b>`, command_plots: h`<b>${p.name}</b><br>${p.status}`, registers: h`<b>${p.name}</b><br>${gabung(p.status_label, p.activity)}`, delineations: h`<b>${p.name}</b><br>${p.project}<br><button type="button" class="sp-tautan" data-mohon="${p.number}">${p.number}</button>` }[id]
      || h`<b>${p.title}</b>${daftar.length > 0 && h`<table class="rk-mini">${daftar.slice(0, 14).map((r) => h`<tr><th>${r[0]}</th><td>${r[1]}</td></tr>`)}</table>`}`;
    new maplibregl.Popup({ maxWidth: "320px" }).setLngLat(kejadian.lngLat).setHTML(S.isi(isi)).addTo(peta.map);
  }
  if (peta) {
    peta.tepi = () => {
      if (S.sempit()) { return { top: 40, left: 26, right: 70, bottom: kartu.hidden ? 100 : Math.round(wadah.clientHeight * 0.62) }; }
      const lebar = wadah.clientWidth, kiri = panel.classList.contains("buka") ? 510 : 130, kanan = kartu.hidden ? 110 : 480;
      return lebar - kiri - kanan > 160 ? { top: 70, bottom: 90, left: kiri, right: kanan } : { top: 60, bottom: 80, left: 60, right: 60 };
    };
    document.addEventListener("click", (kejadian) => { if (kejadian.target.closest("[data-alat=tiga]") && !peta.tiga && K.data) { isiMassa(); } }, true);
    peta.map.on("click", (kejadian) => {
      if (peta.sibuk || !peta.map.getLayer("lot-isi")) { return; }
      const a = kejadian.originalEvent;
      const lot = peta.map.queryRenderedFeatures(kejadian.point, { layers: ["lot-isi"] })[0];
      if (lot) {
        const id = lot.properties.id;
        if (modePilih || a.shiftKey || a.ctrlKey || a.metaKey) { pilihLot(id); } else { bukaLot(id, false); }
        return;
      }
      const nama = [...LAPISAN.map((l) => l[0]).reverse(), ...Object.keys(tambahan)];
      const lapis = nama.flatMap((n) => peta.idLapisan(n));
      const kena = lapis.length ? peta.map.queryRenderedFeatures(kejadian.point, { layers: lapis })[0] : null;
      if (kena) { sembul(kejadian, kena.source, kena.properties); return; }
      if (S.sempit()) { tutupPanel(); if (terbuka) { tutupLot(); } }
    });
    peta.map.on("moveend", () => { if (Object.keys(tambahan).some((n) => n.startsWith("live-") && tambahan[n])) { segarkanLangsung(); } });
  }
  document.addEventListener("keydown", (kejadian) => {
    if (kejadian.key !== "Escape" || document.querySelector("dialog[open]") || (peta && peta.sibuk)) { return; }
    if ($("menu-akun").open) { $("menu-akun").open = false; } else if (modePilih) { aturPilih(false); gambarBaki(); gambarPanel(); } else if (terbuka) { tutupLot(); }
  });

  // ------------------------------------------------------------ cari cepat

  S.pencarian($("cari"), $("cari-hasil"), (kata) => {
    const ada = (...teks) => teks.join(" ").toLowerCase().includes(kata);
    const hasil = [];
    const perintah = [["Papan alur permohonan", "papan", "papan"], ["Rekap status kawasan", "grafik", "rekap"], ["Register perusahaan", "gedung", "register"]];
    if (K.hak.tugas) { perintah.push(["Buat tugas baru", "tugas", "tugas"]); }
    if (K.hak.impor_lapisan || K.hak.impor_lot || K.hak.impor_batas) { perintah.push(["Impor lapisan, lot, atau batas", "unggah", "impor"]); }
    const perintahCocok = perintah.filter(([n]) => ada(n)).map(([judul, gambar, buka]) => ({ judul, ket: "Buka", ikon: gambar, jalan: () => K.buka(buka) }));
    if (!kata) { hasil.push(...perintahCocok); }
    if (K.kerja) {
      K.kerja.requests.filter((r) => kata && ada(r.number, r.company, r.project)).forEach((r) => hasil.push({ judul: `${r.company}, ${r.project}`, ket: `Permohonan ${r.number}`, ikon: "surat", jalan: () => K.bukaPermohonan(r.number) }));
      K.kerja.registers.filter((r) => kata && ada(r.name, r.activity)).forEach((r) => hasil.push({ judul: r.name, ket: `${r.status_label}, ${ha(r.area_m2)}`, ikon: "gedung", jalan: () => K.buka("register", r.id) }));
      K.kerja.korwil.filter((k) => kata && ada(k.code, k.name, k.coordinator, "korwil")).forEach((k) => hasil.push({ judul: `${k.code} ${k.name}`, ket: "Koordinator Wilayah", ikon: "tim", jalan: () => { bukaPanel("korwil"); const el = isiPanel.querySelector(`[data-korwil="${k.id}"]`); if (el) { el.open = true; el.scrollIntoView({ block: "start" }); } } }));
    }
    if (K.data) {
      K.data.zones.features.filter((f) => kata && ada(f.properties.name)).forEach((f) => hasil.push({ judul: f.properties.name, ket: `Zona di ${f.properties.region}`, ikon: "lapisan", jalan: () => peta && peta.keKotak(S.batas([f])) }));
      semuaLot().filter((p) => !kata || ada(p.code, p.name, p.use, p.region, p.zone, p.investor, p.stage)).sort((a, b) => urut(a.code, b.code)).slice(0, 24).forEach((p) => hasil.push({ judul: p.code, ket: gabung(p.investor || p.use, p.stage, ha(p.area_m2)), warna: KATEGORI[mode].warna(p), jalan: () => bukaLot(p.id, true) }));
    }
    if (kata) { hasil.push(...perintahCocok); }
    return hasil;
  });

  // ------------------------------------------------------------ mulai

  const selesai = () => { const el = $("muat"); if (el) { el.classList.add("lepas"); setTimeout(() => el.remove(), 400); } };
  K.mulai = async () => {
    if (S.sempit()) { tutupPanel(); } else { panggung.classList.add("ada-kiri"); }
    gambarPanel();
    try {
      const awal = muatPeta().then(() => {
        // Tahap kebanyakan lot belum diisi: warna peruntukan lebih bercerita.
        const lot = semuaLot();
        if (lot.filter((p) => p.stage_order < 0).length > lot.length * 0.6 && lot.some((p) => p.use)) { aturWarna("guna"); }
      });
      await Promise.all([awal, muatKerja()]);
      selesai();
      const cari = new URLSearchParams(location.search), kode = cari.get("lot"), nomor = cari.get("permohonan"), buka = cari.get("buka");
      const lot = kode && semuaLot().find((p) => p.code === kode || String(p.id) === kode);
      if (lot) { bukaLot(lot.id, true); } else if (peta) { peta.keKotak(S.batas(K.data.lots.features), { duration: S.kurangGerak() ? 0 : 1500, maxZoom: 14 }); }
      if (nomor) { K.bukaPermohonan(nomor); } else if (buka) { if (PANEL[buka]) { bukaPanel(buka); } else { K.buka(buka); } }
    } catch (galat) { selesai(); S.pesan(galat.message, true, { label: "Muat ulang", jalan: () => location.reload() }); }
    // Perubahan petugas lain langsung tampil (utils.realtime).
    if (window.SimLahanLive) {
      const tunda = (fn) => { let jeda = null; return () => { clearTimeout(jeda); jeda = setTimeout(() => fn(true).catch(() => { /* dicoba lagi pada perubahan berikutnya */ }), 900); }; };
      window.SimLahanLive.watch(K.topik.map, tunda((d) => muatPeta(d).then(async () => { if (terbuka) { const id = terbuka; const segar = await S.api(isiUrl("lot", id), { cache: "no-store" }); if (terbuka === id) { rinci = segar; gambarKartu(); } } })));
      window.SimLahanLive.watch(K.topik.work, tunda(muatKerja));
    }
  };
  return K;
})();
