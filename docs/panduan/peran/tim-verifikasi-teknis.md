# Buku peran: Tim Verifikasi Teknis

Buku ini untuk **Tim Verifikasi Teknis**: anggota tim lintas unit yang menilai permohonan alokasi dan memeriksa dokumen perizinan. Buku ini berisi semua langkah kerja peran Anda, lengkap dengan gambar, sehingga cukup dibaca sendiri. Dasar penggunaan yang berlaku untuk semua peran (mengenal layar, ganti sandi, memakai di HP) ada di [Bab 2](../02-dasar-penggunaan.md).

**Cara membaca buku ini.** Kotak merah bernomor pada gambar menunjuk tombol atau kolom yang disebut di langkah. Tulisan *(nomor 2)* berarti: lihat kotak merah bernomor 2 pada gambar tepat di atas langkah itu. Semua gambar memakai data contoh fiktif; isi di layar Anda berbeda, tetapi letak tombolnya sama. Judul bagian bernomor (misalnya *3.4*) sama dengan nomor bagian di buku lengkap.

## Masuk dan halaman awal

<!-- sisip: 02-dasar-penggunaan.md#b-panel-admin -->

### B. Panel admin

![Halaman masuk panel admin](../gambar/dasar/masuk-panel-admin.png)

1. Buka alamat SimLahan diikuti `/admin/`, misalnya `https://simlahan.example.com/admin/`.
2. Isi **Nama pengguna** (nomor 1) dan **Sandi** (nomor 2).
3. Klik **Masuk** (nomor 3).

Bila Anda sudah masuk di aplikasi utama, panel admin langsung terbuka tanpa masuk ulang.

<!-- akhir sisip -->

### Halaman awal

Setelah masuk, Anda langsung melihat daftar **Permohonan** alokasi di panel admin:

![Halaman awal Tim Verifikasi](../gambar/peran/verifikasi-beranda.png)

Nomor pada gambar:

1. **Saring menu**: ketik sebagian nama menu (misalnya *tagihan*) untuk menemukannya cepat di menu samping.
2. **Kotak cari**: ketik nomor permohonan atau nama pemohon, lalu klik **Cari**.
3. **Filter**: saring berdasarkan status, layanan, atau **penilaian saya** (belum/sudah). Pilih **Verifikasi teknis** untuk melihat yang menunggu penilaian.
4. **Nomor permohonan**: klik untuk membuka permohonan.
5. **Panduan peran**: ringkasan peran Anda.
6. **Keluar**: mengakhiri sesi di semua aplikasi petugas pada perangkat ini.

### Beranda panel admin

Klik **Administrasi SimLahan** di kiri atas untuk membuka beranda panel admin. Isinya kotak per modul yang boleh Anda buka:

![Beranda panel admin Tim Verifikasi](../gambar/peran/verifikasi-panel.png)

