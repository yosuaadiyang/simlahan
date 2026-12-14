# Bab 18 – Kerja sama kawasan (lot, LoI, alur direktorat)

Modul **Kerja Sama Kawasan** dipakai untuk mengelola lot kawasan investasi dari surat minat (LoI) sampai implementasi: peta lot per tahap, rincian tata ruang dan kapasitas bangunan, progres HPL, PL, dan Clean & Clear, alur permohonan antar direktorat, tugas tim, register perusahaan, serta rekap yang bisa dicetak. Semua menu petugas ada di **Panel admin → Kerja Sama Kawasan**. Investor memakai portal.

**Siapa memakai bab ini:**

| Peran | Yang boleh dilakukan |
|---|---|
| Petugas Alokasi Lahan | Semua alat kawasan: mengubah tahap lot dan progres HPL/PL/C&C, membuka/menutup LoI, mencatat surat lot, meneruskan permohonan, menerima LoI, mengelola tugas tim dan register perusahaan, mencetak rekap. |
| Administrator | Semua di atas, ditambah data master (wilayah, zona, peruntukan & intensitas ruang, tahap, direktorat & alur internal, lapisan langsung) dan **Pengaturan kerja sama kawasan**. |
| Tim Verifikasi Teknis | Membaca peta, papan, register, dan rekap; mencatat surat lot; membuat tugas tim dan memperbarui tugas yang ditujukan kepadanya atau direktoratnya. |
| Investor | Melihat status lot di portal, mengunduh KML dan draf LoI, mencetak lampiran peta, mengajukan LoI, dan melacak permintaan. |

## 18.1 Istilah

- **Lot**: satu lahan alokasi (**Data lahan**) yang dikelola sebagai lot kawasan. Lot punya wilayah, zona, nomor lot, pulau, status kawasan bebas, dan peruntukan.
- **Tahap kerja sama**: urutan 0–12, dari **Tersedia**, **LoI**, **NDA**, **Business Proposal**, sampai **Implementasi & Operasional**. Setiap perubahan tercatat di riwayat lot.
- **Jalur paralel**: **HPL** (hak pengelolaan), **PL** (penetapan lokasi), dan **Clean & Clear** (penguasaan lahan). Masing-masing punya langkahnya sendiri.
- **Status publik** yang dilihat investor: **Tersedia**, **Sedang diverifikasi** (sudah ada LoI lain), **Sudah dipesan**, **Sudah ada kegiatan**, atau **Hubungi pengelola**. Status ini dihitung dari tahap lot dan status lahan.
- **Peruntukan & intensitas ruang**: KDB, KLB, KDH, jumlah lantai, tinggi lantai, GSB, dan ukuran bangunan contoh per peruntukan. Dari sini SimLahan menghitung kapasitas indikatif dan massa bangunan 3D.

## 18.2 Membuka menu kawasan

![Menu kerja sama kawasan](gambar/kawasan/kawasan-menu.png)

Buka **Panel admin → Kerja Sama Kawasan**. Pintasan di atas daftar menuju **Peta kawasan** (nomor 1), **Papan permohonan** (nomor 2), **Tugas tim** (nomor 3, angka merah = tugas terbuka Anda), **Register perusahaan** (nomor 4), dan **Rekap status kawasan** (nomor 5). Di bawahnya ada data master (lot, wilayah, zona, peruntukan, tahap, direktorat).

Saat salah satu alat kawasan terbuka, SimLahan memeriksa permohonan investasi baru secara berkala dan menampilkan pemberitahuan dengan tautan ke papan permohonan.

## 18.3 Peta kawasan

![Peta kawasan](gambar/kawasan/peta.png)

1. Kartu ringkasan (nomor 1) menampilkan jumlah dan luas lot, kawasan hutan yang perlu HPL, luas Clean & Clear terukur, rencana investasi, dan sebaran lot per kelompok tahap.
2. Cari lot dengan kode, nama, atau investor (nomor 2). Saring per wilayah, zona, tahap, dan peruntukan di bawahnya.
3. Pilih pewarnaan lot (nomor 3): **Tahap kerja sama**, **Status publik**, **Peruntukan**, atau **Polos**. Legenda di peta mengikuti pilihan ini.
4. Daftar lot (nomor 4) mengikuti saringan. Klik baris untuk membuka rinciannya.
5. Ganti peta dasar (nomor 5): **Satelit**, **Jalan**, atau **Polos**.
6. **3D massa bangunan** (nomor 6) menampilkan massa bangunan indikatif setiap lot sesuai peruntukannya.
7. **Lapisan** (nomor 7) menyalakan wilayah, zona, Korwil, bidang pusat komando, register perusahaan, delineasi, lapisan referensi (misalnya tata ruang dan kawasan hutan), dan lapisan langsung ArcGIS.

