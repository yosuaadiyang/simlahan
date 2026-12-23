# Bab 18 – Kerja sama kawasan (lot, LoI, alur direktorat)

Modul **Kerja Sama Kawasan** dipakai untuk mengelola lot kawasan investasi dari surat minat (LoI) sampai implementasi: peta lot per tahap, rincian tata ruang dan kapasitas bangunan, progres HPL, PL, dan Clean & Clear, alur permohonan antar direktorat, tugas tim, register perusahaan, serta rekap yang bisa dicetak. Semua menu petugas ada di **Panel admin → Kerja Sama Kawasan**. Investor memakai portal.

**Siapa memakai bab ini:**

| Peran | Yang boleh dilakukan |
|---|---|
| Petugas Alokasi Lahan | Semua alat kawasan: mengubah tahap lot dan progres HPL/PL/C&C, membuka/menutup LoI, mengubah data lot, mengimpor lot dan batas wilayah/zona, mencatat surat lot, meneruskan permohonan, menerima LoI, mengelola tugas tim dan register perusahaan, mencetak rekap. |
| Administrator | Semua di atas, ditambah impor dan hapus lapisan referensi, data Koordinator Wilayah di peta, data master (tahap, direktorat & alur internal, lapisan langsung), dan **Pengaturan kerja sama kawasan**. |
| Tim Verifikasi Teknis | Membaca peta, permohonan, papan, register, dan rekap; mencatat surat lot; memperbarui status tugas tim. |
| Investor | Melihat ketersediaan lot di peta kawasan portal, menghitung perkiraan biaya, mengunduh KML dan surat LoI, mencetak lampiran peta, mengajukan LoI (boleh tanpa akun), dan melacak permintaan. |

## 18.1 Istilah

- **Lot**: satu lahan alokasi (**Data lahan**) yang dikelola sebagai lot kawasan. Lot punya wilayah, zona, nomor lot, pulau, status kawasan bebas, dan peruntukan.
- **Tahap kerja sama**: urutan 0–12, dari **Tersedia**, **LoI**, **NDA**, **Business Proposal**, sampai **Implementasi & Operasional**. Setiap perubahan tercatat di riwayat lot.
- **Jalur paralel**: **HPL** (hak pengelolaan), **PL** (penetapan lokasi), dan **Clean & Clear** (penguasaan lahan). Masing-masing punya langkahnya sendiri.
- **Status publik** yang dilihat investor: **Tersedia**, **Sedang diverifikasi** (sudah ada LoI lain), **Sudah dipesan**, **Sudah ada kegiatan**, atau **Hubungi pengelola**. Status ini dihitung dari tahap lot dan status lahan.
- **Peruntukan & intensitas ruang**: KDB, KLB, KDH, jumlah lantai, tinggi lantai, GSB, dan ukuran bangunan contoh per peruntukan. Dari sini SimLahan menghitung kapasitas indikatif dan massa bangunan 3D.

## 18.2 Membuka menu kawasan

![Menu kerja sama kawasan](gambar/kawasan/kawasan-menu.png)

Buka **Panel admin → Kerja Sama Kawasan**. Pintasan di atas daftar menuju **Peta kawasan** (nomor 1), **Papan permohonan** (nomor 2), **Tugas tim** (nomor 3, angka merah = tugas terbuka Anda), **Register perusahaan** (nomor 4), dan **Rekap status kawasan** (nomor 5). Di bawahnya ada data master (lot, wilayah, zona, peruntukan, tahap, direktorat).

**Peta kawasan** adalah ruang kerja satu layar: permohonan, tugas, lapisan, papan alur, rekap, dan register bisa dibuka dari sana tanpa meninggalkan peta. Data di layar berubah sendiri saat ada perubahan dari petugas lain atau permohonan baru dari portal.

## 18.3 Ruang kerja kawasan (peta)

![Ruang kerja kawasan](gambar/kawasan/peta.png)

1. **Cari** (nomor 1) menemukan lot, permohonan, perusahaan, dan perintah (misalnya "rekap"). Tekan `/` untuk langsung mengetik.
2. **Papan alur**, **Rekap**, dan **Register** (nomor 2) terbuka di atas peta. Lonceng di sebelahnya menunjukkan jumlah permohonan baru.
3. Menu samping (nomor 3) mengganti isi panel: **Kawasan**, **Permohonan**, **Tugas**, **Lapisan**, dan **Korwil** (Administrator). Klik menu yang sama sekali lagi untuk menutup panel.
4. Panel **Kawasan** (nomor 4) menjumlahkan luas, nilai investasi, tenaga kerja, dan lahan yang sudah dikuasai dari lot yang sedang tampil.
5. Pilih warna lot (nomor 5): **Tahap**, **Ketersediaan**, atau **Peruntukan**. Klik baris di bawahnya, misalnya satu tahap, untuk menyembunyikan atau menampilkan lotnya. **Tampilkan semua** menghapus saringan.
6. Alat peta (nomor 6): tampilan **3D**, pilih banyak lot, ukur jarak dan luas, lokasi saya, perbesar, perkecil, arah utara, dan layar penuh.

