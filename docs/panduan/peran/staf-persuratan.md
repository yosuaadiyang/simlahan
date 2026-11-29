# Buku peran: Staf Persuratan

Buku ini untuk **Staf Persuratan**: pegawai yang membuat surat keluar internal dan, bila ditunjuk, memeriksa, menandatangani, atau menerbitkannya. Dasar penggunaan yang berlaku untuk semua peran (mengenal layar, ganti sandi, memakai di HP) ada di [Bab 2](../02-dasar-penggunaan.md).

## Masuk dan halaman awal

<!-- sisip: 70-persuratan.md#172-akun-persuratan -->

### 17.2 Akun persuratan

Ada dua cara mendapat akun:

- **Didaftarkan admin.** Administrator membuka **Persuratan → Pengguna & pejabat → Tambah**, mengisi surel, nama, jabatan, bagian, wewenang, dan (opsional) gambar tanda tangan. Pegawai lalu membuka halaman masuk panel → **Aktivasi akun**, mengisi surel terdaftar, dan membuat sandi lewat tautan yang dikirim ke surel. Admin juga bisa memakai aksi **Kirim tautan aktivasi**.
- **Daftar sendiri.** Bila admin mengisi **Domain surel pendaftaran** di **Pengaturan persuratan**, halaman masuk menampilkan **Daftar akun**. Pegawai mendaftar dengan surel perusahaan; admin menyetujui di **Pendaftaran akun pegawai** (aksi **Setujui pendaftaran terpilih**), lalu pegawai bisa masuk dengan sandi yang dibuatnya.

Pegawai masuk di panel admin (`/admin/`) dengan surel sebagai nama pengguna.

<!-- akhir sisip -->

## Urutan kerja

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

Buka **Persuratan → Tambah Data**.

1. Pilih **Kategori Dokumen**, lalu **Jenis Surat**. Isian khusus jenis itu (misalnya tabel rincian, tanggal acara, daftar peserta) muncul di bagian **Isian**.
2. Isi **Bagian**, **Sifat surat**, **Klasifikasi**, dan **Kop surat (PT)** usulan. **No. surat masuk** diisi bila surat ini membalas surat masuk.
3. Pilih **Judul/Hal/Tentang** dari daftar jenis surat, atau pilih **Lainnya (isi manual)** lalu ketik sendiri.
4. Isi **Ditujukan kepada**, **Jabatan tujuan**, **Lampiran**, dan **Alamat lengkap** (alamat untuk arsip; surat memakai *di- Tempat*).
5. Tulis **Isi Surat**. Tombol **Isian** di editor menyisipkan data otomatis, misalnya nomor, tanggal, nama penanda tangan, atau isian khusus.
6. Pilih **Penanda Tangan**. Pilih **PLH** bila penanda tangan bertindak sebagai pelaksana harian, lalu pilih pejabat yang digantikan. **Penanda Tangan 2** untuk tanda tangan berdampingan.
7. Isi **Daftar Tembusan** dan **Daftar Undangan** (satu per baris) bila perlu.
8. Susun **Jalur Persetujuan**: pilih **Jalur Baku** untuk mengisi otomatis, atau pilih penyetuju satu per satu lalu klik **+**. Urutkan dengan ↑ ↓; penanda tangan otomatis menjadi tahap akhir.
9. Isi **Kata kunci** dan unggah **Lampiran (.pdf)**; lampiran PDF digabung di belakang surat.
10. Klik **💾 Draft**, lalu **👁 Preview**. Periksa PDF, lalu klik **➤ Kirim**.

Surat yang Anda buat ada di **Surat Saya** (cari nomor/hal/kata kunci, saring status, urutkan).

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#174-memeriksa-dan-menandatangani -->

### 17.4 Memeriksa dan menandatangani

Buka **Persuratan → Persetujuan**. Tab **Menunggu Saya** berisi surat yang sedang giliran Anda; tab **Riwayat** berisi keputusan Anda sebelumnya.