### Rincian lot

![Rincian lot](gambar/kawasan/peta-rincian.png)

Klik lot di peta atau di daftar. Laci rincian terbuka di kanan dengan empat tab (nomor 1): **Ringkasan**, **Tata ruang & 3D**, **Progres**, dan **Surat**.

Tab **Ringkasan** (nomor 2) berisi wilayah dan zona, luas, status lahan, investor dan permintaan LoI, rencana usaha, PIC, harga IPL, perusahaan/booking, irisan kawasan hutan (dan luas yang perlu HPL), serta irisan penguasaan lahan (Clean & Clear). Tombol di bawahnya:

- **Ubah data lot** dan **Ubah batas / lahan** membuka formulir di panel admin.
- **Buka untuk LoI** atau **Tutup untuk LoI** mengatur apakah investor bisa mengajukan LoI untuk lot ini.
- **Hitung ulang hutan & C&C** menghitung ulang irisan setelah lapisan berubah.
- **Lihat di portal** dan **Tambah ke pilihan**.

### Tata ruang dan 3D

![Tata ruang dan 3D](gambar/kawasan/peta-3d.png)

Tab **Tata ruang & 3D** (nomor 1) menampilkan ketentuan indikatif peruntukan lot (KDB, KLB, KDH, jumlah dan tinggi lantai, GSB) dan kapasitas yang dihitung dari luas lot: luas tapak, luas lantai (GFA), jumlah lantai, tinggi bangunan, dan RTH minimum. **Lihat 3D lot ini** (nomor 2) memperbesar peta ke lot dengan tampilan 3D. Ketentuan per peruntukan diubah Administrator di **Peruntukan & intensitas ruang**.

### Mengubah tahap dan progres

![Progres lot](gambar/kawasan/peta-progres.png)

1. Buka tab **Progres**. Garis waktu (nomor 1) menampilkan semua tahap kerja sama dengan tanggal tahap yang sudah dilalui. Tanggal diambil dari surat lot paling awal untuk tahap itu, atau dari saat tahap pertama kali dicapai.
2. Di **Ubah tahap** (nomor 2), pilih tahap baru, isi **Catatan** bila perlu, lalu **Simpan**.
3. Di bawahnya, perbarui langkah **HPL**, **PL**, dan **Clean & Clear** dengan cara yang sama.
4. **Riwayat** mencatat setiap perubahan (dari, menjadi, waktu, petugas, catatan). Tugas tim untuk lot ini tampil paling bawah.

Perubahan dari formulir lot di panel admin juga tercatat di riwayat yang sama.

### Surat lot

Di tab **Surat**, daftar surat masuk dan keluar lot tampil berurutan. Untuk mencatat surat baru, isi **Tanggal**, **Arah**, **Nomor**, **Dari / kepada**, **Perihal**, **Tahap** (opsional), **Tautan** atau **Berkas** (PDF/JPG/PNG paling besar 10 MB), lalu **Simpan surat**. Berkas surat hanya bisa dibuka petugas kawasan.

### Memilih banyak lot

![Memilih banyak lot](gambar/kawasan/peta-pilih.png)

Centang lot di daftar, atau tahan Shift/Ctrl sambil mengklik lot di peta. Kotak pilihan (nomor 1) menjumlahkan luas, hutan perlu HPL, C&C terukur, dan investasi lot terpilih. Tombolnya:

- **KML**: unduh batas lot terpilih.
- **Lampiran peta**: halaman peta lot terpilih yang siap dicetak atau disimpan sebagai PDF.
- **Perbesar**: arahkan peta ke lot terpilih.
- **Bersihkan**: kosongkan pilihan.

## 18.4 Papan permohonan dan alur antar direktorat

![Papan permohonan](gambar/kawasan/papan.png)