Saring per wilayah atau zona, lalu klik baris di **Daftar lot** untuk membuka rinciannya. Matahari atau bulan di kanan atas mengganti tema terang dan gelap. Di HP, menu samping pindah ke bawah layar dan panel bisa ditarik ke atas.

### Rincian lot

![Rincian lot](gambar/kawasan/peta-rincian.png)

Klik lot di peta atau di daftar. Rinciannya terbuka di kanan.

1. Tombol cepat (nomor 1): **Lokasi**, **Pilih**, **Ubah** (formulir data lot: wilayah, zona, peruntukan, tarif IPL, investor, PIC, catatan), **KML**, dan **Arah** (petunjuk jalan di Google Maps).
2. Empat tab (nomor 2): **Ringkasan**, **Ruang dan 3D**, **Progres**, dan **Surat**. Tab **Ringkasan** berisi data lot, investor dan rencana usaha, IPL per tahun, irisan kawasan hutan (dan luas yang perlu HPL), serta penguasaan lahan. **Hitung ulang** memperbarui irisan setelah lapisan berubah.
3. Di kaki panel (nomor 3): **Buka untuk LoI** atau **Tutup untuk LoI** mengatur apakah investor bisa mengajukan LoI, **Batas lahan** membuka batas bidang di panel admin, dan **Lihat di portal** membuka halaman publiknya.

### Ruang dan 3D

![Ruang dan simulasi bangunan 3D](gambar/kawasan/peta-3d.png)

Tab **Ruang dan 3D** (nomor 1) menampilkan ketentuan indikatif peruntukan lot (KDB, KLB, KDH, jumlah dan tinggi lantai, garis sempadan) dan kapasitas yang dihitung dari luas lot: tapak, luas lantai, jumlah lantai, tinggi, dan ruang hijau minimum. **Lihat simulasi bangunan 3D** (nomor 2) memiringkan peta dan menampilkan massa bangunan indikatifnya. Ketentuan per peruntukan diubah di **Peruntukan & intensitas ruang**.

### Mengubah tahap dan progres

![Progres lot](gambar/kawasan/peta-progres.png)

1. Buka tab **Progres**. Garis waktu (nomor 1) menampilkan semua tahap kerja sama dengan tanggal tahap yang sudah dilalui. Tanggal diambil dari surat lot paling awal untuk tahap itu, atau dari saat tahap pertama kali dicapai.
2. Klik tahap tujuan, isi **Catatan** bila perlu, lalu **Simpan tahap**.
3. Di bawahnya, klik langkah **Hak pengelolaan (HPL)** (nomor 2), **PL otoritas kawasan**, atau **Clean & Clear** dengan cara yang sama.
4. **Riwayat** di bawahnya mencatat setiap perubahan (dari, menjadi, waktu, petugas, catatan).

Perubahan dari formulir lot di panel admin juga tercatat di riwayat yang sama.

### Surat lot

Di tab **Surat**, daftar surat masuk dan keluar lot tampil berurutan. Untuk mencatat surat baru, isi **Tanggal**, **Arah**, **Perihal**, **Nomor**, **Dari atau kepada**, **Tahap** (opsional), **Tautan** atau **Berkas** (PDF/JPG/PNG paling besar 10 MB), lalu **Simpan surat**. Berkas surat hanya bisa dibuka petugas kawasan.

### Memilih banyak lot

![Memilih banyak lot](gambar/kawasan/peta-pilih.png)

1. Klik **Pilih banyak lot** (nomor 1), lalu klik lot di peta atau di daftar. Tanpa tombol ini, tahan Shift sambil mengklik lot di peta.
2. Kotak di bawah peta (nomor 2) menjumlahkan luas, investasi, tenaga kerja, luas yang perlu HPL, luas yang dikuasai, dan jumlah perusahaan. **Lihat** mengarahkan peta ke lot terpilih, **KML** mengunduh batasnya, **Lampiran** membuka peta siap cetak, dan **✕** mengosongkan pilihan.

