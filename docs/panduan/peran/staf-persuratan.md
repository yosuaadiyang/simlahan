# Buku peran: Staf Persuratan

Buku ini untuk **Staf Persuratan**: pegawai yang membuat surat keluar internal dan, bila ditunjuk, memeriksa, menandatangani, atau menerbitkannya. Buku ini berisi semua langkah kerja peran Anda, lengkap dengan gambar, sehingga cukup dibaca sendiri. Dasar penggunaan yang berlaku untuk semua peran (mengenal layar, ganti sandi, memakai di HP) ada di [Bab 2](../02-dasar-penggunaan.md).

**Cara membaca buku ini.** Kotak merah bernomor pada gambar menunjuk tombol atau kolom yang disebut di langkah. Tulisan *(nomor 2)* berarti: lihat kotak merah bernomor 2 pada gambar tepat di atas langkah itu. Semua gambar memakai data contoh fiktif; isi di layar Anda berbeda, tetapi letak tombolnya sama. Judul bagian bernomor (misalnya *17.3*) sama dengan nomor bagian di buku lengkap.

## Masuk dan halaman awal

<!-- sisip: 70-persuratan.md#172-akun-persuratan -->

### 17.2 Akun persuratan

Ada dua cara mendapat akun:

- **Didaftarkan admin.** Administrator membuka **Persuratan → Pengguna & pejabat → Tambah**, mengisi surel, nama, jabatan, bagian, wewenang, dan (opsional) gambar tanda tangan. Pegawai lalu membuka halaman masuk panel → **Aktivasi akun**, mengisi surel terdaftar, dan membuat sandi lewat tautan yang dikirim ke surel. Admin juga bisa memakai aksi **Kirim tautan aktivasi**.
- **Daftar sendiri.** Bila admin mengisi **Domain surel pendaftaran** di **Pengaturan persuratan**, halaman masuk menampilkan **Daftar akun**. Pegawai mendaftar dengan surel perusahaan; admin menyetujui di **Pendaftaran akun pegawai** (aksi **Setujui pendaftaran terpilih**), lalu pegawai bisa masuk dengan sandi yang dibuatnya.

Pegawai masuk di panel admin (`/admin/`) dengan surel sebagai nama pengguna. Klik **Persuratan** di beranda panel untuk membuka halaman ini:

![Menu persuratan](../gambar/persuratan/menu.png)

1. **Tambah Data** (nomor 1): membuat surat baru dari template jenis surat.
2. **Surat Saya** (nomor 2): draf, revisi, dan surat yang Anda buat.
3. **Persetujuan** (nomor 3): surat yang menunggu persetujuan atau tanda tangan Anda.
4. **Antrean Terbit** (nomor 4): surat siap terbit (hanya untuk Document Control). Angka merah menunjukkan jumlah surat yang menunggu.
5. **Semua Surat** (nomor 5): seluruh surat yang boleh Anda lihat, dengan pencarian dan saringan status.
6. **Profil & tanda tangan** (nomor 6): jabatan dan gambar tanda tangan Anda.

Keenam menu ini juga tampil sebagai tombol di atas setiap halaman persuratan.

<!-- akhir sisip -->

<!-- awal: dibuat dari backend/users/role_guide.py; perbarui dengan: cd backend && python manage.py panduan_buku -->

## Ringkasan peran

Membuat surat keluar internal dan, bila ditunjuk sebagai pejabat, memeriksa, menandatangani, atau menerbitkannya.

- **Cara masuk:** Panel admin (`/admin/`) dengan surel dan sandi. Akun dibuat admin (aktifkan lewat **Aktivasi akun** di halaman masuk) atau lewat **Daftar akun** dengan surel perusahaan lalu disetujui admin.
- **Halaman awal:** Panel admin → Persuratan.
- **Akun latihan** (hanya di sistem latihan berisi data contoh): `contoh.persuratan`

### Menu yang Anda lihat

- Persuratan: Tambah Data (tulis surat), Surat Saya, Persetujuan (menunggu saya & riwayat), Antrean Terbit (Document Control), Semua Surat (Administrator & Document Control), Profil & tanda tangan

### Yang bisa Anda lakukan

