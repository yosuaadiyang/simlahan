# Bab 19 – Aplikasi SimLahan di HP (Android dan iPhone)

Selain lewat peramban, SimLahan bisa dipakai lewat aplikasi **SimLahan** untuk Android dan iPhone/iPad. Aplikasi ini memakai akun yang sama dengan portal dan aplikasi petugas. Menu yang tampil mengikuti peran akun Anda, sama seperti di peramban: memasang aplikasi tidak menambah hak akses.

Isi bab ini mengikuti aplikasi versi 1.1.0. Gambarnya dari HP Android. Menu dan datanya sama di iPhone, tetapi letak sebagian tombol mengikuti kebiasaan iPhone; perbedaannya ditulis di tiap bagian. Semua data di gambar adalah data contoh fiktif.

**Siapa memakai bab ini:** semua pengguna yang ingin bekerja dari HP, terutama Petugas Lapangan, Koordinator Wilayah, Petugas Aset Lahan, pejabat persuratan, pemohon, dan investor.

## 19.1 Memasang aplikasi

1. Buka **Google Play** (Android 8.0 atau lebih baru) atau **App Store** (iOS/iPadOS 17 atau lebih baru).
2. Cari **SimLahan**, lalu pasang. Pastikan penerbitnya sama dengan yang diumumkan pengelola SimLahan di tempat kerja Anda.
3. Buka aplikasinya. Alamat server sudah terisi. Ubah hanya bila petugas TI meminta: ketuk **Pengaturan koneksi** di layar masuk, lalu **Alamat server**, isi alamat baru, dan simpan.

Aplikasi diperbarui lewat Google Play atau App Store seperti aplikasi lain. Fitur baru di server biasanya langsung muncul tanpa perlu memperbarui aplikasi.

## 19.2 Masuk

