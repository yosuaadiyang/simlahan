/* Dialog ruang kerja kawasan: rincian permohonan, papan alur antar direktorat,
 * rekap, register perusahaan, impor berkas peta, ubah lot, dan tugas baru.
 * Keadaan bersama (data, hak akses, peta) berasal dari ruang-kerja.js. */
(function () {
  "use strict";
  const S = window.SatuPeta, K = window.RuangKerja;
  const { h, pasang, ikon, $, angka, ha, rp, rpRingkas, tanggal } = S;
  const dialog = $("dialog"), kecil = $("dialog-kecil");
  const gabung = (...bagian) => bagian.filter(Boolean).join(", ");
  let layar = null; // {nama, gambar} dialog besar yang sedang terbuka

  // ------------------------------------------------------------ kerangka

  function buka(el, { judul, isi, kaki, luas, kepala }) {
    el.classList.toggle("luas", Boolean(luas));
    pasang(el, h`<div class="sp-dialog-kepala"><h2 id="${el.id}-judul">${judul}</h2>${kepala}<button type="button" class="sp-ikon-tombol" data-tutup aria-label="Tutup">${ikon("tutup")}</button></div><div class="sp-dialog-isi">${isi}</div>${kaki && h`<div class="sp-dialog-kaki">${kaki}</div>`}`);
    if (!el.open) { el.showModal(); }
    return el;
  }
  [dialog, kecil].forEach((el) => {
    el.addEventListener("click", (kejadian) => { if (kejadian.target.closest("[data-tutup]") || kejadian.target === el) { el.close(); } });
    // Klik di luar kotak menutup dialog; seret pilihan teks dari dalam tidak.
    el.addEventListener("pointerdown", (kejadian) => { el.dataset.luar = String(kejadian.target === el); });
    el.addEventListener("click", (kejadian) => { if (kejadian.target === el && el.dataset.luar !== "true") { kejadian.stopImmediatePropagation(); } }, true);
  });
  dialog.addEventListener("close", () => { layar = null; });
  function gantiIsi(isi) {
    const wadah = dialog.querySelector(".sp-dialog-isi");
    const papan = wadah.querySelector(".rk-papan");
    const posisi = [wadah.scrollTop, papan ? papan.scrollLeft : 0];
    pasang(wadah, isi);
    wadah.scrollTop = posisi[0];
    if (wadah.querySelector(".rk-papan")) { wadah.querySelector(".rk-papan").scrollLeft = posisi[1]; }
  }

  /** Tanya dulu sebelum aksi penting. → false bila batal, selain itu catatan. */
  K.yakin = (judul, teks, tombol, denganCatatan = false) => new Promise((lanjut) => {
    let jawab = false;
    buka(kecil, {
      judul,
      isi: h`<form method="dialog" id="form-yakin" class="sp-isian"><p>${teks}</p>${denganCatatan && h`<label>Catatan (boleh kosong)<textarea name="catatan" maxlength="255" rows="2"></textarea></label>`}</form>`,
      kaki: h`<button type="button" class="sp-tombol" data-tutup>Batal</button><button type="submit" form="form-yakin" class="sp-tombol utama">${tombol}</button>`
    });
    $("form-yakin").addEventListener("submit", (kejadian) => { jawab = denganCatatan ? new FormData(kejadian.target).get("catatan") : ""; });
    kecil.addEventListener("close", () => lanjut(jawab), { once: true });
    const kolom = kecil.querySelector("textarea");
    (kolom || kecil.querySelector("[type=submit]")).focus();
  }).then((nilai) => (nilai === false ? false : nilai || (denganCatatan ? "" : true)));

  async function kirim(url, isi, tombol) {
    if (tombol) { tombol.disabled = true; }
    const badan = isi instanceof FormData ? isi : Object.entries(isi).reduce((f, [k, v]) => { f.set(k, v); return f; }, new FormData());
    try { return await S.api(url, { method: "POST", body: badan }); } finally { if (tombol) { tombol.disabled = false; } }
  }

  // ------------------------------------------------------------ teruskan permohonan

  /** Dialog disposisi. ``tujuan`` = id langkah (hasil seret) atau kosong. */
  function teruskan(nomor, tujuan) {
    const r = K.kerja.requests.find((x) => x.number === nomor);
    if (!r) { return; }
    const kini = K.kerja.steps.find((s) => s.id === r.step_id);
    const berikut = K.kerja.steps.filter((s) => !kini || s.order > kini.order);
    const awal = tujuan || (berikut[0] ? berikut[0].id : "selesai");
    const pilihan = K.kerja.steps.filter((s) => s.id !== r.step_id);
    buka(kecil, {
      judul: `Teruskan ${r.number}`,
      isi: h`<form id="form-terus" class="sp-isian"><p><b>${r.company}</b>, ${r.project}<br><span class="sp-redup">Sekarang di ${gabung(r.step, r.directorate)}</span></p>
        <label>Teruskan ke<select name="langkah">${pilihan.map((s) => h`<option value="${s.id}"${String(s.id) === String(awal) ? h` selected` : ""}>${s.order}. ${s.label} (${s.directorate})</option>`)}<option value="selesai"${awal === "selesai" ? h` selected` : ""}>Alur selesai</option></select></label>
        <p class="sp-info" id="ket-langkah"></p>
        <label>Catatan disposisi<textarea name="catatan" maxlength="500" rows="3" placeholder="Arahan untuk direktorat tujuan"></textarea></label></form>`,
      kaki: h`<button type="button" class="sp-tombol" data-tutup>Batal</button><button type="submit" form="form-terus" class="sp-tombol utama">Teruskan</button>`
    });
    const f = $("form-terus");
    const jelaskan = () => { const s = K.kerja.steps.find((x) => String(x.id) === f.langkah.value); $("ket-langkah").textContent = s ? `${s.action || s.label}${s.days ? `. Tugas dibuat otomatis untuk ${s.directorate}, tenggat ${s.days} hari.` : ""}` : "Permohonan keluar dari papan alur."; };
    f.langkah.addEventListener("change", jelaskan); jelaskan();
    f.catatan.focus();
    f.addEventListener("submit", async (kejadian) => {
      kejadian.preventDefault();
      try {
        const jawab = await kirim(K.isiUrl("forward", nomor), new FormData(f), kecil.querySelector("[type=submit]"));
        kecil.close(); S.pesan(jawab.message);
        await K.muatKerja(true);
        if (layar && layar.nama === "permohonan") { K.bukaPermohonan(nomor); }
      } catch (galat) { S.pesan(galat.message, true); }
    });
  }

  // ------------------------------------------------------------ rincian permohonan

  const baris = (nama, nilai) => (nilai ? h`<dt>${nama}</dt><dd>${nilai}</dd>` : "");
  K.bukaPermohonan = async (nomor) => {
    if (!K.hak.permohonan) { S.pesan("Akun Anda tidak berhak membuka rincian permohonan.", true); return; }
    let d;
    try { d = await S.api(K.isiUrl("request", nomor), { cache: "no-store" }); } catch (galat) { S.pesan(galat.message, true); return; }
    layar = { nama: "permohonan", nomor };
    const lot = d.plot_rows.filter((p) => p.lot_id).map((p) => p.lot_id);
    const riwayat = [...d.route_events, ...d.events].sort((a, b) => b.time.localeCompare(a.time));
    const gambarArea = K.data && K.data.delineations.features.some((f) => f.properties.number === nomor);
    buka(dialog, {
      judul: d.company, luas: false,
      kepala: h`<span class="sp-chip">${d.status_label}</span>`,
      isi: h`<div class="rk-dua">
        <div>
          <h3>${d.project}</h3><p class="sp-redup sp-kecil">${gabung(d.number, `dikirim ${tanggal(d.submitted)}`, d.sector)}</p>
          <div class="sp-kpi" style="margin:14px 0"><div title="${rp(d.value)}"><b>${rpRingkas(d.value)}</b><span>Nilai investasi</span></div><div><b>${ha(d.area_m2)}</b><span>Luas diminta</span></div><div><b>${angka(d.workforce)}</b><span>Tenaga kerja</span></div><div><b>${d.term_years ? `${d.term_years} tahun` : "Belum diisi"}</b><span>Jangka waktu</span></div></div>
          <p class="rk-catatan">${d.activity}</p>
          <h3 class="jeda">Lot yang diminati</h3>
          ${d.plot_rows.length ? h`<ul class="rk-lot">${d.plot_rows.map((p) => h`<li>${p.lot_id ? h`<button type="button" class="sp-tautan" data-lot="${p.lot_id}">${p.code}</button>` : h`<b>${p.code}</b>`}<span class="sp-redup">${gabung(ha(p.area_m2), p.stage || p.status)}</span></li>`)}</ul>` : h`<p class="sp-redup">${d.drawn ? "Investor menggambar sendiri usulan areanya." : "Belum memilih lot."}</p>`}
          ${(lot.length > 0 || gambarArea) && h`<button type="button" class="sp-tombol kecil" data-ke-area>${ikon("bidik")}Lihat di peta</button>`}
          <h3 class="jeda">Kontak</h3><dl class="sp-data">${baris("Nama", d.contact.name)}${d.contact.email && h`<dt>Email</dt><dd><a href="mailto:${d.contact.email}">${d.contact.email}</a>${!d.contact.active && h`<br><small>Akun belum diaktifkan lewat surel</small>`}</dd>`}${d.contact.phone && h`<dt>Telepon</dt><dd><a href="tel:${d.contact.phone.replace(/[^+\d]/g, "")}">${d.contact.phone}</a></dd>`}${baris("Alamat", d.contact.address)}${baris("Penanda tangan", d.signer)}</dl>
          <h3 class="jeda">Rencana</h3><dl class="sp-data">${baris("Skema", d.scheme)}${baris("Asal modal", gabung(d.capital, d.country))}${baris("Target mulai", tanggal(d.target_start))}${baris("Air", d.water ? `${angka(d.water)} m³/hari` : "")}${baris("Listrik", d.power ? `${angka(d.power)} kVA` : "")}${baris("Limbah", d.waste)}${baris("Ditangani", d.assigned)}</dl>
          ${d.files.length > 0 && h`<h3 class="jeda">Berkas</h3><ul class="rk-berkas">${d.files.map((b) => h`<li><a href="${b.url}" target="_blank" rel="noopener">${ikon("berkas")}<span>${b.label}<small>${b.name}</small></span></a></li>`)}</ul>`}
        </div>
        <div>
          <h3>Alur direktorat</h3>
          <ol class="rk-jalan">${d.path.map((s) => h`<li class="${s.current ? "kini" : s.done ? "sudah" : ""}"><b>${s.label}</b><small>${s.directorate}</small></li>`)}</ol>
          ${d.accepted && h`<p class="sp-info" style="--c:var(--sp-baik)">LoI diterima ${gabung(d.accepted_at, d.accepted_by)}.</p>`}
          <h3 class="jeda">Riwayat</h3><ul class="rk-riwayat">${riwayat.map((e) => h`<li><b>${e.step || e.status}</b><small>${gabung(e.at, e.by, e.directorate)}</small>${e.note && h`<small>${e.note}</small>`}</li>`)}</ul>
        </div></div>`,
      kaki: h`<a class="sp-tombol" href="${d.url}">Buka data lengkap</a>${d.can_forward && h`<button type="button" class="sp-tombol${d.can_accept ? "" : " utama"}" data-terus="${d.number}">Teruskan</button>`}${d.can_accept && h`<button type="button" class="sp-tombol utama" data-terima>Terima LoI</button>`}`
    });
    dialog.classList.add("sedang");
    dialog.addEventListener("close", () => dialog.classList.remove("sedang"), { once: true });
    const keArea = dialog.querySelector("[data-ke-area]");
    if (keArea) {
      keArea.addEventListener("click", () => {
        dialog.close();
        if (!K.peta) { return; }
        const fitur = lot.map((id) => K.ada[id]).filter(Boolean);
        if (!fitur.length) { K.peta.tampilkan("delineations", true); fitur.push(...K.data.delineations.features.filter((f) => f.properties.number === nomor)); }
        K.peta.keKotak(S.batas(fitur));
      });
    }
    const terima = dialog.querySelector("[data-terima]");
    if (terima) {
      terima.addEventListener("click", async () => {
        const catatan = await K.yakin(`Terima LoI ${d.company}?`, `${d.plot_rows.length} lot (${d.plots.join(", ")}) dipesan untuk investor ini. Nilai investasi dan tenaga kerja dibagi sebanding luas, dan perusahaan masuk ke register.`, "Terima LoI", true);
        if (catatan === false) { return; }
        try { const jawab = await kirim(K.isiUrl("accept", nomor), { catatan }, terima); S.pesan(jawab.message); await K.muatSemua(); K.bukaPermohonan(nomor); } catch (galat) { S.pesan(galat.message, true); }
      });
    }
  };

  // ------------------------------------------------------------ papan alur

  const saringPapan = { kata: "", direktorat: "" };
  function papan() {
    const cocok = (r) => (!saringPapan.direktorat || String(r.directorate_id) === saringPapan.direktorat) && (!saringPapan.kata || [r.number, r.company, r.project, r.plots.join(" ")].join(" ").toLowerCase().includes(saringPapan.kata.toLowerCase()));
    const lihat = K.kerja.requests.filter(cocok);
    const kolom = K.kerja.steps.filter((s) => !saringPapan.direktorat || String(s.directorate_id) === saringPapan.direktorat);
    const kartuPapan = (r) => h`<article class="rk-kartu${r.status === "diajukan" ? " baru" : ""}" data-nomor="${r.number}"${r.can_forward ? h` draggable="true"` : ""}><button type="button" data-mohon="${r.number}"><span class="rk-kartu-atas"><b>${r.company}</b><span class="sp-kecil ${r.days > 14 ? "rk-telat" : "sp-redup"}">${r.days ? `${r.days} hari` : "hari ini"}</span></span><span>${r.project}</span><span class="sp-redup sp-kecil">${gabung(r.number, ha(r.area_m2))}</span></button>${r.can_forward && h`<button type="button" class="sp-tombol kecil" data-terus="${r.number}">Teruskan</button>`}</article>`;
    const selesai = lihat.filter((r) => !r.step_id);
    return h`<div class="rk-papan">${kolom.map((s) => { const isi = lihat.filter((r) => r.step_id === s.id); return h`<section class="rk-kolom" data-kolom="${s.id}" aria-label="${s.label}"><header><b>${s.order}. ${s.label}</b><span class="sp-lencana" data-n="${isi.length}">${isi.length}</span><small>${s.directorate}</small></header>${isi.map(kartuPapan)}${!isi.length && h`<p class="kosong">Kosong</p>`}</section>`; })}
      <section class="rk-kolom" data-kolom="selesai" aria-label="Alur selesai"><header><b>Alur selesai</b><span class="sp-lencana" data-n="${selesai.length}">${selesai.length}</span><small>Menunggu penawaran akhir</small></header>${selesai.map(kartuPapan)}${!selesai.length && h`<p class="kosong">Kosong</p>`}</section></div>`;
  }
  function bukaPapan() {
    layar = { nama: "papan", gambar: () => gantiIsi(papan()) };
    buka(dialog, {
      judul: "Papan alur permohonan", luas: true,
      kepala: h`<div class="rk-alat-dialog"><input class="sp-kolom" type="search" id="papan-cari" placeholder="Cari permohonan" aria-label="Cari permohonan" value="${saringPapan.kata}"><select class="sp-kolom" id="papan-direktorat" aria-label="Direktorat"><option value="">Semua direktorat</option>${K.kerja.directorates.map((d) => h`<option value="${d.id}"${String(d.id) === saringPapan.direktorat ? h` selected` : ""}>${d.label}</option>`)}</select></div>`,
      isi: papan(),
      kaki: h`<p class="sp-redup sp-kecil rentang">Seret kartu ke kolom tujuan, atau tekan Teruskan. Catatan disposisi diminta sebelum tersimpan.</p>`
    });
    $("papan-cari").addEventListener("input", (kejadian) => { saringPapan.kata = kejadian.target.value; gantiIsi(papan()); });
    $("papan-direktorat").addEventListener("change", (kejadian) => { saringPapan.direktorat = kejadian.target.value; gantiIsi(papan()); });
  }
  let diseret = null;
  dialog.addEventListener("dragstart", (kejadian) => {
    const kartu = kejadian.target.closest("[draggable=true]");
    if (!kartu) { return; }
    diseret = kartu.dataset.nomor; kartu.classList.add("diseret");
    kejadian.dataTransfer.effectAllowed = "move"; kejadian.dataTransfer.setData("text/plain", diseret);
  });
  dialog.addEventListener("dragend", () => { diseret = null; dialog.querySelectorAll(".diseret, .tujuan").forEach((el) => el.classList.remove("diseret", "tujuan")); });
  dialog.addEventListener("dragover", (kejadian) => {
    const kolom = diseret && kejadian.target.closest("[data-kolom]");
    dialog.querySelectorAll(".tujuan").forEach((el) => { if (el !== kolom) { el.classList.remove("tujuan"); } });
    if (kolom) { kejadian.preventDefault(); kolom.classList.add("tujuan"); }
  });
  dialog.addEventListener("drop", (kejadian) => {
    const kolom = diseret && kejadian.target.closest("[data-kolom]");
    if (!kolom) { return; }
    kejadian.preventDefault();
    const nomor = diseret, r = K.kerja.requests.find((x) => x.number === nomor), tujuan = kolom.dataset.kolom;
    if (r && String(r.step_id || "selesai") !== tujuan) { teruskan(nomor, tujuan === "selesai" ? "selesai" : Number(tujuan)); }
  });
  document.addEventListener("click", (kejadian) => {
    const t = kejadian.target.closest("[data-terus]");
    if (t) { teruskan(t.dataset.terus); }
  });

  // ------------------------------------------------------------ rekap

  let rekapData = null;
  const kolomRekap = [["Lot", (r) => angka(r.lots)], ["Luas", (r) => ha(r.area_m2)], ["LoI", (r) => angka(r.loi)], ["Investor", (r) => angka(r.investors)], ["Perlu HPL", (r) => ha(r.forest_hpl_m2)], ["HPL terbit", (r) => angka(r.hpl_done)], ["PL terbit", (r) => angka(r.pl_done)], ["Dikuasai", (r) => ha(r.cc_m2)], ["Investasi", (r) => rpRingkas(r.investment)], ["Tenaga kerja", (r) => angka(r.workforce)]];
  const tabelRekap = (judul, daftar, total) => (daftar.length ? h`<h3 class="jeda">${judul}</h3><div class="sp-gulir"><table class="sp-tabel"><thead><tr><th>${judul.replace("Per ", "").replace(/^./, (c) => c.toUpperCase())}</th>${kolomRekap.map(([n]) => h`<th class="kanan">${n}</th>`)}</tr></thead><tbody>${daftar.map((r) => h`<tr><th>${r.label}${r.region && h`<br><small class="sp-redup">${r.region}</small>`}</th>${kolomRekap.map(([, fn]) => h`<td class="kanan">${fn(r)}</td>`)}</tr>`)}</tbody>${total && h`<tfoot><tr><th>Total</th>${kolomRekap.map(([, fn]) => h`<td class="kanan">${fn(total)}</td>`)}</tr></tfoot>`}</table></div>` : "");
  function isiRekap(d) {
    const t = d.total, luas = d.stage_groups.reduce((n, g) => n + g.area_m2, 0);
    const hutan = d.forest.reduce((n, g) => n + g.area_m2, 0);
    return h`<div class="rk-kpi">${[["Lot", angka(t.lots)], ["Luas", ha(t.area_m2)], ["LoI", angka(t.loi)], ["Investor", angka(t.investors)], ["Investasi", rpRingkas(t.investment)], ["Tenaga kerja", angka(t.workforce)], ["Lahan dikuasai", ha(t.cc_m2)], ["Perlu HPL", ha(t.forest_hpl_m2)]].map(([n, v]) => h`<div><b>${v}</b><span>${n}</span></div>`)}</div>
      <h3 class="jeda">Tahap kerja sama</h3><div class="sp-tumpuk tebal" aria-hidden="true">${d.stage_groups.map((g) => h`<span style="--c:${g.color};flex:${Math.max(g.area_m2, luas / 200)}"></span>`)}</div>
      <ul class="rk-legenda kolom">${d.stage_groups.map((g) => h`<li><i class="sp-titik" style="--c:${g.color}"></i>${g.label}<b>${g.lots} lot, ${ha(g.area_m2)}</b></li>`)}</ul>
      ${tabelRekap("Per wilayah", d.regions, d.regions.length > 1 ? t : null)}${tabelRekap("Per zona", d.zones)}
      ${d.forest.length > 0 && h`<h3 class="jeda">Kawasan hutan di dalam lot</h3><div class="sp-ruang-bar lebar">${d.forest.map((g) => h`<div><span>${g.label}</span><i style="--p:${hutan ? (g.area_m2 * 100) / hutan : 0}%"></i><b>${ha(g.area_m2)}</b></div>`)}</div>`}`;
  }
  async function bukaRekap(wilayah = "") {
    try { rekapData = await S.api(`${K.url.recap}${wilayah ? `?wilayah=${wilayah}` : ""}`, { cache: "no-store" }); } catch (galat) { S.pesan(galat.message, true); return; }
    layar = { nama: "rekap", gambar: null };
    buka(dialog, {
      judul: "Rekap status kawasan", luas: true,
      kepala: rekapData.region_choices.length > 0 && h`<div class="rk-alat-dialog"><select class="sp-kolom" id="rekap-wilayah" aria-label="Wilayah"><option value="">Semua wilayah</option>${rekapData.region_choices.map((r) => h`<option value="${r.id}"${String(r.id) === rekapData.region ? h` selected` : ""}>${r.name}</option>`)}</select></div>`,
      isi: isiRekap(rekapData),
      kaki: h`<button type="button" class="sp-tombol" id="rekap-csv">${ikon("unduh")}Unduh CSV</button><a class="sp-tombol utama" href="${rekapData.print_url}" target="_blank" rel="noopener">${ikon("cetak")}Cetak laporan</a>`
    });
    const w = $("rekap-wilayah");
    if (w) { w.addEventListener("change", () => bukaRekap(w.value)); }
    $("rekap-csv").addEventListener("click", () => {
      const kolom = ["label", "region", "lots", "area_m2", "loi", "investors", "forest_hpl_m2", "hpl_done", "pl_done", "cc_m2", "investment", "workforce"];
      const nama = ["Nama", "Wilayah", "Lot", "Luas m2", "LoI", "Investor", "Perlu HPL m2", "HPL terbit", "PL terbit", "Dikuasai m2", "Investasi Rp", "Tenaga kerja"];
      // Awalan rumus dinetralkan agar aman dibuka di aplikasi lembar kerja.
      const sel = (v) => { const t = String(v === undefined ? "" : v); return `"${(/^[=+\-@\t\r]/.test(t) && Number.isNaN(Number(t)) ? `'${t}` : t).replace(/"/g, '""')}"`; };
      const isi = [["Jenis", ...nama], ...rekapData.regions.map((r) => ["Wilayah", ...kolom.map((k) => r[k])]), ...rekapData.zones.map((r) => ["Zona", ...kolom.map((k) => r[k])]), ["Total", ...kolom.map((k) => rekapData.total[k])]];
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([`\ufeff${isi.map((r) => r.map(sel).join(";")).join("\r\n")}`], { type: "text/csv;charset=utf-8" }));
      a.download = "rekap-kawasan.csv"; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 5000);
    });
  }

  // ------------------------------------------------------------ register perusahaan

  let cariRegister = "";
  function isiRegister(sorot) {
    const lihat = K.kerja.registers.filter((r) => !cariRegister || [r.name, r.activity, r.note, r.lots.map((l) => l.code).join(" ")].join(" ").toLowerCase().includes(cariRegister.toLowerCase()));
    return h`<div class="rk-kpi">${K.kerja.register_statuses.map((s) => { const isi = K.kerja.registers.filter((r) => r.status === s.key); return h`<div style="--c:${s.color}"><b>${ha(isi.reduce((n, r) => n + r.area_m2, 0))}</b><span>${s.label}, ${isi.length} perusahaan</span></div>`; })}</div>
      <div class="sp-gulir"><table class="sp-tabel rk-register"><thead><tr><th>Perusahaan</th><th>Lot</th><th class="kanan">Luas</th><th>Status</th><th>Catatan</th></tr></thead><tbody>${lihat.map((r) => h`<tr data-register="${r.id}"${r.id === sorot ? h` class="sorot"` : ""}><th>${r.name}${r.activity && h`<br><small class="sp-redup">${r.activity}</small>`}${r.request && h`<br><button type="button" class="sp-tautan sp-kecil" data-mohon="${r.request}">${r.request}</button>`}</th>
        <td>${r.lots.length ? r.lots.map((l) => h`<button type="button" class="sp-tautan sp-kecil" data-lot="${l.id}" title="${ha(l.area_m2)}">${l.code}</button> `) : r.drawn ? h`<span class="sp-redup">Area digambar</span>` : h`<span class="sp-redup">Belum ada</span>`}</td><td class="kanan">${ha(r.area_m2)}</td>
        ${K.hak.register ? h`<td><select class="sp-kolom kecil" name="status" aria-label="Status ${r.name}">${K.kerja.register_statuses.map((s) => h`<option value="${s.key}"${s.key === r.status ? h` selected` : ""}>${s.label}</option>`)}</select></td><td><span class="rk-sel"><input class="sp-kolom kecil" name="catatan" maxlength="500" value="${r.note}" aria-label="Catatan ${r.name}"><button type="button" class="sp-tombol kecil" data-simpan-register="${r.id}">Simpan</button></span></td>` : h`<td><span class="sp-chip" style="--c:${r.color}">${r.status_label}</span></td><td>${r.note}</td>`}</tr>`)}${!lihat.length && h`<tr><td colspan="5" class="sp-redup">${K.kerja.registers.length ? "Tidak ada perusahaan yang cocok." : "Belum ada perusahaan terdaftar. Perusahaan tercatat otomatis saat LoI diterima."}</td></tr>`}</tbody></table></div>`;
  }
  function bukaRegister(sorot) {
    layar = { nama: "register", gambar: () => { if (!dialog.querySelector(".rk-register :focus")) { gantiIsi(isiRegister(sorot)); } } };
    buka(dialog, {
      judul: "Register perusahaan", luas: true,
      kepala: h`<div class="rk-alat-dialog"><input class="sp-kolom" type="search" id="register-cari" placeholder="Cari perusahaan atau lot" aria-label="Cari perusahaan atau lot" value="${cariRegister}"></div>`,
      isi: isiRegister(sorot),
      kaki: h`${K.hak.register_baru && h`<a class="sp-tombol" href="${K.url.register_add}">${ikon("besar")}Tambah perusahaan</a>`}<a class="sp-tombol utama" href="${K.url.registers_print}" target="_blank" rel="noopener">${ikon("cetak")}Cetak register</a>`
    });
    $("register-cari").addEventListener("input", (kejadian) => { cariRegister = kejadian.target.value; gantiIsi(isiRegister()); });
    const el = dialog.querySelector(".sorot");
    if (el) { el.scrollIntoView({ block: "center" }); }
  }
  dialog.addEventListener("click", async (kejadian) => {
    const t = kejadian.target.closest("[data-simpan-register]");
    if (!t) { return; }
    const tr = t.closest("tr");
    try {
      const jawab = await kirim(K.url.registers, { id: t.dataset.simpanRegister, status: tr.querySelector("[name=status]").value, catatan: tr.querySelector("[name=catatan]").value }, t);
      t.blur(); S.pesan(jawab.message); await K.muatKerja(true);
    } catch (galat) { S.pesan(galat.message, true); }
  });

  // ------------------------------------------------------------ formulir server (ubah lot, tugas baru)

  async function formulir({ url, judul, tombol, luas, sukses }) {
    let awal;
    try { awal = await S.api(url, { cache: "no-store" }); } catch (galat) { S.pesan(galat.message, true); return; }
    layar = { nama: "formulir" };
    const pasangForm = (html) => { pasang($("form-server"), ""); $("form-server").innerHTML = html; };
    buka(dialog, { judul, luas: false, isi: h`<form id="form-server" novalidate></form>`, kaki: h`<button type="button" class="sp-tombol" data-tutup>Batal</button><button type="submit" form="form-server" class="sp-tombol utama">${tombol}</button>` });
    pasangForm(awal.html);
    const pertama = dialog.querySelector("#form-server input, #form-server select");
    if (pertama) { pertama.focus(); }
    $("form-server").addEventListener("submit", async (kejadian) => {
      kejadian.preventDefault();
      const kirimkan = dialog.querySelector(".sp-dialog-kaki [type=submit]");
      kirimkan.disabled = true;
      try {
        // Kesalahan isian datang bersama formulir yang sudah ditandai.
        const jawaban = await fetch(url, { method: "POST", credentials: "same-origin", body: new FormData(kejadian.target), headers: { Accept: "application/json", "X-CSRFToken": S.csrf() } });
        const badan = await jawaban.json().catch(() => ({}));
        if (!jawaban.ok) { if (badan.html) { pasangForm(badan.html); } throw new Error(badan.error || `Gagal menyimpan (${jawaban.status}).`); }
        dialog.close();
        await sukses(badan);
      } catch (galat) { S.pesan(galat.message, true); }
      kirimkan.disabled = false;
    });
  }
  K.ubahLot = (id) => formulir({ url: K.isiUrl("lot_edit", id), judul: `Ubah lot ${K.ada[id].properties.code}`, tombol: "Simpan lot", sukses: async (segar) => { K.perbaruiLot(segar); S.pesan("Data lot disimpan."); await K.muatPeta(true); K.perbaruiLot(segar); } });
  const bukaTugas = () => formulir({ url: K.url.task_new, judul: "Tugas baru", tombol: "Tambah tugas", sukses: async (jawab) => { S.pesan(jawab.message); await K.muatKerja(true); } });

  // ------------------------------------------------------------ impor

  const TUJUAN = [["lapisan", "Lapisan", "Batas administrasi, kawasan hutan, jalan, atau data lain sebagai lapisan peta.", "impor_lapisan"], ["lot", "Lot", "Bidang lot. Kode berpola wilayah.zona.lot (misalnya KR 1.5.9) sekaligus mengisi wilayah dan zonanya.", "impor_lot"], ["batas", "Wilayah atau zona", "Batas resmi wilayah atau zona. Lot di dalamnya ikut dikelompokkan.", "impor_batas"]];
  let berkas = null;
  function bukaImpor(tujuan) {
    const boleh = TUJUAN.filter(([, , , hak]) => K.hak[hak]);
    if (!boleh.length) { S.pesan("Akun Anda tidak berhak mengimpor.", true); return; }
    let aktif = boleh.some(([k]) => k === tujuan) ? tujuan : boleh[0][0];
    berkas = null;
    layar = { nama: "impor" };
    buka(dialog, {
      judul: "Impor berkas peta",
      isi: h`<form id="form-impor" class="sp-isian">
        ${boleh.length > 1 && h`<div class="sp-ruas" role="group" aria-label="Impor sebagai">${boleh.map(([k, n]) => h`<button type="button" data-tujuan="${k}">${n}</button>`)}</div>`}
        <p class="sp-redup" id="ket-tujuan"></p>
        <label class="rk-letak" id="letak">${ikon("unggah")}<b id="nama-berkas">Letakkan berkas di sini atau klik untuk memilih</b><small>KMZ, KML, GeoJSON, atau SHP dalam ZIP, maksimal 50 MB</small><input type="file" name="berkas" accept=".kmz,.kml,.geojson,.json,.zip" class="sp-hanya-baca"></label>
        <div id="opsi-impor" class="sp-isian dua"></div><div id="hasil-impor"></div></form>`,
      kaki: h`<button type="button" class="sp-tombol" data-tutup>Batal</button><button type="button" class="sp-tombol" id="periksa-impor">Periksa dulu</button><button type="submit" form="form-impor" class="sp-tombol utama" id="simpan-impor">Impor</button>`
    });
    const f = $("form-impor"), letak = $("letak"), simpan = $("simpan-impor"), periksa = $("periksa-impor");
    const atur = () => {
      dialog.querySelectorAll("[data-tujuan]").forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.tujuan === aktif)));
      $("ket-tujuan").textContent = TUJUAN.find(([k]) => k === aktif)[2];
      pasang($("opsi-impor"), aktif === "lapisan" ? h`<label class="penuh">Nama lapisan<input name="name" maxlength="255" placeholder="Kosongkan untuk memakai nama berkas"></label><label>Jenis<select name="kind">${K.jenis.map(([v, n]) => h`<option value="${v}"${v === K.jenis[K.jenis.length - 1][0] ? h` selected` : ""}>${n}</option>`)}</select></label><label>Warna<input type="color" name="color" value="#f5b700"></label>`
        : aktif === "lot" ? h`<label>Awalan kode<input name="awalan" maxlength="8" value="KR-"><small>Dipakai bila berkas hanya berisi nomor</small></label>`
          : h`<label>Jenis batas<select name="jenis_batas"><option value="zona">Zona</option><option value="wilayah">Wilayah</option></select></label>`);
      pasang($("hasil-impor"), "");
      periksa.hidden = aktif === "lapisan";
      simpan.disabled = !berkas; periksa.disabled = !berkas;
    };
    const terima = (b) => { berkas = b || null; $("nama-berkas").textContent = berkas ? `${berkas.name} (${angka(berkas.size / 1048576, 2)} MB)` : "Letakkan berkas di sini atau klik untuk memilih"; pasang($("hasil-impor"), ""); simpan.disabled = !berkas; periksa.disabled = !berkas; };
    dialog.querySelectorAll("[data-tujuan]").forEach((t) => t.addEventListener("click", () => { aktif = t.dataset.tujuan; atur(); }));
    f.berkas.addEventListener("change", () => terima(f.berkas.files[0]));
    letak.addEventListener("dragover", (kejadian) => { kejadian.preventDefault(); letak.classList.add("tujuan"); });
    letak.addEventListener("dragleave", () => letak.classList.remove("tujuan"));
    letak.addEventListener("drop", (kejadian) => { kejadian.preventDefault(); letak.classList.remove("tujuan"); if (kejadian.dataTransfer.files[0]) { terima(kejadian.dataTransfer.files[0]); } });
    const isian = (coba) => { const d = new FormData(f); d.set("berkas", berkas, berkas.name); d.set("tujuan", aktif); if (coba) { d.set("coba", "1"); } return d; };
    periksa.addEventListener("click", async () => {
      periksa.textContent = "Memeriksa…";
      try {
        const { preview: p } = await kirim(K.url.import, isian(true), periksa);
        pasang($("hasil-impor"), h`<p><b>${angka(p.items.length)} bidang terbaca:</b> ${angka(p.created)} baru, ${angka(p.updated)} memperbarui yang sudah ada.</p><div class="sp-gulir rk-periksa"><table class="sp-tabel"><thead><tr><th>Kode</th><th>Nama</th><th>Wilayah dan zona</th><th class="kanan">Luas</th><th>Tindakan</th></tr></thead><tbody>${p.items.slice(0, 300).map((x) => h`<tr><th>${x.code}</th><td>${x.name}</td><td>${x.area || h`<span class="sp-redup">Menurut letak</span>`}</td><td class="kanan">${ha(x.area_m2)}</td><td>${x.action === "baru" ? "Baru" : x.existing && x.existing !== x.code ? `Perbarui ${x.existing}` : "Perbarui"}</td></tr>`)}</tbody></table></div>${p.items.length > 300 && h`<p class="sp-redup sp-kecil">300 baris pertama ditampilkan.</p>`}`);
      } catch (galat) { S.pesan(galat.message, true); }
      periksa.textContent = "Periksa dulu";
    });
    f.addEventListener("submit", async (kejadian) => {
      kejadian.preventDefault();
      if (!berkas) { return; }
      simpan.textContent = "Mengimpor…";
      try {
        const jawab = await kirim(K.url.import, isian(false), simpan);
        dialog.close(); S.pesan(jawab.message);
        await K.muatPeta(true);
        K.bukaPanel(jawab.overlay ? "lapisan" : "kawasan");
        if (jawab.overlay) { const kotak = document.querySelector(`[data-lapis="ref-${jawab.overlay.id}"]`); if (kotak && !kotak.checked) { kotak.click(); } } else if (K.peta) { K.peta.keKotak(S.batas(K.data.lots.features)); }
      } catch (galat) { S.pesan(galat.message, true); }
      simpan.textContent = "Impor";
    });
    atur();
  }

  // ------------------------------------------------------------ pembuka

  const BUKA = { papan: bukaPapan, rekap: () => bukaRekap(), register: bukaRegister, impor: bukaImpor, tugas: bukaTugas };
  K.buka = (nama, nilai) => {
    if (!BUKA[nama]) { return; }
    if (!K.kerja || !K.data) { S.pesan("Data masih dimuat, coba lagi sebentar.", true); return; }
    BUKA[nama](nilai);
  };
  document.addEventListener("click", (kejadian) => { const t = kejadian.target.closest("[data-buka]"); if (t) { K.buka(t.dataset.buka); } });
  K.pendengar.push(() => { if (layar && layar.gambar && dialog.open) { layar.gambar(); } });
  K.mulai();
})();