- Membuat surat dari template jenis surat: data surat, isi dengan isian otomatis, isian khusus jenis, penanda tangan (termasuk PLH dan penanda tangan kedua), tembusan, undangan, jalur pemeriksa berurutan atau jalur baku, dan lampiran PDF.
- Menyimpan draf, melihat Preview PDF (wajib sebelum kirim), dan mengirim; setelah revisi, kirim ulang lanjut dari peminta revisi atau ulang dari awal.
- Bila ditunjuk pejabat: menyetujui, meminta revisi, atau menolak dengan catatan di menu Persetujuan; sebagai penanda tangan, gambar TTD dari Profil & tanda tangan dibubuhkan otomatis.
- Bila ditandai Document Control: memberi nomor surat (otomatis atau manual), tanggal, dan kop final, menyunting akhir isi, lalu menerbitkan PDF final ber-QR, atau mengembalikan ke pembuat.
- Mengunggah gambar tanda tangan sendiri.

### Batas akses

- Hanya melihat surat yang dibuatnya atau yang jalurnya melibatkan dirinya; Document Control melihat semua surat.
- Surat hanya bisa diubah pembuatnya saat draf atau revisi.
- Tidak membuka modul lain dan tidak mengatur template, kop, atau pengguna.

<!-- akhir: blok role_guide.py -->

## Urutan kerja Anda

