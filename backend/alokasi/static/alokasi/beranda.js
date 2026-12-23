/* Beranda portal: lembar peta lot, simulasi IPL, dan pilihan jalur tahapan. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const angka = (nilai, digit = 0) => Number(nilai).toLocaleString("id-ID", { maximumFractionDigits: digit });
  const luasTeks = (m2) => (m2 >= 10000 ? `${angka(m2 / 10000, m2 >= 1e6 ? 1 : 2)} ha` : `${angka(m2)} m²`);
  const lots = $("lot-data") ? JSON.parse($("lot-data").textContent) : [];

  const buat = (tag, isi = "", atribut = {}) => {
    const el = document.createElement(tag);
    el.textContent = isi;
    Object.entries(atribut).forEach(([k, v]) => el.setAttribute(k, v));
    return el;
  };

  /* ---------------------------------------------------------- lembar peta */
  const lembar = $("lembar");
  const nama = {};
  if (lembar) {
    const peta = lembar.querySelector(".bd-peta");
    const label = $("lembar-label");
    const jalur = [...peta.querySelectorAll(".lot path")];
    const tombol = [...lembar.querySelectorAll("#lembar-status button")];
    tombol.forEach((b) => { nama[b.dataset.status] = b.firstChild.textContent.trim(); });
    let aktif = null;

    const sorot = (path, event) => {
      if (aktif !== path) {
        aktif?.classList.remove("sorot");
        aktif = path;
        path?.classList.add("sorot");
        const lot = path && lots[Number(path.dataset.i)];
        label.hidden = !lot;
        if (lot) {
          label.replaceChildren(
            buat("b", lot.code),
            buat("span", [lot.use, luasTeks(lot.area_m2)].filter(Boolean).join(", ")),
            document.createElement("br"),
            buat("span", nama[lot.status] || "")
          );
        }
      }
      if (path && event) {
        const kotak = peta.getBoundingClientRect();
        const x = event.clientX - kotak.left, y = event.clientY - kotak.top;
        const kiri = x + 16 + label.offsetWidth > kotak.width ? x - label.offsetWidth - 12 : x + 16;
        const atas = y + 16 + label.offsetHeight > kotak.height ? y - label.offsetHeight - 12 : y + 16;
        label.style.transform = `translate(${Math.max(4, kiri)}px, ${Math.max(4, atas)}px)`;
      }
    };
    peta.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "touch") sorot(e.target.closest(".lot path"), e);
    });
    peta.addEventListener("pointerleave", () => sorot(null));
    // Klik satu lot langsung membuka lot itu di peta kawasan.
    peta.addEventListener("click", (e) => {
      const path = e.target.closest(".lot path");
      const lot = path && lots[Number(path.dataset.i)];
      if (!lot || e.metaKey || e.ctrlKey) return;
      e.preventDefault();
      location.href = `${peta.getAttribute("href")}?lot=${encodeURIComponent(lot.code)}`;
    });

    tombol.forEach((b) => b.addEventListener("click", () => {
      const nyala = b.getAttribute("aria-pressed") !== "true";
      tombol.forEach((lain) => lain.setAttribute("aria-pressed", String(nyala && lain === b)));
      peta.classList.toggle("menyaring", nyala);
      jalur.forEach((p) => p.classList.toggle("cocok", nyala && p.dataset.status === b.dataset.status));
    }));
  }

  /* ---------------------------------------------------------- simulasi IPL */
  const simulasi = $("simulasi");
  if (simulasi) {
    const guna = $("sim-guna"), luas = $("sim-luas"), geser = $("sim-geser"), galat = $("sim-galat");
    const satuan = [...simulasi.querySelectorAll("[data-satuan]")];
    // Penggeser logaritmik: 0,1 ha sampai 1.000 ha.
    const MIN = 1000, MAKS = 1e7, BATAS = 1e9;
    const keM2 = (posisi) => MIN * (MAKS / MIN) ** (posisi / 100);
    const kePosisi = (m2) => Math.log(Math.min(MAKS, Math.max(MIN, m2)) / MIN) / Math.log(MAKS / MIN) * 100;
    let pakaiHa = true;

    // "1.250,5" (Indonesia) maupun "1250.5" dibaca benar.
    const baca = (teks) => {
      const t = teks.trim().replace(/\s/g, "");
      if (!/^[\d.,]+$/.test(t)) return NaN;
      if (t.includes(",")) return Number(t.replace(/\./g, "").replace(",", "."));
      return Number(/^\d{1,3}(\.\d{3})+$/.test(t) ? t.replace(/\./g, "") : t);
    };
    const tulis = (m2) => {
      const nilai = pakaiHa ? m2 / 10000 : m2;
      luas.value = angka(nilai, pakaiHa ? (nilai < 10 ? 2 : nilai < 100 ? 1 : 0) : 0);
    };

    const cariLot = (m2) => {
      const urutan = { tersedia: 0, info: 1 };
      return lots
        .filter((l) => l.use === guna.value && l.status in urutan && l.area_m2 > 0)
        .map((l) => ({ ...l, beda: Math.abs(Math.log(l.area_m2 / m2)) + urutan[l.status] * 0.35 }))
        .sort((a, b) => a.beda - b.beda)
        .slice(0, 3);
    };

    const hitung = (dariGeser = false) => {
      const m2 = dariGeser ? keM2(Number(geser.value)) : baca(luas.value) * (pakaiHa ? 10000 : 1);
      const sah = Number.isFinite(m2) && m2 > 0 && m2 <= BATAS;
      galat.textContent = sah ? "" : "Isi luas dengan angka lebih dari 0, misalnya 2,5.";
      luas.setAttribute("aria-invalid", String(!sah));
      if (!sah) {
        $("sim-hasil").textContent = "–";
        $("sim-rinci").textContent = "";
        $("sim-lot").replaceChildren();
        return;
      }
      if (dariGeser) tulis(m2); else geser.value = kePosisi(m2);
      const bersih = dariGeser ? baca(luas.value) * (pakaiHa ? 10000 : 1) : m2;
      const tarif = Number(guna.selectedOptions[0].dataset.tarif);
      $("sim-hasil").textContent = `Rp${angka(bersih * tarif)}`;
      $("sim-rinci").textContent = `${angka(bersih)} m² dikali Rp${angka(tarif)} per m². Per bulan sekitar Rp${angka(bersih * tarif / 12)}.`;
      const cocok = cariLot(bersih);
      $("sim-lot").replaceChildren(...(cocok.length ? cocok.map((l) => {
        const li = buat("li"), a = buat("a", "", { href: `${simulasi.dataset.peta}?lot=${encodeURIComponent(l.code)}` });
        const teks = buat("span", l.code);
        const kotak = buat("i");
        kotak.style.setProperty("--c", l.color);
        teks.append(buat("small", [l.zone, nama[l.status]].filter(Boolean).join(", ")));
        a.append(kotak, teks, buat("span", luasTeks(l.area_m2)));
        li.append(a);
        return li;
      }) : [buat("li", "Belum ada lot terbuka untuk peruntukan ini. Coba peruntukan lain atau tanyakan ke pengelola.", { class: "kosong" })]));
    };

    satuan.forEach((b) => b.addEventListener("click", () => {
      const m2 = baca(luas.value) * (pakaiHa ? 10000 : 1);
      pakaiHa = b.dataset.satuan === "ha";
      satuan.forEach((lain) => lain.setAttribute("aria-pressed", String(lain === b)));
      if (Number.isFinite(m2)) tulis(m2);
      hitung();
    }));
    guna.addEventListener("change", () => hitung());
    luas.addEventListener("input", () => hitung());
    geser.addEventListener("input", () => hitung(true));
    $("simulasi-form").addEventListener("submit", (e) => { e.preventDefault(); hitung(); });
    hitung();
  }

  /* ---------------------------------------------------------- jalur tahapan */
  const ruas = $("ruas-tahap");
  if (ruas) {
    const tombol = [...ruas.querySelectorAll("button")];
    const pilih = (b) => tombol.forEach((lain) => {
      lain.setAttribute("aria-pressed", String(lain === b));
      $(lain.dataset.buka).hidden = lain !== b;
    });
    ruas.hidden = false;
    ruas.closest("section").classList.add("berpindah");
    tombol.forEach((b) => b.addEventListener("click", () => pilih(b)));
    pilih(tombol[0]);
  }
})();