Anda melihat modul **Alokasi lahan** dan **Dokumen & perizinan** (hanya **Lihat**); penilaian diisi dari halaman permohonan. Tautan **Lihat** hanya membaca; **Ubah** dan **Tambah** berarti Anda boleh mengubah atau menambah data itu. Cara memakai halaman daftar dan formulir panel admin dijelaskan di [Bab 2.4](../02-dasar-penggunaan.md#24-mengenal-layar-panel-admin).

<!-- awal: dibuat dari backend/users/role_guide.py; perbarui dengan: cd backend && python manage.py panduan_buku -->

## Ringkasan peran

Memberi penilaian teknis atas permohonan alokasi lahan.

- **Cara masuk:** Alamat utama SimLahan (`/`) atau langsung di panel admin (`/admin/`); satu kali masuk berlaku untuk keduanya.
- **Halaman awal:** Panel admin → Permohonan alokasi.
- **Akun latihan** (hanya di sistem latihan berisi data contoh): `contoh.verifikasi`

### Menu yang Anda lihat

- Panel admin, Alokasi lahan: Permohonan, Tagihan, Alokasi, Data lahan, Pemohon, Laporan pembangunan, Permintaan investasi (baca)
- Panel admin, Dokumen & Perizinan: Dasbor dokumen, Pemanfaatan lahan, Dokumen perizinan, Dokumen tanda tangan, Templat dokumen, Permintaan unduh (baca dan verifikasi)
- Panel admin, Kerja Sama Kawasan: Peta kawasan, Papan permohonan, Tugas tim, Register perusahaan, Rekap status kawasan (baca)

### Yang bisa Anda lakukan

- Membaca permohonan, tagihan, alokasi, dan permintaan investasi.
- Mengisi penilaian teknis per kriteria.
- Memverifikasi atau meminta revisi dokumen perizinan.
- Kerja sama kawasan: membaca peta, papan, register, dan rekap; mencatat surat lot dan memperbarui status tugas tim.
- Mengajukan permintaan unduh dokumen. Mengunduh dokumen selalu lewat permintaan unduh yang disetujui orang lain; setiap unduhan diberi tanda air dan tercatat.

### Batas akses

- Tidak memutuskan permohonan, tidak memproses permintaan investasi, tidak mengubah data lahan, dan tidak mengubah tahap lot atau meneruskan permohonan kawasan.
- Tidak membuat templat atau dokumen tanda tangan dan tidak menyetujui permintaan unduh.
- Tidak membuka modul lain.

<!-- akhir: blok role_guide.py -->

## Urutan kerja Anda

1. Buka permohonan berstatus **Verifikasi teknis** yang belum Anda nilai ([5.1 Daftar permohonan](#51-daftar-permohonan)).
2. Beri nilai per kriteria beserta catatan, lalu simpan ([5.3 Menilai verifikasi teknis (Tim Verifikasi)](#53-menilai-verifikasi-teknis-tim-verifikasi)). Petugas Alokasi memutuskan setelah semua anggota menilai.
3. Periksa dokumen perizinan di antrean verifikasi: **Verifikasi** atau **Minta perbaikan** ([7.3 Dokumen perizinan](#73-dokumen-perizinan)).
4. Bila perlu berkas asli, ajukan permintaan unduh ([7.7 Permintaan unduh](#77-permintaan-unduh)).
5. Kerja sama kawasan: periksa lot di peta kawasan, catat surat lot, dan kerjakan tugas tim direktorat Anda ([18.3 Ruang kerja kawasan (peta)](#183-ruang-kerja-kawasan-peta), [18.6 Tugas tim](#186-tugas-tim)).

## Bagian A – Menilai permohonan alokasi

<!-- sisip: 20-alokasi-lahan.md#51-daftar-permohonan -->

### 5.1 Daftar permohonan

Halaman awal Petugas Alokasi dan Tim Verifikasi. Buka **Panel admin → Alokasi lahan → Permohonan**.

![Daftar permohonan](../gambar/alokasi/permohonan-daftar.png)

Nomor pada gambar:

1. **Jumlah per status**: banyaknya permohonan di setiap status. Klik salah satu, misalnya **Diajukan: 1**, untuk menampilkan permohonan berstatus itu saja.
2. **Kotak cari**: ketik nomor permohonan, nama pemohon, atau kode lahan, lalu klik **Cari**.
3. **Filter** di kanan: saring per **Status**, **Layanan**, atau **Jenis alokasi**. Bagi Tim Verifikasi ada juga filter **Berdasarkan penilaian saya** (sudah atau belum saya nilai).

Klik nomor permohonan (misalnya `ALK-2026-00003`) untuk membukanya.

<!-- akhir sisip -->

### Daftar permohonan untuk Tim Verifikasi

![Daftar permohonan untuk Tim Verifikasi](../gambar/alokasi/verifikasi-permohonan-daftar.png)

<!-- sisip: 20-alokasi-lahan.md#53-menilai-verifikasi-teknis-tim-verifikasi -->

### 5.3 Menilai verifikasi teknis (Tim Verifikasi)

![Permohonan bagi verifikator](../gambar/alokasi/verifikasi-permohonan.png)

1. Buka **Panel admin → Alokasi lahan → Permohonan**. Di filter kanan, klik **Verifikasi teknis** pada **Berdasarkan Status**, lalu **belum dinilai** pada **Berdasarkan penilaian saya**.
2. Klik nomor permohonan, lalu klik **Nilai verifikasi** (nomor 1) di kanan atas.
3. Halaman penilaian terbuka. Kotak paling atas berisi ringkasan lahan dan rencana usaha pemohon. Klik nama dokumen di baris **Dokumen** untuk membaca berkas pemohon.

![Formulir penilaian verifikasi teknis](../gambar/alokasi/verifikasi-form-nilai.png)

4. Untuk setiap kriteria, isi nilai **0 sampai 100** di kotak sebelah nama kriteria (nomor 1). Bobot kriteria tertulis dalam kurung, misalnya "(bobot 25.00%)".
5. Tulis alasan penilaian di **Catatan** di bawahnya (nomor 2).
6. Ulangi untuk semua kriteria, lalu gulir ke bawah dan klik **Simpan nilai**.

Nilai akhir = rata-rata nilai semua verifikator untuk setiap kriteria, dikalikan bobotnya, lalu dijumlahkan. Selama permohonan masih berstatus *Verifikasi teknis*, Anda bisa membuka lagi halaman ini untuk memperbaiki nilai.

<!-- akhir sisip -->

### Kriteria penilaian

![Kriteria verifikasi teknis](../gambar/alokasi/verifikasi-kriteria.png)

Daftar **Kriteria verifikasi teknis** (menu samping) menampilkan kriteria yang dinilai beserta bobotnya. Kriteria diatur Administrator; Anda hanya membacanya.

## Bagian B – Memeriksa dokumen perizinan

<!-- sisip: 22-dokumen-perizinan.md#71-dasbor-dokumen--perizinan -->

### 7.1 Dasbor dokumen & perizinan

![Dasbor dokumen & perizinan](../gambar/dokumen/dasbor.png)

Buka **Dokumen & perizinan → Dasbor dokumen & perizinan**. Baris tombol di atas (**Dasbor, Pemanfaatan lahan, Dokumen perizinan, Tanda tangan elektronik, Templat, Permintaan unduh, Jejak aktivitas**) adalah jalan pintas ke tiap daftar.

Kartu angka di atas:

- **Pemanfaatan lahan aktif**, **Dokumen wajib belum lengkap**, **Menunggu verifikasi**.
- **Izin habis ≤ 30 hari · ≤ 90 hari** dan **Izin kedaluwarsa**.
- **Menunggu tanda tangan** (beserta jumlah selesai bulan ini dan rata-rata hari penyelesaian).
- **Permintaan unduh menunggu keputusan Anda** dan **Unduhan 30 hari**.

Panel di bawahnya:

- **Dokumen perizinan per status**: Belum diurus, Sedang diurus, Menunggu verifikasi, Perlu perbaikan, Terverifikasi, Kedaluwarsa, Tidak wajib.
- **Antrean verifikasi**: dokumen yang sudah diunggah pemegang hak dan menunggu diperiksa. Klik judulnya untuk langsung memeriksa.
- **Izin segera habis (≤ 60 hari)**: tanggal merah berarti perlu segera diperpanjang.
- **Pemanfaatan aktif per skema**, **Dokumen tanda tangan per status**, dan **Aktivitas terbaru** (gulir ke bawah).

Gulir sedikit ke bawah untuk melihat panel-panel itu:

![Panel antrean dan izin segera habis](../gambar/dokumen/dasbor-antrean.png)

- **Antrean verifikasi** (nomor 1): klik judul dokumen untuk langsung memeriksanya (lihat 7.3).
- **Izin segera habis** (nomor 2): tanggal merah di kanan adalah tanggal izin berakhir. Hubungi pemegang hak agar segera memperpanjang.

<!-- akhir sisip -->

<!-- sisip: 22-dokumen-perizinan.md#73-dokumen-perizinan -->

### 7.3 Dokumen perizinan

Setiap baris adalah satu dokumen wajib untuk satu pemanfaatan lahan, misalnya PKKPR atau persetujuan lingkungan.

![Daftar dokumen perizinan](../gambar/dokumen/perizinan-daftar.png)

Saringan: **Status**, **Masa berlaku**, **Kategori**, **Jenis dokumen**, **Skema**.

Arti status:

| Status | Arti |
|---|---|
| Belum diurus | Pemegang hak belum mulai. |
| Sedang diurus | Pemegang hak sedang mengurus ke instansi penerbit. |
| Menunggu verifikasi | Berkas sudah diunggah, menunggu diperiksa petugas. |
| Perlu perbaikan | Petugas meminta revisi; pemegang hak mengunggah ulang. |
| Terverifikasi | Berkas sah dan diterima. |
| Kedaluwarsa | Tanggal **Berlaku sampai** sudah lewat. |
| Tidak wajib | Dikecualikan untuk pemanfaatan ini. |

#### Memeriksa dokumen

![Halaman dokumen perizinan](../gambar/dokumen/perizinan-detail.png)

1. Buka dokumen berstatus **Menunggu verifikasi** dari **Antrean verifikasi** di dasbor, atau dari daftar dengan filter status itu.
2. Di bagian **Versi berkas**, klik **Pratinjau** (nomor 7) untuk melihat berkas yang diunggah. Pratinjau diberi tanda air dan tercatat.
3. Bila berkas sah, klik **Verifikasi** (nomor 1). Halaman verifikasi terbuka (lihat **Menyatakan terverifikasi** di bawah).

Tombol lain di halaman ini:

- **Minta perbaikan** (nomor 2): tulis apa yang harus diperbaiki, lalu kirim. Pemegang hak diberi tahu dan mengunggah ulang.
- **Unggah versi** (nomor 3): petugas mengunggah berkas atas nama pemegang hak, misalnya bila berkas dikirim lewat surel.
- **Buat dari templat** (nomor 4): membuat berkas dari templat jenis dokumen ini.
- **Minta tanda tangan** (nomor 5): membuat dokumen tanda tangan untuk dokumen ini. Setelah selesai ditandatangani, PDF-nya otomatis menjadi versi baru dokumen ini.
- **Tidak wajib** (nomor 6): mengecualikan dokumen ini untuk pemanfaatan ini, dengan alasan.
- **Buka kembali**: muncul pada dokumen yang sudah terverifikasi atau tidak wajib, untuk membukanya lagi dengan alasan.

**Menyatakan terverifikasi**

![Formulir verifikasi dokumen](../gambar/dokumen/perizinan-verifikasi.png)

1. Periksa atau isi **Nomor dokumen / izin** (nomor 1) sesuai berkas.
2. Isi **Tanggal terbit** (nomor 2) dan **Berlaku sampai** (nomor 3). Bila **Berlaku sampai** dikosongkan, sistem menghitungnya dari masa berlaku bawaan jenis dokumen.
3. Bila perlu, tulis **Catatan verifikasi** (nomor 4).
4. Klik **Nyatakan terverifikasi** (nomor 5). Status menjadi **Terverifikasi**.

Setiap tindakan tercatat di **Riwayat** dan **Jejak aktivitas**. Sistem mengirim peringatan otomatis sebelum izin kedaluwarsa (jumlah harinya diatur di **Pengaturan dokumen**).

<!-- akhir sisip -->

<!-- sisip: 22-dokumen-perizinan.md#77-permintaan-unduh -->

### 7.7 Permintaan unduh

![Daftar permintaan unduh](../gambar/dokumen/unduh-daftar.png)

Saringan **Tindakan saya** menampilkan permintaan yang menunggu keputusan Anda.

**Mengajukan permintaan unduh:**

1. Di halaman dokumen perizinan atau dokumen tanda tangan, klik **Minta unduh** (atau **Minta unduh PDF final**).
2. Pilih **Keperluan**: Arsip / administrasi, Pengurusan izin ke instansi lain, Pengajuan pembiayaan / bank, Keperluan hukum / pengadilan, Pemeriksaan / audit, atau Lainnya. Tulis **Alasan**.
3. Kirim, lalu tunggu keputusan. Lihat statusnya di **Permintaan unduh saya**.
4. Setelah **Disetujui**, klik **Unduh sekarang** sebelum masa berlakunya habis. Permintaan yang belum diputuskan bisa dibatalkan dengan **Batalkan permintaan**.

**Memutuskan permintaan unduh:**

![Halaman permintaan unduh](../gambar/dokumen/unduh-detail.png)

1. Buka permintaan berstatus **Menunggu persetujuan** dari saringan **Tindakan saya** atau dari kartu di dasbor.
2. Di bagian **Keputusan**, baca keperluan dan alasan pemohon. Periksa juga **Riwayat permintaan pemohon ini** di bawahnya.
3. Bila perlu, tulis **Catatan keputusan** (nomor 1). Catatan wajib diisi bila Anda menolak.
4. Bila perlu, ubah **Berlaku (jam)** (nomor 2), yaitu berapa jam izin unduh berlaku, dan **Batas unduh** (nomor 3), yaitu berapa kali berkas boleh diunduh. Kosongkan untuk memakai pengaturan umum.
5. Klik **Setujui** (nomor 4) atau **Tolak** (nomor 5). Pemohon diberi tahu.

Permintaan Anda sendiri harus diputuskan pejabat lain. Dokumen **rahasia** hanya dapat disetujui Administrator.

**Riwayat unduhan** mencatat setiap pratinjau dan unduhan (saringan **Pratinjau** dan **Bertanda air**).

![Riwayat unduhan](../gambar/dokumen/riwayat-unduh.png)

<!-- akhir sisip -->

<!-- sisip: 22-dokumen-perizinan.md#710-pertanyaan-umum -->

### 7.10 Pertanyaan umum

**Tombol Kirim untuk ditandatangani tidak muncul.** Dokumen wajib persetujuan internal dan belum disetujui. Klik **Minta persetujuan** dan minta pejabat lain menyetujuinya.

**Saya tidak bisa menyetujui permintaan unduh.** Permintaan itu milik Anda sendiri, dokumennya rahasia (hanya Administrator), atau peran Anda tidak berhak menyetujui.

**Penerima tidak menerima surel.** Periksa alamat **Surel**, lalu klik **Kirim ulang**. Bila penerima hadir di kantor, gunakan **TTD langsung**.

**Dokumen baru wajib tidak muncul di pemanfaatan lama.** Jalankan aksi **Terapkan ke pemanfaatan lahan aktif** pada jenis dokumen itu.

<!-- akhir sisip -->

## Bagian C – Kerja sama kawasan

<!-- sisip: 71-kerja-sama-kawasan.md#183-ruang-kerja-kawasan-peta -->

### 18.3 Ruang kerja kawasan (peta)

![Ruang kerja kawasan](../gambar/kawasan/peta.png)

1. **Cari** (nomor 1) menemukan lot, permohonan, perusahaan, dan perintah (misalnya "rekap"). Tekan `/` untuk langsung mengetik.
2. **Papan alur**, **Rekap**, dan **Register** (nomor 2) terbuka di atas peta. Lonceng di sebelahnya menunjukkan jumlah permohonan baru.
3. Menu samping (nomor 3) mengganti isi panel: **Kawasan**, **Permohonan**, **Tugas**, **Lapisan**, dan **Korwil** (Administrator). Klik menu yang sama sekali lagi untuk menutup panel.
4. Panel **Kawasan** (nomor 4) menjumlahkan luas, nilai investasi, tenaga kerja, dan lahan yang sudah dikuasai dari lot yang sedang tampil.
5. Pilih warna lot (nomor 5): **Tahap**, **Ketersediaan**, atau **Peruntukan**. Klik baris di bawahnya, misalnya satu tahap, untuk menyembunyikan atau menampilkan lotnya. **Tampilkan semua** menghapus saringan.
6. Alat peta (nomor 6): tampilan **3D**, pilih banyak lot, ukur jarak dan luas, lokasi saya, perbesar, perkecil, arah utara, dan layar penuh.

Saring per wilayah atau zona, lalu klik baris di **Daftar lot** untuk membuka rinciannya. Matahari atau bulan di kanan atas mengganti tema terang dan gelap. Di HP, menu samping pindah ke bawah layar dan panel bisa ditarik ke atas.

#### Rincian lot

![Rincian lot](../gambar/kawasan/peta-rincian.png)

Klik lot di peta atau di daftar. Rinciannya terbuka di kanan.

1. Tombol cepat (nomor 1): **Lokasi**, **Pilih**, **Ubah** (formulir data lot: wilayah, zona, peruntukan, tarif IPL, investor, PIC, catatan), **KML**, dan **Arah** (petunjuk jalan di Google Maps).
2. Empat tab (nomor 2): **Ringkasan**, **Ruang dan 3D**, **Progres**, dan **Surat**. Tab **Ringkasan** berisi data lot, investor dan rencana usaha, IPL per tahun, irisan kawasan hutan (dan luas yang perlu HPL), serta penguasaan lahan. **Hitung ulang** memperbarui irisan setelah lapisan berubah.
3. Di kaki panel (nomor 3): **Buka untuk LoI** atau **Tutup untuk LoI** mengatur apakah investor bisa mengajukan LoI, **Batas lahan** membuka batas bidang di panel admin, dan **Lihat di portal** membuka halaman publiknya.

#### Ruang dan 3D

![Ruang dan simulasi bangunan 3D](../gambar/kawasan/peta-3d.png)

Tab **Ruang dan 3D** (nomor 1) menampilkan ketentuan indikatif peruntukan lot (KDB, KLB, KDH, jumlah dan tinggi lantai, garis sempadan) dan kapasitas yang dihitung dari luas lot: tapak, luas lantai, jumlah lantai, tinggi, dan ruang hijau minimum. **Lihat simulasi bangunan 3D** (nomor 2) memiringkan peta dan menampilkan massa bangunan indikatifnya. Ketentuan per peruntukan diubah di **Peruntukan & intensitas ruang**.

#### Mengubah tahap dan progres

![Progres lot](../gambar/kawasan/peta-progres.png)

1. Buka tab **Progres**. Garis waktu (nomor 1) menampilkan semua tahap kerja sama dengan tanggal tahap yang sudah dilalui. Tanggal diambil dari surat lot paling awal untuk tahap itu, atau dari saat tahap pertama kali dicapai.
2. Klik tahap tujuan, isi **Catatan** bila perlu, lalu **Simpan tahap**.
3. Di bawahnya, klik langkah **Hak pengelolaan (HPL)** (nomor 2), **PL otoritas kawasan**, atau **Clean & Clear** dengan cara yang sama.
4. **Riwayat** di bawahnya mencatat setiap perubahan (dari, menjadi, waktu, petugas, catatan).

Perubahan dari formulir lot di panel admin juga tercatat di riwayat yang sama.

#### Surat lot

Di tab **Surat**, daftar surat masuk dan keluar lot tampil berurutan. Untuk mencatat surat baru, isi **Tanggal**, **Arah**, **Perihal**, **Nomor**, **Dari atau kepada**, **Tahap** (opsional), **Tautan** atau **Berkas** (PDF/JPG/PNG paling besar 10 MB), lalu **Simpan surat**. Berkas surat hanya bisa dibuka petugas kawasan.

#### Memilih banyak lot

![Memilih banyak lot](../gambar/kawasan/peta-pilih.png)

1. Klik **Pilih banyak lot** (nomor 1), lalu klik lot di peta atau di daftar. Tanpa tombol ini, tahan Shift sambil mengklik lot di peta.
2. Kotak di bawah peta (nomor 2) menjumlahkan luas, investasi, tenaga kerja, luas yang perlu HPL, luas yang dikuasai, dan jumlah perusahaan. **Lihat** mengarahkan peta ke lot terpilih, **KML** mengunduh batasnya, **Lampiran** membuka peta siap cetak, dan **✕** mengosongkan pilihan.

#### Lapisan peta dan impor berkas

![Lapisan peta](../gambar/kawasan/peta-lapisan.png)

1. **Impor KMZ, SHP, atau GeoJSON** (nomor 1) membuka dialog impor. Tombol ini tampil bila Anda berhak mengimpor.
2. Ganti **Peta dasar** (nomor 2): **Satelit**, **Jalan**, atau **Polos**, dan atur kepekatan warna lot.
3. Centang **Data kawasan** (nomor 3): batas wilayah kerja, wilayah, zona, register perusahaan, delineasi permohonan, dan kode lot. Lapisan referensi (misalnya tata ruang dan kawasan hutan) dan lapisan langsung ada di bawahnya.

![Impor berkas peta](../gambar/kawasan/peta-impor.png)

1. Pilih tujuan impor (nomor 1): **Lapisan** (Administrator), **Lot**, atau **Wilayah atau zona**.
2. Letakkan berkas di kotak (nomor 2) atau klik untuk memilih. Yang diterima: KMZ, KML, GeoJSON, atau SHP dalam ZIP, paling besar 50 MB.
3. Untuk lot, isi **Awalan kode** (nomor 3) bila berkas hanya berisi nomor. Kode berpola `KR 1.5.9` (wilayah.zona.lot) sekaligus mengisi wilayah dan zonanya.
4. Klik **Periksa dulu** (nomor 4) untuk melihat lot mana yang baru dan mana yang diperbarui tanpa menyimpan apa pun, lalu klik **Impor** (nomor 5).

Lot yang bidangnya sama diperbarui, bukan digandakan, walau kodenya berubah. Status, investor, dan tahap kerja sama yang sudah ada tidak tersentuh. Lot baru dibuat tertutup untuk LoI sampai Anda membukanya.

<!-- akhir sisip -->

<!-- sisip: 71-kerja-sama-kawasan.md#186-tugas-tim -->

### 18.6 Tugas tim

![Tugas tim](../gambar/kawasan/tugas.png)

1. Saring (nomor 1): **Tugas saya & direktorat saya** atau **Semua tugas tim**, status, dan direktorat. Tugas yang lewat tenggat ditandai merah.
2. Klik **Mulai** atau **Selesai** di baris tugas (nomor 2). Tugas tanpa penerima diambil oleh orang yang memulainya.
3. Untuk tugas baru, buka **Tambah tugas tim** (nomor 3), isi judul, lot (opsional), direktorat atau penerima, tenggat, dan catatan, lalu **Simpan tugas**.

Menu **Tugas** di ruang kerja kawasan menampilkan tugas yang sama. Ganti statusnya langsung di baris tugas, atau klik **Tugas baru**.

<!-- akhir sisip -->

## Bila ada kendala

- **Menu atau tombol yang disebut di buku ini tidak ada di layar Anda.** Peran Anda memang tidak memerlukannya (lihat **Batas akses** di atas). Bila Anda membutuhkannya untuk pekerjaan, minta Administrator menambahkan peran yang sesuai.
- **Pesan "Tidak berhak" atau "Anda tidak berwenang melihat data ini".** Data itu di luar hak peran Anda, bukan kerusakan sistem.
- **Lupa kata sandi.** Hubungi superuser SimLahan untuk dibuatkan sandi baru, lalu ganti sandi itu setelah masuk (klik nama Anda → **Ganti sandi**, atau buka `/akun/sandi/`).
- **Terlalu banyak percobaan masuk.** Tunggu beberapa menit, lalu coba lagi dengan sandi yang benar.
- **Ringkasan peran di dalam aplikasi.** Isi bagian *Ringkasan peran* di atas juga bisa dibuka kapan saja lewat **Panduan peran** (`/akun/panduan/`).
- **Bekerja dari HP.** Aplikasi **SimLahan** untuk Android dan iPhone memakai akun yang sama; cara memasang dan memakainya ada di [Bab 19](../72-aplikasi-hp.md).