1. Klik nomor agenda untuk membuka detail. Periksa data, **Isi surat**, lampiran, atau klik **👁 Preview**.
2. Di **Keputusan Persetujuan**, pilih **Setuju**, **Kembalikan untuk revisi**, atau **Tolak**. **Catatan** wajib untuk revisi dan tolak.
3. Klik **Simpan keputusan**.

Penanda tangan wajib punya gambar tanda tangan. Bila belum ada, unggah langsung di kotak **Unggah TTD** pada halaman detail, atau di **Profil & tanda tangan**.

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#175-memperbaiki-surat-yang-direvisi -->

### 17.5 Memperbaiki surat yang direvisi

1. Buka **Surat Saya**, pilih surat berstatus **Revisi**, lalu klik **✎ Edit Dokumen**. Catatan peminta revisi tampil di atas formulir.
2. Perbaiki isian, klik **💾 Draft** dan **👁 Preview**.
3. Di **Kirim ulang setelah revisi**, pilih **Lanjutkan dari peminta revisi** (persetujuan pemeriksa sebelumnya tetap berlaku) atau **Mulai ulang dari pemeriksa pertama**. Bila urutan atau orang di jalur sebelum peminta revisi diubah, sistem otomatis mengulang dari awal. Penanda tangan selalu menandatangani ulang.
4. Klik **➤ Kirim**.

Tabel **Riwayat revisi** di halaman detail mencatat siapa meminta revisi, catatannya, waktu kirim ulang, dan hasilnya (**Diterima** atau **Ditolak**).

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#176-menerbitkan-document-control -->

### 17.6 Menerbitkan (Document Control)

Buka **Persuratan → Antrean Terbit**, lalu klik surat.

1. Periksa **Nomor Surat** usulan (mengikuti format di **Pengaturan persuratan**, berurutan per kop per tahun) atau ketik nomor manual.
2. Isi **Tanggal Surat** dan pilih **Kop final**.
3. Bila perlu, buka **Edit akhir isi surat** untuk koreksi kecil.
4. Klik **Terbitkan dokumen**. PDF final bisa dibuka lewat **Lihat PDF Final**.

Bila surat belum layak terbit, isi catatan lalu klik **Kembalikan untuk revisi**.

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#177-verifikasi-keaslian -->

### 17.7 Verifikasi keaslian

Setiap PDF final memuat kode QR menuju halaman verifikasi di portal (`/portal/persuratan/verifikasi/…`). Halaman itu menampilkan nomor, tanggal, jenis, penerbit, penanda tangan, dan sidik PDF. Perihal surat berklasifikasi selain *Biasa* tidak ditampilkan.

<!-- akhir sisip -->

<!-- sisip: 70-persuratan.md#179-pertanyaan-umum -->

### 17.9 Pertanyaan umum

**Tombol Kirim tidak aktif.** Klik **👁 Preview** dulu. Setiap perubahan isi setelah preview mewajibkan preview ulang.

**Penanda tangan tidak muncul di daftar.** Pejabat itu belum ditandai **Pemeriksa / penanda tangan** atau tidak aktif. Minta Administrator memeriksa **Pengguna & pejabat**.

**Nomor surat sudah dipakai.** Nomor manual harus unik. Kosongkan kolom agar sistem memberi nomor otomatis berikutnya.

**Tautan aktivasi tidak sampai.** Pastikan surel sudah didaftarkan admin, periksa folder spam, lalu minta lagi di **Aktivasi akun**.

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

## Bila ada kendala

- **Menu atau tombol yang disebut di buku ini tidak ada di layar Anda.** Peran atau wewenang pejabat Anda memang tidak memerlukannya (lihat **Batas akses** di atas). Minta Administrator menambahkan wewenang yang sesuai.
- **Lupa kata sandi.** Minta tautan baru lewat **Aktivasi akun** bila akun belum pernah diaktifkan, atau hubungi superuser SimLahan.
- **Ringkasan peran di dalam aplikasi.** Isi bagian *Ringkasan peran* di atas juga bisa dibuka kapan saja lewat **Panduan peran** (`/akun/panduan/`).