1. Pahami alur surat dari draf sampai terbit ([17.1 Alur surat](#171-alur-surat)).
2. Buat surat, preview, lalu kirim ke jalur persetujuan ([17.3 Membuat surat](#173-membuat-surat)).
3. Bila ditunjuk sebagai pemeriksa atau penanda tangan: unggah gambar tanda tangan sekali ([17.8 Profil dan tanda tangan](#178-profil-dan-tanda-tangan)), lalu putuskan surat yang menunggu giliran Anda ([17.4 Memeriksa dan menandatangani](#174-memeriksa-dan-menandatangani)).
4. Surat dikembalikan? Perbaiki dan kirim ulang ([17.5 Memperbaiki surat yang direvisi](#175-memperbaiki-surat-yang-direvisi)).
5. Bila ditandai Document Control: beri nomor dan terbitkan ([17.6 Menerbitkan (Document Control)](#176-menerbitkan-document-control)).
6. Penerima surat bisa mengecek keasliannya lewat QR ([17.7 Verifikasi keaslian](#177-verifikasi-keaslian)).

## Bagian A – Membuat dan mengirim surat

<!-- sisip: 70-persuratan.md#171-alur-surat -->

### 17.1 Alur surat

1. **Draf**: pembuat mengisi formulir dan menyimpan (**💾 Draft**).
2. **Preview**: pembuat membuka **👁 Preview** (PDF bertanda air *PRATINJAU*). Tombol **➤ Kirim** baru aktif setelah preview isi terbaru.
3. **Menunggu persetujuan**: pemeriksa 1, 2, dan seterusnya memutuskan bergiliran.
4. **Menunggu tanda tangan**: penanda tangan (dan penanda tangan 2 bila ada) menyetujui; gambar tanda tangan dibubuhkan otomatis.
5. **Menunggu Document Control**: Document Control memberi nomor surat, tanggal, kop final, lalu **Terbitkan dokumen**.
6. **Terbit**: PDF final tersimpan beserta sidik SHA-256, halaman *Lembar pengesahan elektronik*, dan kode QR verifikasi.

Bila seseorang memilih **Kembalikan untuk revisi**, surat kembali ke pembuat berstatus **Revisi** dengan catatannya. Bila memilih **Tolak**, surat berhenti (status **Ditolak**).

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#173-membuat-surat -->

### 17.3 Membuat surat

Buka **Persuratan → Tambah Data**. Nomor surat, tanggal surat, dan kop final belum diisi di sini; semuanya diisi Document Control saat surat diterbitkan.

**Data surat:**

![Formulir surat: data surat](../gambar/persuratan/tulis-data.png)

1. Pilih **Kategori Dokumen** (nomor 1), lalu **Jenis surat** (nomor 2). Halaman dimuat ulang sebentar untuk menampilkan isian khusus jenis itu (misalnya tabel rincian, tanggal acara, daftar peserta) di bagian **Isian**. Isian yang sudah Anda ketik tetap ada.
2. Pilih **Sifat surat** (nomor 3) dan **Klasifikasi dokumen**, lalu **Kop surat (PT)** usulan (nomor 4). **Bagian** diisi nama bagian Anda.
3. Bila surat ini membalas surat masuk, isi **No. surat masuk** (nomor 5) dan tanggalnya.
4. Pilih **Judul/Hal/Tentang** (nomor 6) dari daftar jenis surat, atau pilih **Lainnya (isi manual)** lalu ketik sendiri di kotak di bawahnya.
5. Isi **Ditujukan kepada** (nomor 7), **Jabatan tujuan**, **Lampiran**, dan **Alamat lengkap** (alamat untuk arsip; surat memakai *di- Tempat*).

**Isi surat dan penanda tangan:**

![Formulir surat: isi dan penanda tangan](../gambar/persuratan/tulis-isi.png)

6. Tulis **Isi Surat** di editor. Pilihan **+ Sisipkan isian…** (nomor 1) menyisipkan data otomatis, misalnya nomor, tanggal, nama penanda tangan, atau isian khusus jenis surat.
7. Pilih **Penanda Tangan** (nomor 2).
8. Di **Pelaksana Harian** (nomor 3), pilih **PLH** bila penanda tangan bertindak sebagai pelaksana harian, lalu pilih pejabat yang digantikan.
9. **Penanda Tangan 2** (nomor 4) diisi bila surat ditandatangani berdampingan oleh dua pejabat.

**Tembusan, jalur persetujuan, lampiran, dan kirim:**

![Formulir surat: jalur persetujuan dan tombol](../gambar/persuratan/tulis-jalur.png)

10. Isi **Daftar Tembusan** (nomor 1) dan **Daftar Undangan** bila perlu, satu per baris.
11. Susun **Jalur Persetujuan**: pilih **Gunakan Jalur Baku** (nomor 2) untuk mengisi otomatis, atau pilih penyetuju satu per satu di **Pilih penyetuju** (nomor 3) lalu klik **+** (nomor 4). Urutkan dengan tombol ↑ ↓ di daftar yang muncul; penanda tangan otomatis menjadi tahap akhir.
12. Isi **Kata kunci** agar surat mudah dicari, lalu unggah **Lampiran (.pdf)** (nomor 5) bila ada; lampiran PDF digabung di belakang surat (maksimal 20 MB sekali kirim).
13. Klik **💾 Draft** (nomor 6) untuk menyimpan. Nomor agenda (misalnya `SRT-2026-00007`) tampil di atas formulir.
14. Klik **👁 Preview** (nomor 7) dan periksa PDF bertanda air *PRATINJAU*.
15. Klik **➤ Kirim** (nomor 8). Tombol ini baru aktif setelah preview isi terbaru.

**Surat Saya** berisi semua surat yang Anda buat:

![Surat Saya](../gambar/persuratan/surat-saya.png)

1. **Cari** (nomor 1) nomor agenda, hal, tujuan, atau kata kunci.
2. Saring per **Status** (nomor 2) dan pilih **Urutan** (nomor 3), lalu klik **Terapkan**.
3. Klik **nomor agenda** (nomor 4) untuk membuka detail surat. Kolom **Status** menunjukkan posisi surat: Draf, Menunggu persetujuan, Revisi, Ditolak, Menunggu Document Control, atau Terbit.

<!-- akhir sisip -->

## Bagian B – Memeriksa dan menandatangani (bila ditunjuk pejabat)

<!-- sisip: 70-persuratan.md#178-profil-dan-tanda-tangan -->

### 17.8 Profil dan tanda tangan

Penanda tangan wajib punya gambar tanda tangan sebelum bisa menyetujui. Buka **Persuratan → Profil & tanda tangan**.

![Profil dan tanda tangan](../gambar/persuratan/profil.png)

1. **Ganti sandi** (nomor 1) membuka halaman ganti kata sandi ([Bab 2.8](../02-dasar-penggunaan.md#28-mengganti-kata-sandi)).
2. Isi **Nama pada tanda tangan** (nomor 2).
3. Pilih **Gambar tanda tangan** (nomor 3): PNG atau JPG, maksimal 2 MB. Pakai tanda tangan di kertas putih yang difoto atau dipindai dengan latar bersih.
4. Klik **Simpan tanda tangan** (nomor 4).

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#174-memeriksa-dan-menandatangani -->

### 17.4 Memeriksa dan menandatangani

Buka **Persuratan → Persetujuan**. Anda menerima surel setiap kali ada surat yang menunggu giliran Anda.

![Daftar persetujuan](../gambar/persuratan/persetujuan.png)

1. Tab **Menunggu Saya** (nomor 1) berisi surat yang sedang giliran Anda.
2. Tab **Riwayat** (nomor 2) berisi keputusan Anda sebelumnya.
3. Klik **nomor agenda** (nomor 3) untuk membuka surat.

![Keputusan persetujuan](../gambar/persuratan/keputusan.png)

1. Periksa data surat dan **Isi surat** di bagian bawah, atau klik **👁 Preview** (nomor 1) untuk melihat PDF beserta lampirannya.
2. Di **Keputusan Persetujuan**, pilih **Setuju**, **Kembalikan untuk revisi**, atau **Tolak** (nomor 2).
3. Tulis **Catatan** (nomor 3). Catatan wajib untuk revisi dan tolak.
4. Klik **Simpan keputusan** (nomor 4). Surat pindah ke tahap berikutnya.
5. **Alur persetujuan** (nomor 5) menunjukkan urutan pejabat, giliran saat ini, keputusan, waktu, dan catatan setiap tahap.

Penanda tangan wajib punya gambar tanda tangan. Bila belum ada, unggah langsung di kotak **Unggah TTD** pada halaman detail, atau di **Profil & tanda tangan**.

<!-- akhir sisip -->

## Bagian C – Memperbaiki surat yang dikembalikan

<!-- sisip: 70-persuratan.md#175-memperbaiki-surat-yang-direvisi -->

### 17.5 Memperbaiki surat yang direvisi

Anda menerima surel bila surat dikembalikan untuk revisi. Buka **Surat Saya**, lalu klik surat berstatus **Revisi**.

![Surat yang perlu direvisi](../gambar/persuratan/revisi-detail.png)

1. Status **Revisi** (nomor 1) berarti surat menunggu perbaikan dari Anda.
2. Klik **✎ Edit Dokumen** (nomor 2).
3. Tabel **Riwayat revisi** (nomor 3) mencatat siapa meminta revisi, catatannya, waktu kirim ulang, dan hasilnya (**Diterima** atau **Ditolak**).

![Catatan revisi di formulir](../gambar/persuratan/revisi-catatan.png)

4. Catatan peminta revisi tampil di atas formulir (nomor 1). Perbaiki isian yang diminta, mulai dari **Data surat** (nomor 2) sampai isi surat.

![Kirim ulang setelah revisi](../gambar/persuratan/revisi-ubah.png)

5. Di **Kirim ulang setelah revisi** (nomor 1), pilih **Lanjutkan dari peminta revisi** (persetujuan pemeriksa sebelumnya tetap berlaku) atau **Mulai ulang dari pemeriksa pertama**. Bila urutan atau orang di jalur sebelum peminta revisi diubah, sistem otomatis mengulang dari awal. Penanda tangan selalu menandatangani ulang.
6. Klik **👁 Preview** (nomor 2) untuk memeriksa hasil perbaikan.
7. Klik **➤ Kirim** (nomor 3).

<!-- akhir sisip -->

## Bagian D – Menerbitkan dan verifikasi (Document Control)

<!-- sisip: 70-persuratan.md#176-menerbitkan-document-control -->

### 17.6 Menerbitkan (Document Control)

Menu ini hanya untuk pegawai yang ditandai **Document Control**.

![Antrean terbit](../gambar/persuratan/antrean.png)

1. Buka **Antrean Terbit** (nomor 1). Isinya surat yang sudah disetujui dan ditandatangani.
2. Klik **nomor agenda** (nomor 2).

![Menerbitkan surat](../gambar/persuratan/terbitkan.png)

1. Periksa **Nomor Surat** usulan (nomor 1). Nomor mengikuti format di **Pengaturan persuratan** dan berurutan per kop per tahun. Anda boleh mengetik nomor manual yang belum dipakai.
2. Isi **Tanggal Surat** (nomor 2) dan pilih **Kop final** (nomor 3).
3. Bila perlu koreksi kecil, buka **Edit akhir isi surat (opsional)** (nomor 4).
4. Klik **Terbitkan dokumen** (nomor 5).
5. Bila surat belum layak terbit, tulis catatan di **Kembalikan ke pembuat — catatan revisi** (nomor 6), lalu klik **Kembalikan untuk revisi** (nomor 7).

Setelah terbit, halaman surat menampilkan hasilnya:

![Surat terbit](../gambar/persuratan/terbit.png)

1. Status **Terbit** (nomor 1).
2. **Nomor surat** resmi (nomor 2).
3. **Sidik PDF final** (nomor 3): kode SHA-256 berkas PDF.
4. **Lihat PDF Final** (nomor 4) mengunduh PDF final ber-QR untuk dikirim ke penerima.
5. **Halaman verifikasi** (nomor 5) membuka halaman cek keaslian di portal, sama dengan tujuan kode QR di surat.

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#177-verifikasi-keaslian -->

### 17.7 Verifikasi keaslian

Setiap PDF final memuat kode QR menuju halaman verifikasi di portal (`/portal/persuratan/verifikasi/…`). Penerima surat cukup memindai QR dengan kamera HP, atau mengetik kode verifikasinya di portal (**Lainnya → Cek Dokumen**, [Bab 12.9](../50-portal-publik.md#129-cek-keaslian-dokumen)); tidak perlu akun.

![Halaman verifikasi surat](../gambar/persuratan/verifikasi.png)

1. Kotak hijau **Surat terdaftar dan sah** (nomor 1) berarti surat benar diterbitkan lewat SimLahan.
2. Data surat (nomor 2): nomor, tanggal, jenis, hal, penerbit, penanda tangan, tanggal terbit, dan sidik PDF. Cocokkan dengan surat yang diterima. Perihal surat berklasifikasi selain *Biasa / terbuka* tidak ditampilkan.

Bila sidik PDF di halaman ini berbeda dengan berkas yang Anda terima, berkas itu sudah diubah setelah terbit.

<!-- akhir sisip -->

## Bila ada kendala

<!-- sisip: 70-persuratan.md#1710-pertanyaan-umum -->

### 17.10 Pertanyaan umum

**Tombol Kirim tidak aktif.** Klik **👁 Preview** dulu. Setiap perubahan isi setelah preview mewajibkan preview ulang.

**Penanda tangan tidak muncul di daftar.** Pejabat itu belum ditandai **Pemeriksa / penanda tangan** atau tidak aktif. Minta Administrator memeriksa **Pengguna & pejabat**.

**Nomor surat sudah dipakai.** Nomor manual harus unik. Kosongkan kolom agar sistem memberi nomor otomatis berikutnya.

**Tautan aktivasi tidak sampai.** Pastikan surel sudah didaftarkan admin, periksa folder spam, lalu minta lagi di **Aktivasi akun**.

<!-- akhir sisip -->

- **Menu atau tombol yang disebut di buku ini tidak ada di layar Anda.** Peran atau wewenang pejabat Anda memang tidak memerlukannya (lihat **Batas akses** di atas). Minta Administrator menambahkan wewenang yang sesuai.
- **Lupa kata sandi.** Minta tautan baru lewat **Aktivasi akun** bila akun belum pernah diaktifkan, atau hubungi superuser SimLahan.
- **Ringkasan peran di dalam aplikasi.** Isi bagian *Ringkasan peran* di atas juga bisa dibuka kapan saja lewat **Panduan peran** (`/akun/panduan/`).
- **Bekerja dari HP.** Aplikasi **SimLahan** untuk Android dan iPhone memakai akun yang sama; cara memasang dan memakainya ada di [Bab 19](../72-aplikasi-hp.md).