1. Isi **Nama pengguna / surel** dan **Kata sandi** akun Anda, lalu ketuk **Masuk**. Petugas memakai akun aplikasi petugas; pemohon dan investor memakai surel akun portal.
2. Bila diminta **Kode OTP dari surel**, buka surel Anda, isikan kodenya, lalu ketuk **Verifikasi & masuk**. Kode kedaluwarsa atau ingin memakai akun lain? Ketuk **Ulangi login** untuk meminta kode baru.
3. Belum punya akun portal? Ketuk **Daftar akun pemohon** atau **Daftar akun investor**. Lupa sandi akun portal? Ketuk **Lupa kata sandi portal**. Keduanya membuka halaman portal ([Bab 12.11](50-portal-publik.md#1211-mendaftar-akun), [Bab 13.1](51-portal-pemohon.md#131-masuk-ke-portal)). Petugas yang lupa sandi menghubungi superuser.
4. Ingin melihat-lihat dulu? **Buka peta kawasan** dan **Lihat lahan & layanan publik** bisa dibuka tanpa akun (di iPhone **Peta kawasan** dan **Lahan & layanan publik**).

Agar orang lain yang memegang HP Anda tidak bisa membukanya, nyalakan **Kunci aplikasi** ([19.7](#197-akun-kata-sandi-dan-keluar)).

## 19.3 Pemberitahuan "Bukan aplikasi pemerintah"

Saat aplikasi pertama kali dibuka, tampil pemberitahuan berikut:

![Pemberitahuan pertama kali](gambar/aplikasi-hp/pemberitahuan.png)

1. Daftar **Sumber resmi** (nomor 1): situs pemerintah untuk peraturan, pertanahan, tata ruang, dan perizinan berusaha. Ketuk salah satu untuk membukanya di peramban.
2. **Semua sumber** (nomor 2, di iPhone **Semua sumber informasi**) membuka halaman **Sumber informasi resmi** di portal ([Bab 12.12](50-portal-publik.md#1212-sumber-informasi-resmi-privasi-dan-hapus-akun)).
3. Ketuk **Saya mengerti** (nomor 3) untuk menutup. Pemberitahuan ini tidak muncul lagi di HP yang sama.

Setelah itu, setiap layar tetap menampilkan strip tipis **Bukan aplikasi resmi pemerintah · Sumber resmi**. Di Android letaknya di bawah judul, di iPhone di bagian bawah layar. Ketuk **Sumber resmi** kapan saja untuk membuka daftar sumber.

## 19.4 Mengenal layar

![Layar Beranda](gambar/aplikasi-hp/beranda.png)

1. Strip **Bukan aplikasi resmi pemerintah · Sumber resmi** (nomor 1).
2. **Perlu tindakan** (nomor 2): pekerjaan yang menunggu Anda beserta jumlahnya, misalnya surat yang perlu diputuskan atau tugas yang lewat tenggat. Ketuk satu baris untuk langsung membuka daftarnya. Bagian ini tidak tampil bila tidak ada yang menunggu.
3. **Tampilkan semua** (nomor 3) membuka sisa daftarnya.
4. Tab utama (nomor 4). Di tablet Android tabnya ada di sisi kiri, dan di iPad letaknya mengikuti versi iPadOS.

Gulir ke bawah untuk **Akses cepat**, pintasan ke menu yang sering dipakai peran Anda, dan **Terakhir dibuka**, data yang baru saja Anda lihat.

| Tab | Isi |
|---|---|
| **Beranda** | Pekerjaan yang menunggu, akses cepat, dan data yang terakhir dibuka. Pemohon dan investor melihat ringkasan permohonannya sendiri. |
| **Data** | Untuk petugas: semua data yang boleh Anda buka, dikelompokkan per modul, ditambah **Dasbor & layanan** di bagian bawah. Kolom **Cari data atau dasbor** di atas mencari keduanya. |
| **Layanan** | Untuk pemohon dan investor, sebagai pengganti tab **Data**: permohonan, tagihan, dokumen, dan layanan portal lain. |
| **Lapangan** | Untuk akun yang berhak memakai pusat komando ([19.6](#196-pusat-komando-dan-laporan-lapangan)). |
| **Peta** | Peta kawasan, untuk akun yang tidak memakai tab **Lapangan** ([19.11](#1911-peta-kawasan-dan-letter-of-intent)). |
| **Akun** | Identitas akun, keamanan, alamat server, panduan peran, dan keluar ([19.7](#197-akun-kata-sandi-dan-keluar)). |

Setiap tab mengingat layar yang terakhir dibuka. Ketuk tab yang sedang aktif sekali lagi untuk kembali ke layar awalnya atau ke bagian atas daftar.

Dari layar utama HP, tekan lama ikon SimLahan untuk langsung membuka **Peta kawasan**, **Data**, atau **Lapangan**.

Ketuk satu jenis data untuk membuka daftarnya:

![Layar daftar data](gambar/aplikasi-hp/aset-lahan.png)

1. Kolom cari (nomor 1): ketik nama, kode, atau nomor. Hasil hanya berisi data yang boleh Anda lihat. Di iPhone, tarik daftar sedikit ke bawah bila kolom cari belum tampak.
2. Saringan (nomor 2): ketuk misalnya **Kategori**, lalu pilih nilainya. Beberapa saringan bisa dipakai bersamaan. **Hapus semua saringan** mengembalikan daftar lengkap.
3. **Urutkan** (nomor 3) mengubah urutan daftar.
4. Ketuk satu baris (nomor 4) untuk membuka rinciannya. Baris berikutnya dimuat sendiri saat Anda menggulir ke bawah.
5. **+ Tambah** (nomor 5) menambah data baru. Tombol ini hanya ada bila peran Anda boleh menambah. Di iPhone tombolnya **+** di kanan atas.
6. Panah kiri (nomor 6) kembali ke layar sebelumnya. Gerakan kembali bawaan HP juga bisa dipakai.

Untuk memuat ulang isi layar, tarik layar ke bawah lalu lepaskan. Tampilan terang atau gelap dan ukuran huruf mengikuti pengaturan HP.

## 19.5 Melihat dan mengisi data

![Rincian data](gambar/aplikasi-hp/detail-aset.png)

1. **Rincian** menampilkan datanya; **Proses & lampiran** (nomor 1) berisi proses lain untuk data itu, misalnya dokumen dan persetujuan. Tab kedua hanya ada bila datanya memilikinya.
2. Keterangan data (nomor 2). Tulisan biru bisa diketuk untuk membuka data terkait. Tekan lama satu keterangan untuk menyalinnya.
3. Pensil (nomor 3, di iPhone **Ubah**) membuka formulir untuk mengubah data.
4. Titik tiga (nomor 4) berisi tindakan lain, misalnya **Ekspor ke Excel** atau **Hapus data**.

Akun yang hanya boleh membaca tidak melihat pensil dan **Hapus data**.

Menambah atau mengubah data selalu lewat formulir yang terbuka di atas layar:

![Formulir data](gambar/aplikasi-hp/formulir-aset.png)

1. Kolom bertanda `*` wajib diisi. Kolom pilihan (nomor 1) membuka daftar yang bisa dicari, dan kolom tanggal membuka kalender.
2. **Simpan** (nomor 2) selalu ada di kanan atas, jadi tidak perlu menggulir ke bawah. Bila ada tulisan merah, perbaiki kolom yang ditandai lalu simpan lagi. Data baru tersimpan setelah pesan berhasil tampil.
3. **X** (nomor 3, di iPhone **Tutup**) menutup formulir. Bila ada isian yang belum disimpan, aplikasi menanyakan dulu: **Simpan draf**, **Buang**, atau lanjut mengisi.

Selain itu:

- Draf bisa dilanjutkan nanti di HP yang sama dengan membuka lagi formulir itu. Lampiran dan kata sandi tidak ikut tersimpan di draf.
- Lampiran diambil dengan **Pilih berkas** atau **Kamera** (di iPhone **Ambil foto**). Ikuti batas format dan ukuran yang tertulis di bawah kolomnya.
- Bagian tambahan, misalnya riwayat atau dokumen, ditambah dengan tombol **Tambah …** di bawah kolom isian.
- Berkas yang diunduh, misalnya Excel atau PDF, bisa langsung dibuka, disimpan, atau dibagikan ke aplikasi lain.
- Persetujuan surat (**Setuju**, **Revisi**, **Tolak**) dibuka dari **Perlu tindakan** di Beranda. Tindakan yang tidak bisa dibatalkan selalu meminta konfirmasi dulu.

## 19.6 Pusat komando dan laporan lapangan

Ketuk tab **Lapangan**.

![Layar Lapangan](gambar/aplikasi-hp/lapangan.png)

1. **Kirim SOS** (nomor 1): kirim tanda darurat beserta lokasi Anda. Bila tidak ada sinyal, SOS masuk antrean dan **belum terkirim**: segera hubungi koordinator lewat telepon atau sarana lain.
2. **Absensi hari ini** (nomor 2): ketuk **Absen masuk**, atau **Absen pulang** setelah bertugas, tentukan lokasi, tambahkan foto bila wajib, lalu kirim. Absen memerlukan sinyal.
3. **Bagikan posisi** (nomor 3): nyalakan agar posisi Anda tampil di peta koordinator. Posisi hanya dikirim selama aplikasi terbuka dan berhenti saat aplikasi ditinggalkan.
4. **Lapor kegiatan** (nomor 4) membuka formulir laporan.
5. Ikon peta dan chat (nomor 5) membuka **Peta lapangan** (warga, kegiatan, patroli, bidang, dan lapisan lain) dan **Chat tim**.
6. **Pekerjaan saya** (nomor 6): absensi, tugas, kegiatan, dan laporan harian Anda. Angka di samping menu adalah jumlah yang perlu dikerjakan.

Gulir ke bawah untuk menu lain sesuai peran: **Wilayah** (ringkasan wilayah, data warga, uji tanah, audit, dan anomali), **Tim** (SOS aktif, aktivitas, kinerja, dan peringkat), serta **Alat bantu** (asisten, analisis dokumen dan foto, tiket).

Setiap daftar di sini bisa dicari. Ketuk satu baris, misalnya satu tugas, untuk melihat rincian beserta tombol tindakannya: mulai, lapor selesai, setujui, atau kembalikan. Langkah kerjanya sama dengan pusat komando di peramban ([Bab 10](40-pusat-komando.md)).

![Formulir laporan kegiatan](gambar/aplikasi-hp/laporan-kegiatan.png)

Untuk membuat laporan, ketuk **Lapor kegiatan**:

1. Pilih **Jenis kegiatan** (nomor 1) lebih dulu. Kolom di bawahnya menyesuaikan jenis yang dipilih, misalnya patroli atau temuan ilegal.
2. Isi judul, waktu, Korwil, uraian, dan lokasi, lalu tambahkan foto (hingga lima) atau rekaman suara. Ketuk **Kirim laporan** di bawah (nomor 2).

Laporan yang sudah dikirim ada di **Pekerjaan saya → Kegiatan**.

**Saat sinyal putus.** Laporan kegiatan, uji tanah, dan SOS yang gagal terkirim karena jaringan disimpan di antrean HP dan dikirim otomatis saat jaringan kembali selama aplikasi terbuka. Antreannya tampil di tab **Lapangan**, kelompok **Menunggu jaringan**, dan diingatkan di Beranda. Untuk mengirim sendiri:

- Android: ketuk ikon kirim di samping satu laporan, atau **Kirim semua**.
- iPhone: geser satu laporan ke kiri lalu ketuk **Kirim**, atau ketuk **Kirim sekarang** / **Kirim semua**.

Jenis lain (absen, persetujuan, pembayaran, perubahan data umum) tidak dikirim ulang otomatis; ulangi setelah ada sinyal. Jangan keluar dari akun sebelum antrean terkirim, karena keluar menghapus antrean di HP.

## 19.7 Akun, kata sandi, dan keluar

Ketuk tab **Akun**.

- **Profil pemohon** (pemohon dan investor): data diri dan kontak untuk pengajuan.
- **Ganti kata sandi**: isi **Kata sandi lama**, **Kata sandi baru**, dan **Ulangi kata sandi baru**, lalu simpan. Setelah berhasil, sesi di HP dan peramban lain berakhir dan Anda perlu masuk lagi di sana.
- **Kunci aplikasi**: bila dinyalakan, aplikasi meminta sidik jari, wajah, atau PIN HP saat dibuka kembali setelah ditinggalkan lebih dari satu menit. HP harus punya kunci layar dulu.
- **Panduan peran** (petugas): langkah kerja sesuai peran Anda.
- **Alamat server**: ubah hanya bila petugas TI meminta. Mengganti server mengeluarkan akun dari HP ini.
- **Kebijakan privasi** membuka kebijakan privasi di portal. Di bawahnya tertulis **Versi aplikasi**; sebutkan versi ini bila melapor ke petugas TI.
- **Keluar**: sesi, draf, dan laporan yang belum terkirim di HP ini ikut dihapus, jadi kirim antrean dulu. Aplikasi meminta konfirmasi sebelum keluar.
- **Hapus akun**: isi **Kata sandi** dan **Alasan (opsional)**, lalu ketuk **Kunci & hapus**. Akun langsung dikunci dan tidak bisa dipakai masuk lagi; petugas lalu menghapus akun beserta data pribadinya, sedangkan arsip yang wajib disimpan menurut peraturan tetap disimpan. Data di HP ikut dihapus. Penjelasan lengkap ada di [Bab 13.10](51-portal-pemohon.md#1310-profil-dan-kata-sandi).

## 19.8 Peta

Kolom lokasi dan batas bidang punya tombol **Pilih di peta** atau **Lihat di peta**.

![Peta di aplikasi](gambar/aplikasi-hp/peta.png)

1. **Ukur jarak** (nomor 1, ikon penggaris): ketuk titik-titik berurutan di peta untuk membaca perkiraan jaraknya. Ketuk ikon yang sama sekali lagi untuk selesai.
2. **GPS saya** (nomor 2, ikon sasaran): membawa peta ke lokasi HP Anda. Izinkan akses lokasi saat diminta.
3. **X** (nomor 3) menutup peta.

Di iPhone kedua tombol itu memakai tulisan. Saat mengisi lokasi:

- **Titik:** ketuk peta atau **GPS saya**.
- **Garis atau batas bidang:** ketuk titik-titik berurutan. Pakai **Urungkan titik** (panah melengkung) bila salah. Perkiraan luas bidang tampil di panel bawah.
- Menu titik tiga di kanan atas dipakai untuk menambah bagian, menambah lubang di dalam bidang, atau mengosongkan isian.
- Ketuk **Gunakan** di kanan atas untuk memasukkan lokasi ke formulir, lalu simpan formulirnya.

Geser dan cubit peta untuk menggeser dan memperbesar. Latar peta memerlukan sinyal. Luas dan jarak di peta adalah perkiraan.

## 19.9 Ringkasan wilayah dan grafik

Koordinator dan pimpinan bisa membuka **Lapangan → Ringkasan wilayah** atau **Kinerja**. Di **Kinerja**, ketuk **Periode** di atas untuk mengganti rentang waktunya.

![Ringkasan wilayah](gambar/aplikasi-hp/grafik-wilayah.png)

1. Grafik **Tren dukungan** (nomor 1). Ketuk satu titik atau geser jari di atas grafik untuk memilih tanggal.
2. Nilai untuk tanggal terpilih (nomor 2): persentase warga yang mendukung, netral, dan menolak. Sebelum Anda memilih, yang tampil adalah nilai terbaru. Hari tanpa data tidak dianggap nol.
3. **Per Korwil** (nomor 3): capaian pendataan dan dukungan tiap wilayah.

Untuk periode lebih dari 62 hari, kegiatan dan poin dijumlahkan per minggu.

## 19.10 Pemohon dan investor

Pemohon dan investor melihat permohonan, permintaan investasi, tagihan, dan profilnya sendiri, dari Beranda dan tab **Layanan**.

![Permohonan](gambar/aplikasi-hp/permohonan.png)

1. Status permohonan (nomor 1): Draf, Perlu perbaikan, Ditolak, Verifikasi teknis, dan seterusnya. Apa yang masih bisa diubah, diajukan, atau dibatalkan mengikuti status itu, sama dengan di portal ([Bab 13](51-portal-pemohon.md)).
2. **Ubah data** (nomor 2) membuka formulirnya. Gulir ke bawah untuk mengunggah dokumen persyaratan, melihat apa yang belum lengkap, mengajukan permohonan, dan membaca riwayatnya.

**Tagihan & bukti bayar** dipakai untuk mengunggah bukti bayar ke tagihan yang tepat. Investor membuka **Permintaan investasi** untuk melihat tahap permintaannya, membalas pesan petugas, dan menerima atau menolak penawaran. Langkahnya sama dengan portal ([Bab 14](52-portal-investor.md)).

## 19.11 Peta kawasan dan Letter of Intent

Peta kawasan dan pengajuan Letter of Intent (LoI) punya layar sendiri di aplikasi. Isinya sama dengan peta di portal ([Bab 18](71-kerja-sama-kawasan.md)).

**Membuka peta.** Di layar masuk, ketuk **Buka peta kawasan**; akun tidak diperlukan. Setelah masuk, petanya ada di tab **Peta**, atau di tab **Data** pada **Dasbor & layanan**. Petugas kawasan membuka peta yang memuat semua lot beserta tahapnya.

**Mencari lot.**

![Peta kawasan di aplikasi](gambar/aplikasi-hp/peta-kawasan.png)

1. Ketik kode lot atau nama zona di kolom **Cari lot atau zona** (nomor 1), atau ketuk lot langsung di peta.
2. Ketuk warna di atas peta (nomor 2), misalnya **Tersedia**, untuk menampilkan lot dengan status itu saja. Beberapa warna bisa dipilih sekaligus. Menu di sebelah kirinya mengganti dasar warna dan zona. **Hapus saringan** menampilkan semua lot lagi.
3. Ikon lapisan (nomor 3) mengganti peta dasar (citra satelit, OpenStreetMap, atau topografi) dan menyalakan garis zona atau lapisan lain.
4. Rincian lot tampil di panel bawah (di tablet, di samping peta): status, luas, peruntukan, kapasitas bangunan, dan perkiraan IPL per tahun. Tarik panel ke atas untuk rincian lengkap atau daftar semua lot. **Ajukan LoI** (nomor 4) dan **Tambah lot** (nomor 5) dijelaskan di bawah.

**Mengajukan LoI.**

![Formulir LoI per langkah](gambar/aplikasi-hp/loi-langkah.png)

1. Di rincian lot, ketuk **Ajukan LoI**. Untuk beberapa lot sekaligus, ketuk **Tambah lot**, ketuk lot lain di peta, lalu ketuk **Ajukan LoI … lot**. Lot yang tidak menerima LoI menampilkan **Hubungi pengelola**.
2. Isi lima langkahnya: Lokasi, Rencana usaha, Perusahaan, Surat minat, lalu Periksa dan kirim. Garis di atas (nomor 1 pada gambar) menunjukkan langkah yang sedang diisi. **Lanjut** (nomor 2) memeriksa isian langkah itu.
3. Di langkah **Surat minat**, ketuk **Unduh surat LoI (PDF)**, tanda tangani dan cap, lalu lampirkan hasil pindainya. **Buat dan lampirkan peta area** membuat peta lot Anda dan langsung melampirkannya.
4. Di langkah terakhir, periksa ringkasannya. Ketuk **Ubah** untuk kembali ke satu langkah, atau **Kirim Letter of Intent** untuk mengirim.

Isian tersimpan sebagai draf di HP setiap kali Anda berpindah langkah, kecuali kata sandi dan lampiran. Buka lagi formulirnya untuk melanjutkan.

Bila mengirim tanpa akun, layar terakhir menampilkan nomor permintaan dan **PIN pelacakan**. Catat keduanya sebelum menutup layar ini.

## 19.12 Pertanyaan umum

**Menu yang disebut di buku ini tidak ada di aplikasi saya.** Peran akun Anda memang tidak memerlukannya. Minta Administrator memeriksa peran akun Anda; memasang ulang aplikasi tidak mengubah menu.

**Muncul pesan "API tidak ditemukan" atau tidak bisa tersambung.** Periksa sinyal, lalu periksa **Alamat server** di tab **Akun** (di layar masuk: **Pengaturan koneksi**). Bila alamatnya benar, hubungi petugas TI.

**Masuk ditolak padahal sandi benar.** Akun Anda mungkin sudah dinonaktifkan atau sedang dalam proses hapus akun. Hubungi superuser (petugas) atau kontak layanan di portal (pemohon dan investor).

**Unggahan ditolak.** Periksa format dan ukuran berkas di bawah kolomnya, status data (misalnya permohonan yang sudah diajukan tidak bisa diubah), dan hak akses peran Anda.

**Laporan tertulis "belum terkirim".** Server belum menerimanya. Biarkan aplikasi terbuka saat sinyal kembali, atau kirim sendiri dari tab **Lapangan**, kelompok **Menunggu jaringan**. Jangan keluar akun sebelum terkirim.

**Lupa PIN atau sidik jari tidak terbaca saat aplikasi terkunci.** Kunci aplikasi memakai kunci layar HP Anda. Bila tetap tidak bisa dibuka, ketuk **Keluar dari akun** di layar terkunci, lalu masuk lagi dengan kata sandi.