### Lapisan peta dan impor berkas

![Lapisan peta](gambar/kawasan/peta-lapisan.png)

1. **Impor KMZ, SHP, atau GeoJSON** (nomor 1) membuka dialog impor. Tombol ini tampil bila Anda berhak mengimpor.
2. Ganti **Peta dasar** (nomor 2): **Satelit**, **Jalan**, atau **Polos**, dan atur kepekatan warna lot.
3. Centang **Data kawasan** (nomor 3): batas wilayah kerja, wilayah, zona, register perusahaan, delineasi permohonan, dan kode lot. Lapisan referensi (misalnya tata ruang dan kawasan hutan) dan lapisan langsung ada di bawahnya.

![Impor berkas peta](gambar/kawasan/peta-impor.png)

1. Pilih tujuan impor (nomor 1): **Lapisan** (Administrator), **Lot**, atau **Wilayah atau zona**.
2. Letakkan berkas di kotak (nomor 2) atau klik untuk memilih. Yang diterima: KMZ, KML, GeoJSON, atau SHP dalam ZIP, paling besar 50 MB.
3. Untuk lot, isi **Awalan kode** (nomor 3) bila berkas hanya berisi nomor. Kode berpola `KR 1.5.9` (wilayah.zona.lot) sekaligus mengisi wilayah dan zonanya.
4. Klik **Periksa dulu** (nomor 4) untuk melihat lot mana yang baru dan mana yang diperbarui tanpa menyimpan apa pun, lalu klik **Impor** (nomor 5).

Lot yang bidangnya sama diperbarui, bukan digandakan, walau kodenya berubah. Status, investor, dan tahap kerja sama yang sudah ada tidak tersentuh. Lot baru dibuat tertutup untuk LoI sampai Anda membukanya.

## 18.4 Papan permohonan dan alur antar direktorat

![Papan permohonan](gambar/kawasan/papan.png)

Setiap permintaan investasi baru otomatis masuk ke langkah pertama alur internal. Anggota direktorat langkah itu menerima surel, dan SimLahan membuat tugas tim untuk direktorat itu dengan tenggat sesuai pengaturan langkah. Hal yang sama terjadi setiap kali permintaan diteruskan.

1. Saring papan (nomor 1) dengan nomor, proyek, investor, atau lot; per direktorat; dan per status. Administrator mengatur langkah dan direktorat lewat **Atur langkah & direktorat**.
2. **Beban aktif per direktorat** (nomor 2) menampilkan jumlah permohonan di langkah tiap direktorat, tugas terbuka, dan tugas terlambat.
3. Setiap kolom adalah satu langkah alur. Kartu menampilkan nomor, status, proyek, investor, nilai investasi, lot, progres alur, dan lama di langkah ini.
4. Untuk meneruskan, pilih langkah tujuan di kartu (nomor 3), isi **Catatan disposisi**, lalu **Teruskan**. Pilih **Selesaikan alur internal** bila semua langkah sudah selesai. Direktorat tujuan menerima surel, dan perpindahan tercatat di riwayat permintaan.

Halaman permintaan investasi di panel admin juga menampilkan posisi alur dan tautan **Papan alur**.

**Dari ruang kerja kawasan**, menu **Permohonan** menampilkan daftar yang sama dan beban tiap direktorat. **Papan alur** membuka papan di atas peta:

![Papan alur di ruang kerja](gambar/kawasan/ruang-papan.png)

1. Cari permohonan atau saring per direktorat (nomor 1).
2. Seret kartu (nomor 2) ke kolom langkah tujuan, atau klik **Teruskan** di kartu. Isi catatan disposisi, lalu simpan.
3. Klik kartu untuk membuka rincian permohonan: rencana usaha, lot yang diminati, kontak, berkas, dan riwayat. **Teruskan** dan **Terima LoI** ada di bawahnya.

## 18.5 Menerima LoI

![Menerima LoI](gambar/kawasan/terima-loi.png)

1. Klik nomor permintaan di kartu papan (halaman permintaan investasi di panel admin terbuka), lalu klik **Terima LoI (pesan semua lot)** di kanan atas.
2. Periksa daftar lot (nomor 1): luas, status lahan, serta bagian nilai investasi dan tenaga kerja tiap lot (dibagi sebanding luas). Lot yang sudah dipesan permintaan lain ditandai merah dan LoI tidak bisa diterima sampai lot itu dilepas.
3. Isi **Catatan untuk investor** bila perlu, lalu klik **Terima LoI & pesan semua lot** (nomor 2).