Setiap permintaan investasi baru otomatis masuk ke langkah pertama alur internal. Anggota direktorat langkah itu menerima surel, dan SimLahan membuat tugas tim untuk direktorat itu dengan tenggat sesuai pengaturan langkah. Hal yang sama terjadi setiap kali permintaan diteruskan.

1. Saring papan (nomor 1) dengan nomor, proyek, investor, atau lot; per direktorat; dan per status. Administrator mengatur langkah dan direktorat lewat **Atur langkah & direktorat**.
2. **Beban aktif per direktorat** (nomor 2) menampilkan jumlah permohonan di langkah tiap direktorat, tugas terbuka, dan tugas terlambat.
3. Setiap kolom adalah satu langkah alur. Kartu menampilkan nomor, status, proyek, investor, nilai investasi, lot, progres alur, dan lama di langkah ini.
4. Untuk meneruskan, pilih langkah tujuan di kartu (nomor 3), isi **Catatan disposisi**, lalu **Teruskan**. Pilih **Selesaikan alur internal** bila semua langkah sudah selesai. Direktorat tujuan menerima surel, dan perpindahan tercatat di riwayat permintaan.

Halaman permintaan investasi di panel admin juga menampilkan posisi alur dan tautan **Papan alur**.

## 18.5 Menerima LoI

![Menerima LoI](gambar/kawasan/terima-loi.png)

1. Klik nomor permintaan di kartu papan (halaman permintaan investasi di panel admin terbuka), lalu klik **Terima LoI (pesan semua lot)** di kanan atas.
2. Periksa daftar lot (nomor 1): luas, status lahan, serta bagian nilai investasi dan tenaga kerja tiap lot (dibagi sebanding luas). Lot yang sudah dipesan permintaan lain ditandai merah dan LoI tidak bisa diterima sampai lot itu dilepas.
3. Isi **Catatan untuk investor** bila perlu, lalu klik **Terima LoI & pesan semua lot** (nomor 2).

Hasilnya: semua lot permintaan dipesan untuk investor, tahap lot naik ke **LoI**, investor dan nilai investasi tercatat di lot, perusahaan masuk **Register perusahaan** berstatus LoI, dan investor menerima pemberitahuan. Bila permintaan ditolak, lot yang dipesan otomatis dilepas kembali.

## 18.6 Tugas tim

![Tugas tim](gambar/kawasan/tugas.png)

1. Saring (nomor 1): **Tugas saya & direktorat saya** atau **Semua tugas tim**, status, dan direktorat. Tugas yang lewat tenggat ditandai merah.
2. Klik **Mulai** atau **Selesai** di baris tugas (nomor 2). Tugas tanpa penerima diambil oleh orang yang memulainya.
3. Untuk tugas baru, buka **Tambah tugas tim** (nomor 3), isi judul, lot (opsional), direktorat atau penerima, tenggat, dan catatan, lalu **Simpan tugas**.

## 18.7 Register perusahaan

![Register perusahaan](gambar/kawasan/register.png)

Register mencatat perusahaan yang sudah LoI atau booking beserta lot dan luasnya.

1. **Cetak / PDF** (nomor 1) membuka versi cetak.
2. Ubah **Status** (nomor 2) dan catatan langsung di baris, lalu **Simpan**.
3. **Tambah entitas (gambar wilayah)** untuk perusahaan yang wilayahnya belum berupa lot: gambar batasnya di peta formulir.

## 18.8 Rekap status kawasan

![Rekap status kawasan](gambar/kawasan/rekap.png)

Rekap menjumlahkan lot dan luas per tahap, per peruntukan, per wilayah, dan per zona, serta progres HPL, PL, dan C&C.

1. Pilih wilayah (nomor 1) lalu **Tampilkan**.
2. **Cetak / PDF dengan peta** (nomor 2) membuka versi cetak berisi peta lot berwarna tahap. Tunggu sampai tombol cetak aktif (peta selesai digambar), lalu cetak atau simpan sebagai PDF.

## 18.9 Data master dan pengaturan (Administrator)

Di **Panel admin → Kerja Sama Kawasan**:

