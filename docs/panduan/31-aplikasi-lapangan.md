# Bab 9 – Laporan aset di lapangan dan peta berbagi

## 9.1 Laporan aset di Pusat Komando

Laporan aset mencatat hasil pengecekan lahan di lapangan (patroli, kondisi aset, catatan survei, patok batas) lengkap dengan titik GPS dan foto. Laporan dibuat di **Pusat Komando**, tab **Lapor → Aset**, dan tetap bisa dibuat **tanpa sinyal**: laporan disimpan di HP dan dikirim otomatis saat sinyal kembali.

**Siapa memakai:** Petugas Lapangan, Petugas Aset Lahan, dan Administrator.

> Dulu laporan ini dikirim dari aplikasi tersendiri di `/aset/lapangan/`. Alamat lama itu sekarang langsung membuka Pusat Komando, dan laporan Anda yang belum terkirim di HP ikut dipindahkan ke **Antrean kirim** Pusat Komando.

### Mengirim laporan aset

1. Buka Pusat Komando (`/komando/`), ketuk tab **Lapor**, lalu **Aset** (nomor 1).

![Lapor aset](gambar/komando/hp-lapor-aset.png)

2. Pilih **Jenis laporan** (nomor 2): **Patroli rutin**, **Kondisi aset**, **Catatan survei**, atau **Patok batas**. Petugas Aset Lahan juga punya pilihan **Temuan okupasi / perambahan**.
3. Tulis **Catatan** (nomor 3): kondisi aset atau patok, pihak yang ditemui.
4. Ketuk **Foto** (nomor 4) untuk memotret atau memilih foto.
5. Lokasi diambil dari GPS. Bila laporan untuk titik lain, ketuk titiknya di tab **Peta**, lalu centang **Pakai titik yang saya ketuk di peta** (nomor 5).
6. Ketuk **Simpan laporan aset** (nomor 6). Laporan otomatis ditautkan ke aset di titik itu.
   - Saat daring: muncul "Laporan aset disimpan, mengirim…".
   - Saat luring: muncul "Tanpa sinyal: laporan disimpan di perangkat."
7. Laporan yang belum terkirim tampil di **Laporan saya → Antrean kirim** ([Bab 10.4](40-pusat-komando.md#laporan-saya)).

**Menemukan pendudukan atau penyerobotan lahan?** Petugas Lapangan mencatatnya sebagai **Temuan ilegal** di **Lapor kegiatan** ([Bab 10.4](40-pusat-komando.md#temuan-ilegal)); tautannya ada di bawah formulir laporan aset. Petugas Aset kemudian menjadikannya kasus okupasi.

Laporan yang terkirim masuk ke **Panel admin → Manajemen aset lahan → Laporan lapangan** ([Bab 8.12](30-aset-lahan.md#812-dokumen--arsip-tugas-tim-laporan-lapangan)).

### Melihat batas aset di peta

Di tab **Peta**, buka **Legenda & lapisan**, lalu centang **Aset & okupasi** ([Bab 10.2](40-pusat-komando.md#102-peta)). Ketuk bidang untuk melihat kode, nama, status, dan luasnya. Buka peta sekali saat ada sinyal agar batasnya tersimpan untuk dipakai luring.

### Bila ada masalah

| Pesan | Yang harus dilakukan |
|---|---|
| Lokasi wajib untuk laporan aset. Ketuk peta bila GPS tidak tersedia. | Izinkan lokasi di pengaturan peramban HP dan tunggu di tempat terbuka, atau ketuk titiknya di peta lalu centang **Pakai titik yang saya ketuk di peta**. |
| Titik ini di luar aset unit Anda | Periksa titiknya. Laporan aset harus berada di aset unit layanan Anda. |
| Sesi masuk berakhir | Masuk lagi. Laporan tetap tersimpan di HP. |

> Batas bidang di peta bersifat informatif dan bukan pengganti dokumen resmi pertanahan.

## 9.2 Peta berbagi

Peta berbagi adalah tautan peta **baca-saja** untuk pihak luar (misalnya peserta rapat koordinasi) tanpa akun. Tautan dibuat Petugas Aset Lahan di **Panel admin → Manajemen aset lahan → Peta berbagi (tautan publik)** (lihat [Bab 8.13](30-aset-lahan.md#813-alat-analisis)).

![Peta berbagi](gambar/portal/peta-berbagi.png)

Yang dilihat penerima tautan:

- Judul peta dan tanggal **Tautan berlaku sampai**.
- Batas aset berwarna sesuai status penguasaan (legenda di bawah peta), bidang pengadaan, atau kawasan permukiman kembali yang dipilih petugas.
- Klik bidang untuk melihat kode dan nama aset, status, luas, dan alas hak. Nama pemegang hak hanya tampil bila petugas mengizinkannya.
- Tombol lapisan di kanan atas untuk memilih **Peta jalan** atau **Citra satelit**.

Setelah lewat tanggal berlaku atau dimatikan petugas, tautan tidak bisa dibuka lagi.