Di ruang kerja kawasan, buka rincian permohonan lalu klik **Terima LoI**; hasilnya sama.

Hasilnya: semua lot permintaan dipesan untuk investor, tahap lot naik ke **LoI**, investor dan nilai investasi tercatat di lot, perusahaan masuk **Register perusahaan** berstatus LoI, dan investor menerima pemberitahuan. Bila permintaan ditolak, lot yang dipesan otomatis dilepas kembali.

## 18.6 Tugas tim

![Tugas tim](gambar/kawasan/tugas.png)

1. Saring (nomor 1): **Tugas saya & direktorat saya** atau **Semua tugas tim**, status, dan direktorat. Tugas yang lewat tenggat ditandai merah.
2. Klik **Mulai** atau **Selesai** di baris tugas (nomor 2). Tugas tanpa penerima diambil oleh orang yang memulainya.
3. Untuk tugas baru, buka **Tambah tugas tim** (nomor 3), isi judul, lot (opsional), direktorat atau penerima, tenggat, dan catatan, lalu **Simpan tugas**.

Menu **Tugas** di ruang kerja kawasan menampilkan tugas yang sama. Ganti statusnya langsung di baris tugas, atau klik **Tugas baru**.

## 18.7 Register perusahaan

![Register perusahaan](gambar/kawasan/register.png)

Register mencatat perusahaan yang sudah LoI atau booking beserta lot dan luasnya.

1. **Cetak / PDF** (nomor 1) membuka versi cetak.
2. Ubah **Status** (nomor 2) dan catatan langsung di baris, lalu **Simpan**.
3. **Tambah entitas (gambar wilayah)** untuk perusahaan yang wilayahnya belum berupa lot: gambar batasnya di peta formulir.

**Register** di ruang kerja kawasan membuka daftar yang sama di atas peta, lengkap dengan pencarian. Klik kode lot untuk melihat letaknya.

## 18.8 Rekap status kawasan

![Rekap status kawasan](gambar/kawasan/rekap.png)

Rekap menjumlahkan lot dan luas per tahap, per peruntukan, per wilayah, dan per zona, serta progres HPL, PL, dan C&C.

1. Pilih wilayah (nomor 1) lalu **Tampilkan**.
2. **Cetak / PDF dengan peta** (nomor 2) membuka versi cetak berisi peta lot berwarna tahap. Tunggu sampai tombol cetak aktif (peta selesai digambar), lalu cetak atau simpan sebagai PDF.

**Rekap** di ruang kerja kawasan menampilkan angka yang sama tanpa meninggalkan peta. **Unduh CSV** menyimpannya untuk aplikasi lembar kerja, dan **Cetak laporan** membuka versi cetak.

## 18.9 Data master dan pengaturan (Administrator)

Di **Panel admin → Kerja Sama Kawasan**:

| Menu | Isi |
|---|---|
| **Wilayah**, **Zona** | Batas wilayah dan zona kawasan (gambar di peta). Lot otomatis masuk wilayah dan zona dengan irisan terluas. |
| **Peruntukan & intensitas ruang** | Warna, KDB, KLB, KDH, lantai, tinggi lantai, GSB, ukuran bangunan contoh, tarif IPL indikatif per m² per tahun, dan apakah peruntukan itu boleh menerima LoI. |
| **Tahap kerja sama** | Nama, keterangan, kelompok, dan warna tiap tahap. |
| **Lot kawasan** | Profil lot. Aksi daftar: hitung ulang hutan & C&C, isi wilayah & zona dari batas, buka/tutup LoI. |
| **Direktorat**, **Alur internal antar direktorat** | Anggota direktorat (penerima surel) dan urutan langkah alur permohonan. |
| **Lapisan langsung (ArcGIS)** | Layanan fitur ArcGIS yang dibaca langsung saat ditampilkan di peta kawasan. |
| **Pengaturan kerja sama kawasan** | **Tampilkan semua lot di peta publik** (matikan agar peta publik hanya memuat lot yang sudah tampil di portal), lapisan batas wilayah kerja, alamat pengiriman LoI asli, wajib unggah LoI & peta area, tahap mulai "Sudah ada kegiatan", kelas hutan yang perlu HPL, lapisan hutan dan penguasaan lahan untuk perhitungan, interval pemeriksaan permohonan baru, dan templat draf LoI. |

Perintah server (petugas TI), dijalankan dengan `docker compose exec backend python manage.py <perintah>`:

| Perintah | Kegunaan |
|---|---|
| `kawasan_impor_lot [berkas]` | Sama dengan **Impor → Lot** di ruang kerja ([18.3](#183-ruang-kerja-kawasan-peta)), untuk berkas besar. Membuat atau memperbarui lot dari berkas KMZ/KML/GeoJSON lot, atau dari lapisan referensi lot hasil `impor_peta_rempang` bila tanpa berkas. Poligon dengan nomor lot yang sama digabung. `--coba` untuk pratinjau, `--awalan` untuk awalan kode lahan (bawaan `KR-`). Aman diulang. |
| `kawasan_hitung` | Mengisi wilayah & zona lot dan menghitung ulang irisan hutan dan C&C semua lot. `--timpa-wilayah` mengisi ulang wilayah & zona yang sudah terisi. |
| `kawasan_contoh_rempang` | Data contoh fiktif kerja sama kawasan (bagian dari `data_contoh`). `--hapus` menghapusnya. |

## 18.10 Lot kawasan di portal (investor)

### Peta kawasan publik

![Peta kawasan di portal](gambar/kawasan/portal-peta.png)

Klik **Peta Kawasan** di menu portal. Halaman ini terbuka untuk siapa saja, tanpa akun.

1. Cari lot, zona, atau peruntukan (nomor 1).
2. Saring menurut ketersediaan (nomor 2): **Tersedia**, **Sedang diverifikasi**, **Sudah dipesan**, **Sudah ada kegiatan**, atau **Hubungi pengelola**. Peruntukan dan zona bisa disaring di bawahnya.
3. Klik lot di peta atau di daftar untuk membuka rinciannya (nomor 3): luas, status, ketentuan ruang, kapasitas bangunan indikatif, dan perkiraan IPL per tahun.
4. **Ajukan LoI lot ini** (nomor 4) tampil bila lot terbuka untuk LoI. Beberapa lot bisa digabung: klik **Gabung dengan lot lain** di tiap lot, lalu ajukan dari kotak di bawah peta.
5. Alat peta (nomor 5): lapisan dan peta dasar, tampilan **3D**, ukur jarak dan luas, dan lokasi saya.

**Batas semua zona (KML)** di bawah daftar mengunduh batas zona. Lot yang belum dibuka tampil dengan data dasar saja (kode, peruntukan, wilayah, zona, luas); investornya tidak pernah ditampilkan.

### Lot di halaman lahan

![Status lot di portal](gambar/kawasan/portal-lot.png)

Di halaman lahan portal, kotak **Kerja sama kawasan** menampilkan:

1. Status lot (nomor 1).
2. Wilayah, zona, nomor lot, peruntukan, intensitas ruang, dan kapasitas bangunan indikatif.
3. **Ajukan LoI untuk lot ini** (nomor 2) bila lot terbuka untuk LoI.
4. **Lihat di peta kawasan** (nomor 3), **Unduh batas semua zona (KML)**, dan **Lacak permintaan LoI**. Batas satu lot diunduh dengan tombol **Batas (KML)** di atas halaman.

### Mengajukan LoI

![Surat minat di formulir](gambar/kawasan/portal-loi.png)

Formulir **Ajukan Letter of Intent** dijelaskan langkah demi langkah di [Bab 14.4](52-portal-investor.md#144-mengajukan-letter-of-intent). Untuk lot kawasan, langkah **Surat minat** wajib dilengkapi:

1. Isi nama dan jabatan penanda tangan, lalu klik **Unduh surat LoI (PDF)** (nomor 1). Surat terisi dari formulir Anda. Cetak, tanda tangani, dan pindai.
2. Klik **Buka peta area siap cetak** (nomor 2) untuk peta lot yang Anda pilih, lalu simpan sebagai PDF.
3. Unggah **LoI bertanda tangan** (nomor 3) dan **Peta area** (nomor 4), lalu lanjutkan sampai terkirim.
4. Bila pengelola meminta, kirim juga surat LoI asli ke alamat yang tampil setelah permintaan terkirim.

### Melacak permintaan

![Lacak permintaan](gambar/kawasan/portal-lacak.png)

Buka **Lacak** di menu portal, isi nomor permintaan (INV-…) dan **PIN pelacakan**, lalu klik **Lacak**. Nomor dan PIN tampil setelah LoI terkirim, dan juga ada di halaman permintaan Anda di portal, kotak **Lacak tanpa login**; jangan bagikan PIN bila Anda tidak ingin orang lain melihat statusnya. Tanpa perlu masuk, Anda melihat status permintaan, progres tahap kerja sama lotnya, dan riwayat permintaan. Setelah masuk, progres yang sama tampil di **Akun saya** dan di halaman permintaan.
