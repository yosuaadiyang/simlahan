/* Formulir LoI bertahap: pindah langkah, ringkasan lahan, periksa isian,
   dan draf otomatis di tab ini. Tanpa JavaScript semua langkah tampil. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const DRAF = "simlahan-loi";
  const simpanan = {
    baca() { try { return JSON.parse(sessionStorage.getItem(DRAF)) || null; } catch { return null; } },
    tulis(nilai) { try { sessionStorage.setItem(DRAF, JSON.stringify(nilai)); return true; } catch { return false; } },
    hapus() { try { sessionStorage.removeItem(DRAF); } catch { /* penyimpanan dimatikan */ } },
  };

  /* ------------------------------------------------------------ bukti kirim */
  const bukti = $("loi-bukti");
  if (bukti) {
    simpanan.hapus();
    // Muat ulang tidak mengirim formulir dua kali: alamatnya jadi halaman lacak.
    history.replaceState(null, "", bukti.dataset.lacak);
    $("bukti-cetak").addEventListener("click", () => window.print());
    const salin = $("bukti-salin");
    const teksAwal = salin.textContent;
    salin.addEventListener("click", async () => {
      const teks = `Nomor: ${$("bukti-nomor").textContent}\nPIN: ${$("bukti-pin").textContent}`;
      try {
        await navigator.clipboard.writeText(teks);
        salin.textContent = "Tersalin";
      } catch {
        // Tanpa izin papan klip (mis. bukan HTTPS): sorot agar bisa disalin manual.
        getSelection().selectAllChildren(bukti.querySelector(".loi-kunci"));
        salin.textContent = "Tekan Ctrl+C untuk menyalin";
      }
      setTimeout(() => { salin.textContent = teksAwal; }, 2500);
    });
    return;
  }

  const form = $("loi");
  if (!form) return;

  const angka = (nilai, digit = 0) => Number(nilai).toLocaleString("id-ID", { maximumFractionDigits: digit });
  const langkah = [...form.querySelectorAll(".form-section")];
  const tautan = [...form.querySelectorAll(".loi-langkah a")];
  const lanjut = $("loi-lanjut"), kembali = $("loi-kembali"), kirim = $("loi-kirim");
  const lahan = () => [...form.querySelectorAll('input[name="plots"]:checked')];
  const gambar = form.elements.requested_area_geojson;
  const luas = form.elements.requested_area_m2;
  let kini = 0;

  /* ------------------------------------------------------------ ringkasan */
  const ringkas = (nama, isi) => { form.querySelector(`[data-r="${nama}"]`).textContent = isi; };
  const segarkanRingkasan = () => {
    const pilihan = lahan();
    const total = pilihan.reduce((n, el) => n + Number(el.dataset.luas), 0) || Number(luas.value) || (gambar.value && Number(gambar.dataset.luas)) || 0;
    const ipl = pilihan.reduce((n, el) => n + Number(el.dataset.luas) * Number(el.dataset.tarif), 0);
    ringkas("lahan", pilihan.map((el) => el.dataset.code).join(", ") || (gambar.value ? "Usulan di peta" : "Belum ada"));
    ringkas("luas", total ? `${angka(total / 10000, 2)} ha` : "–");
    ringkas("ipl", ipl > 0 ? `Rp${angka(ipl)}` : "–");
  };

  /* ------------------------------------------------------------ periksa */
  const wadah = (el) => el.closest(".field") || el.parentElement;
  const hapusPesan = (el) => {
    el.removeAttribute("aria-invalid");
    wadah(el).querySelector(".loi-pesan")?.remove();
  };
  const beriPesan = (el, teks) => {
    hapusPesan(el);
    el.setAttribute("aria-invalid", "true");
    const pesan = document.createElement("span");
    pesan.className = "loi-pesan";
    pesan.textContent = teks;
    wadah(el).append(pesan);
  };
  const isian = (bagian) => [...bagian.querySelectorAll("input, select, textarea")]
    .filter((el) => el.type !== "hidden" && el.type !== "search" && !el.closest("[hidden]"));

  const galatLangkah = (nomor) => {
    const bagian = langkah[nomor];
    let pertama = null;
    const tandai = (el, teks) => { beriPesan(el, teks); pertama ||= el; };
    const sudah = new Set();
    isian(bagian).forEach((el) => {
      if (el.type === "radio") {
        if (sudah.has(el.name)) return;
        sudah.add(el.name);
      }
      hapusPesan(el);
      if (el.checkValidity()) return;
      if (el.validity.valueMissing) tandai(el, el.type === "checkbox" ? "Centang pernyataan ini untuk melanjutkan." : el.type === "radio" || el.tagName === "SELECT" ? "Pilih salah satu." : "Bagian ini perlu diisi.");
      else if (el.validity.typeMismatch && el.type === "email") tandai(el, "Tulis alamat surel lengkap, misalnya nama@perusahaan.co.id.");
      else if (el.validity.typeMismatch) tandai(el, "Tulis alamat lengkap yang diawali https://.");
      else tandai(el, el.validationMessage);
    });
    if (nomor === 0 && !lahan().length && !gambar.value && !Number(luas.value) && !form.elements.area_file?.files.length) {
      tandai(luas, "Pilih lahan, gambar lokasi di peta, atau isi luas yang dibutuhkan.");
    }
    const jenis = form.elements["akun-applicant_type"], nib = form.elements["akun-nib"];
    if (jenis && bagian.contains(jenis)) {
      if (jenis.value === "badan_usaha" && !nib.value.trim()) tandai(nib, "NIB wajib diisi untuk badan usaha.");
      const s1 = form.elements["akun-password1"], s2 = form.elements["akun-password2"];
      if (s1.value && s1.value.length < 10) tandai(s1, "Kata sandi minimal 10 karakter.");
      if (s1.value && s2.value && s1.value !== s2.value) tandai(s2, "Kata sandi tidak sama.");
    }
    const asal = form.elements.capital_origin, negara = form.elements.origin_country;
    if (bagian.contains(asal) && asal.value === "pma" && !negara.value.trim()) tandai(negara, "Isi negara asal untuk PMA.");
    return pertama;
  };

  /* ------------------------------------------------------------ langkah */
  const teksIsian = (el) => {
    if (el.tagName === "SELECT") return el.value ? el.selectedOptions[0].textContent.trim() : "";
    if (el.type === "file") return [...el.files].map((f) => f.name).join(", ");
    if (el.type === "number" && el.value) return angka(el.value, 2);
    if (el.type === "date" && el.value) return new Date(`${el.value}T00:00`).toLocaleDateString("id-ID", { dateStyle: "long" });
    return el.value.trim();
  };
  const susunPeriksa = () => {
    const daftar = $("loi-periksa");
    const baris = [];
    const tambah = (nama, isi, nomor, wajib) => {
      if (!isi && !wajib) return;
      const dt = document.createElement("dt"), dd = document.createElement("dd"), ubah = document.createElement("a");
      dt.textContent = nama;
      dd.textContent = isi || "Belum diisi";
      dd.classList.toggle("kosong", !isi);
      ubah.href = `#langkah-${nomor + 1}`;
      ubah.textContent = "Ubah";
      dd.append(ubah);
      baris.push(dt, dd);
    };
    tambah("Lokasi", [form.querySelector('[data-r="lahan"]').textContent, form.querySelector('[data-r="luas"]').textContent].filter((t) => t !== "–").join(", "), 0, true);
    const skema = form.querySelector('input[name="scheme"]:checked');
    tambah("Skema", skema ? skema.closest("label").textContent.trim() : "", 1, true);
    const rupiah = (nama) => (form.elements[nama].value ? `Rp${teksIsian(form.elements[nama])}` : "");
    [["Sektor", "sector", 1, true], ["Proyek", "project_name", 1, true], ["Kegiatan", "activity", 1, true]].forEach(([nama, kunci, nomor, wajib]) => tambah(nama, teksIsian(form.elements[kunci]), nomor, wajib));
    tambah("Nilai investasi", rupiah("investment_value"), 1, true);
    tambah("Tenaga kerja", form.elements.workforce.value ? `${teksIsian(form.elements.workforce)} orang` : "", 1, false);
    [["Perusahaan", "akun-name", 2], ["Penanggung jawab", "akun-pic_name", 2], ["Surel", "akun-email", 2]].forEach(([nama, kunci, nomor]) => { if (form.elements[kunci]) tambah(nama, teksIsian(form.elements[kunci]), nomor, true); });
    tambah("Penandatangan", [teksIsian(form.elements.signer_name), teksIsian(form.elements.signer_position)].filter(Boolean).join(", "), 3, false);
    const perluSurat = lahan().some((el) => "lot" in el.dataset);
    tambah("Surat LoI", teksIsian(form.elements.signed_loi), 3, perluSurat);
    tambah("Peta area", teksIsian(form.elements.area_map), 3, perluSurat);
    tambah("Lampiran lain", teksIsian(form.elements.attachment), 3, false);
    daftar.replaceChildren(...baris);
  };

  const buka = (nomor, { fokus = true } = {}) => {
    kini = Math.max(0, Math.min(langkah.length - 1, nomor));
    form.dataset.langkah = String(kini + 1);
    langkah.forEach((el, i) => el.classList.toggle("kini", i === kini));
    tautan.forEach((a, i) => {
      if (i === kini) a.setAttribute("aria-current", "step"); else a.removeAttribute("aria-current");
      a.parentElement.classList.toggle("lewat", i < kini);
    });
    namaKini.textContent = `Langkah ${kini + 1} dari ${langkah.length}: ${tautan[kini].textContent}`;
    kembali.hidden = kini === 0;
    lanjut.hidden = kini === langkah.length - 1;
    kirim.hidden = kini !== langkah.length - 1;
    if (kini === langkah.length - 1) susunPeriksa();
    if (fokus) {
      langkah[kini].focus({ preventScroll: true });
      const atas = form.getBoundingClientRect().top + scrollY - 90;
      if (scrollY > atas) scrollTo({ top: atas });
    }
  };
  const maju = (tujuan) => {
    // Lompat ke depan hanya sampai langkah pertama yang isiannya belum lengkap.
    for (let i = kini; i < tujuan; i += 1) {
      const el = galatLangkah(i);
      langkah[i] && tautan[i].parentElement.classList.toggle("galat", Boolean(el));
      if (el) { buka(i, { fokus: false }); el.focus(); return; }
    }
    buka(tujuan);
  };

  const namaKini = document.createElement("li");
  namaKini.className = "nama-kini";
  namaKini.setAttribute("aria-hidden", "true");
  $("loi-langkah").append(namaKini);

  form.classList.add("bertahap");
  lanjut.addEventListener("click", () => maju(kini + 1));
  kembali.addEventListener("click", () => buka(kini - 1));
  form.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="#langkah-"]');
    if (!a) return;
    e.preventDefault();
    const nomor = Number(a.hash.slice(9)) - 1;
    if (nomor > kini) maju(nomor); else buka(nomor);
  });
  // Enter di isian = lanjut, bukan langsung mengirim.
  form.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || e.target.tagName !== "INPUT" || e.target.type === "submit") return;
    e.preventDefault();
    if (e.target.type !== "search" && kini < langkah.length - 1) maju(kini + 1);
  });

  /* ------------------------------------------------------------ draf di tab ini */
  // Kata sandi, data akun, dan berkas tidak pernah disimpan.
  const bolehSimpan = (el) => el.name && !el.name.startsWith("akun-") && !["file", "password", "hidden", "search"].includes(el.type) && el.name !== "agree";
  const catat = () => {
    const nilai = {};
    [...form.elements].filter(bolehSimpan).forEach((el) => {
      if (el.type === "checkbox" || el.type === "radio") { if (el.checked) (nilai[el.name] ||= []).push(el.value); }
      else if (el.value) nilai[el.name] = [el.value];
    });
    if (gambar.value) nilai.requested_area_geojson = [gambar.value];
    if (simpanan.tulis(nilai)) $("loi-draf").textContent = "Isian tersimpan sementara di tab ini.";
  };
  const adaGalat = Boolean($("loi-galat"));
  const draf = !adaGalat && simpanan.baca();
  if (draf) {
    const pilihanAwal = lahan().length > 0;
    [...form.elements].filter(bolehSimpan).forEach((el) => {
      const nilai = draf[el.name];
      if (!nilai || (el.name === "plots" && pilihanAwal)) return;
      if (el.type === "checkbox" || el.type === "radio") el.checked = nilai.includes(el.value);
      else if (!el.value || el.tagName === "SELECT") {
        if (el.tagName !== "SELECT" || [...el.options].some((o) => o.value === nilai[0])) el.value = nilai[0];
      }
    });
    if (!gambar.value && draf.requested_area_geojson && !pilihanAwal) gambar.value = draf.requested_area_geojson[0];
    form.elements.capital_origin.dispatchEvent(new Event("change", { bubbles: true }));
  }

  let jeda = 0;
  const berubah = (e) => {
    if (e?.target?.name) hapusPesan(e.target);
    segarkanRingkasan();
    clearTimeout(jeda);
    jeda = setTimeout(catat, 400);
  };
  form.addEventListener("input", berubah);
  form.addEventListener("change", berubah);
  // Gambar di peta mengisi input tersembunyi tanpa memicu event.
  form.querySelectorAll("[data-draw]").forEach((b) => b.addEventListener("click", () => setTimeout(berubah)));
  addEventListener("load", segarkanRingkasan);

  // Penandatangan mengikuti penanggung jawab sampai diubah sendiri.
  [["akun-pic_name", "signer_name"], ["akun-pic_position", "signer_position"]].forEach(([dari, ke]) => {
    const sumber = form.elements[dari], tujuan = form.elements[ke];
    if (!sumber || !tujuan) return;
    let ikut = !tujuan.value;
    tujuan.addEventListener("input", () => { ikut = !tujuan.value; });
    sumber.addEventListener("input", () => { if (ikut) tujuan.value = sumber.value; });
  });

  form.addEventListener("submit", (e) => {
    // Unduh draf surat/peta memakai formulir yang sama, tanpa pemeriksaan.
    if (e.submitter?.hasAttribute("formaction")) return;
    for (let i = 0; i < langkah.length; i += 1) {
      const el = galatLangkah(i);
      tautan[i].parentElement.classList.toggle("galat", Boolean(el));
      if (el) { e.preventDefault(); buka(i, { fokus: false }); el.focus(); return; }
    }
    if (lahan().some((el) => "lot" in el.dataset) && form.dataset.wajibSurat === "1") {
      const kosong = ["signer_name", "signer_position", "signed_loi", "area_map"].map((n) => form.elements[n]).find((el) => !(el.type === "file" ? el.files.length : el.value.trim()));
      if (kosong) { e.preventDefault(); buka(3, { fokus: false }); beriPesan(kosong, "Wajib untuk lot kawasan."); kosong.focus(); return; }
    }
    kirim.disabled = true;
    kirim.textContent = "Mengirim…";
    // Kembali dengan tombol Back: tombol bisa dipakai lagi.
    addEventListener("pageshow", () => { kirim.disabled = false; kirim.textContent = "Kirim Letter of Intent"; }, { once: true });
  });

  segarkanRingkasan();
  // Setelah gagal kirim, buka langkah pertama yang isiannya ditolak server.
  const bermasalah = langkah.map((el) => Boolean(el.querySelector(".errorlist")));
  bermasalah.forEach((salah, i) => tautan[i].parentElement.classList.toggle("galat", salah));
  buka(adaGalat ? Math.max(0, bermasalah.indexOf(true)) : 0, { fokus: false });
})();