| Menu | Isi |
|---|---|
| **Wilayah**, **Zona** | Batas wilayah dan zona kawasan (gambar di peta). Lot otomatis masuk wilayah dan zona dengan irisan terluas. |
| **Peruntukan & intensitas ruang** | Warna, KDB, KLB, KDH, lantai, tinggi lantai, GSB, ukuran bangunan contoh, dan apakah peruntukan itu boleh menerima LoI. |
| **Tahap kerja sama** | Nama, keterangan, kelompok, dan warna tiap tahap. |
| **Lot kawasan** | Profil lot. Aksi daftar: hitung ulang hutan & C&C, isi wilayah & zona dari batas, buka/tutup LoI. |
| **Direktorat**, **Alur internal antar direktorat** | Anggota direktorat (penerima surel) dan urutan langkah alur permohonan. |
| **Lapisan langsung (ArcGIS)** | Layanan fitur ArcGIS yang dibaca langsung saat ditampilkan di peta kawasan. |
| **Pengaturan kerja sama kawasan** | Alamat pengiriman LoI asli, wajib unggah LoI & peta area, tahap mulai "Sudah ada kegiatan", kelas hutan yang perlu HPL, lapisan hutan dan penguasaan lahan untuk perhitungan, interval pemeriksaan permohonan baru, dan templat draf LoI. |

Perintah server (petugas TI), dijalankan dengan `docker compose exec backend python manage.py <perintah>`:

| Perintah | Kegunaan |
|---|---|
| `kawasan_impor_lot [berkas]` | Membuat atau memperbarui lot dari berkas KMZ/KML/GeoJSON lot, atau dari lapisan referensi lot hasil `impor_peta_rempang` bila tanpa berkas. Poligon dengan nomor lot yang sama digabung. `--coba` untuk pratinjau, `--awalan` untuk awalan kode lahan (bawaan `KR-`). Aman diulang. |
| `kawasan_hitung` | Mengisi wilayah & zona lot dan menghitung ulang irisan hutan dan C&C semua lot. `--timpa-wilayah` mengisi ulang wilayah & zona yang sudah terisi. |
| `kawasan_contoh_rempang` | Data contoh fiktif kerja sama kawasan (bagian dari `data_contoh`). `--hapus` menghapusnya. |

## 18.10 Lot kawasan di portal (investor)

![Status lot di portal](gambar/kawasan/portal-lot.png)

Di halaman lahan portal, kotak **Kerja sama kawasan** menampilkan:

1. Status lot (nomor 1): **Tersedia**, **Sedang diverifikasi**, **Sudah dipesan**, **Sudah ada kegiatan**, atau **Hubungi pengelola**.
2. Wilayah, zona, nomor lot, peruntukan, intensitas ruang, dan kapasitas bangunan indikatif.
3. **Ajukan LoI untuk lot ini** (nomor 2) bila lot terbuka untuk LoI.
4. **Batas semua zona (KML)** (nomor 3) dan **Lacak permintaan LoI**. Batas satu lot diunduh dengan tombol **Batas (KML)** di atas halaman.

### Mengajukan LoI

![Surat minat di formulir](gambar/kawasan/portal-loi.png)

1. Isi formulir minat investasi seperti biasa (Bab 14), termasuk nama dan jabatan penanda tangan.
2. Klik **⬇ Unduh draf LoI (PDF)** (nomor 1). Draf terisi dari formulir Anda. Cetak, tanda tangani, dan pindai.
3. Klik **🗺 Lampiran peta (cetak)** (nomor 2) untuk peta lot yang Anda pilih, lalu simpan sebagai PDF.
4. Unggah **LoI bertanda tangan** (nomor 3) dan **Peta area** (nomor 4), lalu kirim permintaan.
5. Bila pengelola meminta, kirim juga surat LoI asli ke alamat yang tampil setelah permintaan terkirim.

### Melacak permintaan

![Lacak permintaan](gambar/kawasan/portal-lacak.png)

Buka **Lacak permintaan LoI** (`/portal/kawasan/lacak/`), isi nomor permintaan (INV-…) dan **PIN pelacakan**, lalu **Lacak**. Nomor dan PIN tercantum di halaman permintaan Anda di portal, kotak **Lacak tanpa login**; jangan bagikan PIN bila Anda tidak ingin orang lain melihat statusnya. Tanpa perlu masuk, Anda melihat status permintaan, progres tahap kerja sama lotnya, dan riwayat permintaan. Setelah masuk, progres yang sama tampil di **Akun saya** dan di halaman permintaan.
