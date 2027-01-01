# Bab 17 – Persuratan (surat keluar internal)

Modul **Persuratan** dipakai untuk membuat surat keluar perusahaan dari template, mengirimnya melalui jalur pemeriksa berurutan, ditandatangani pejabat, lalu diberi nomor dan diterbitkan oleh **Document Control** sebagai PDF final ber-QR. Semua menu ada di **Panel admin → Persuratan**.

**Siapa memakai bab ini:**

| Peran | Yang boleh dilakukan |
|---|---|
| Staf Persuratan | Membuat dan mengirim surat. Bila ditunjuk pejabat (**Pemeriksa / penanda tangan**): memeriksa, meminta revisi, menolak, dan menandatangani. Bila ditandai **Document Control**: memberi nomor dan menerbitkan. |
| Administrator | Semua di atas, ditambah mengatur kategori, jenis & template, kop PT, pengguna & pejabat, jalur baku, format nomor, domain pendaftaran, dan menyetujui pendaftaran akun. Melihat semua surat. |

## 17.1 Alur surat

1. **Draf**: pembuat mengisi formulir dan menyimpan (**💾 Draft**).
2. **Preview**: pembuat membuka **👁 Preview** (PDF bertanda air *PRATINJAU*). Tombol **➤ Kirim** baru aktif setelah preview isi terbaru.
3. **Menunggu persetujuan**: pemeriksa 1, 2, dan seterusnya memutuskan bergiliran.
4. **Menunggu tanda tangan**: penanda tangan (dan penanda tangan 2 bila ada) menyetujui; gambar tanda tangan dibubuhkan otomatis.
5. **Menunggu Document Control**: Document Control memberi nomor surat, tanggal, kop final, lalu **Terbitkan dokumen**.
6. **Terbit**: PDF final tersimpan beserta sidik SHA-256, halaman *Lembar pengesahan elektronik*, dan kode QR verifikasi.

Bila seseorang memilih **Kembalikan untuk revisi**, surat kembali ke pembuat berstatus **Revisi** dengan catatannya. Bila memilih **Tolak**, surat berhenti (status **Ditolak**).

## 17.2 Akun persuratan

Ada dua cara mendapat akun:

- **Didaftarkan admin.** Administrator membuka **Persuratan → Pengguna & pejabat → Tambah**, mengisi surel, nama, jabatan, bagian, wewenang, dan (opsional) gambar tanda tangan. Pegawai lalu membuka halaman masuk panel → **Aktivasi akun**, mengisi surel terdaftar, dan membuat sandi lewat tautan yang dikirim ke surel. Admin juga bisa memakai aksi **Kirim tautan aktivasi**.
- **Daftar sendiri.** Bila admin mengisi **Domain surel pendaftaran** di **Pengaturan persuratan**, halaman masuk menampilkan **Daftar akun**. Pegawai mendaftar dengan surel perusahaan; admin menyetujui di **Pendaftaran akun pegawai** (aksi **Setujui pendaftaran terpilih**), lalu pegawai bisa masuk dengan sandi yang dibuatnya.

Pegawai masuk di panel admin (`/admin/`) dengan surel sebagai nama pengguna. Klik **Persuratan** di beranda panel untuk membuka halaman ini:

![Menu persuratan](gambar/persuratan/menu.png)

1. **Tambah Data** (nomor 1): membuat surat baru dari template jenis surat.
2. **Surat Saya** (nomor 2): draf, revisi, dan surat yang Anda buat.
3. **Persetujuan** (nomor 3): surat yang menunggu persetujuan atau tanda tangan Anda.
4. **Antrean Terbit** (nomor 4): surat siap terbit (hanya untuk Document Control). Angka merah menunjukkan jumlah surat yang menunggu.
5. **Semua Surat** (nomor 5): seluruh surat yang boleh Anda lihat, dengan pencarian dan saringan status.
6. **Profil & tanda tangan** (nomor 6): jabatan dan gambar tanda tangan Anda.

Keenam menu ini juga tampil sebagai tombol di atas setiap halaman persuratan.

## 17.3 Membuat surat

Buka **Persuratan → Tambah Data**. Nomor surat, tanggal surat, dan kop final belum diisi di sini; semuanya diisi Document Control saat surat diterbitkan.

**Data surat:**

![Formulir surat: data surat](gambar/persuratan/tulis-data.png)

1. Pilih **Kategori Dokumen** (nomor 1), lalu **Jenis surat** (nomor 2). Halaman dimuat ulang sebentar untuk menampilkan isian khusus jenis itu (misalnya tabel rincian, tanggal acara, daftar peserta) di bagian **Isian**. Isian yang sudah Anda ketik tetap ada.
2. Pilih **Sifat surat** (nomor 3) dan **Klasifikasi dokumen**, lalu **Kop surat (PT)** usulan (nomor 4). **Bagian** diisi nama bagian Anda.
3. Bila surat ini membalas surat masuk, isi **No. surat masuk** (nomor 5) dan tanggalnya.
4. Pilih **Judul/Hal/Tentang** (nomor 6) dari daftar jenis surat, atau pilih **Lainnya (isi manual)** lalu ketik sendiri di kotak di bawahnya.
5. Isi **Ditujukan kepada** (nomor 7), **Jabatan tujuan**, **Lampiran**, dan **Alamat lengkap** (alamat untuk arsip; surat memakai *di- Tempat*).

**Isi surat dan penanda tangan:**

![Formulir surat: isi dan penanda tangan](gambar/persuratan/tulis-isi.png)

6. Tulis **Isi Surat** di editor. Pilihan **+ Sisipkan isian…** (nomor 1) menyisipkan data otomatis, misalnya nomor, tanggal, nama penanda tangan, atau isian khusus jenis surat.
7. Pilih **Penanda Tangan** (nomor 2).
8. Di **Pelaksana Harian** (nomor 3), pilih **PLH** bila penanda tangan bertindak sebagai pelaksana harian, lalu pilih pejabat yang digantikan.
9. **Penanda Tangan 2** (nomor 4) diisi bila surat ditandatangani berdampingan oleh dua pejabat.

**Tembusan, jalur persetujuan, lampiran, dan kirim:**

![Formulir surat: jalur persetujuan dan tombol](gambar/persuratan/tulis-jalur.png)

10. Isi **Daftar Tembusan** (nomor 1) dan **Daftar Undangan** bila perlu, satu per baris.
11. Susun **Jalur Persetujuan**: pilih **Gunakan Jalur Baku** (nomor 2) untuk mengisi otomatis, atau pilih penyetuju satu per satu di **Pilih penyetuju** (nomor 3) lalu klik **+** (nomor 4). Urutkan dengan tombol ↑ ↓ di daftar yang muncul; penanda tangan otomatis menjadi tahap akhir.
12. Isi **Kata kunci** agar surat mudah dicari, lalu unggah **Lampiran (.pdf)** (nomor 5) bila ada; lampiran PDF digabung di belakang surat (maksimal 20 MB sekali kirim).
13. Klik **💾 Draft** (nomor 6) untuk menyimpan. Nomor agenda (misalnya `SRT-2026-00007`) tampil di atas formulir.
14. Klik **👁 Preview** (nomor 7) dan periksa PDF bertanda air *PRATINJAU*.
15. Klik **➤ Kirim** (nomor 8). Tombol ini baru aktif setelah preview isi terbaru.

**Surat Saya** berisi semua surat yang Anda buat:

![Surat Saya](gambar/persuratan/surat-saya.png)

1. **Cari** (nomor 1) nomor agenda, hal, tujuan, atau kata kunci.
2. Saring per **Status** (nomor 2) dan pilih **Urutan** (nomor 3), lalu klik **Terapkan**.
3. Klik **nomor agenda** (nomor 4) untuk membuka detail surat. Kolom **Status** menunjukkan posisi surat: Draf, Menunggu persetujuan, Revisi, Ditolak, Menunggu Document Control, atau Terbit.

## 17.4 Memeriksa dan menandatangani

Buka **Persuratan → Persetujuan**. Anda menerima surel setiap kali ada surat yang menunggu giliran Anda.

![Daftar persetujuan](gambar/persuratan/persetujuan.png)

1. Tab **Menunggu Saya** (nomor 1) berisi surat yang sedang giliran Anda.
2. Tab **Riwayat** (nomor 2) berisi keputusan Anda sebelumnya.
3. Klik **nomor agenda** (nomor 3) untuk membuka surat.

![Keputusan persetujuan](gambar/persuratan/keputusan.png)

1. Periksa data surat dan **Isi surat** di bagian bawah, atau klik **👁 Preview** (nomor 1) untuk melihat PDF beserta lampirannya.
2. Di **Keputusan Persetujuan**, pilih **Setuju**, **Kembalikan untuk revisi**, atau **Tolak** (nomor 2).
3. Tulis **Catatan** (nomor 3). Catatan wajib untuk revisi dan tolak.
4. Klik **Simpan keputusan** (nomor 4). Surat pindah ke tahap berikutnya.
5. **Alur persetujuan** (nomor 5) menunjukkan urutan pejabat, giliran saat ini, keputusan, waktu, dan catatan setiap tahap.

Penanda tangan wajib punya gambar tanda tangan. Bila belum ada, unggah langsung di kotak **Unggah TTD** pada halaman detail, atau di **Profil & tanda tangan**.

## 17.5 Memperbaiki surat yang direvisi

Anda menerima surel bila surat dikembalikan untuk revisi. Buka **Surat Saya**, lalu klik surat berstatus **Revisi**.

![Surat yang perlu direvisi](gambar/persuratan/revisi-detail.png)

1. Status **Revisi** (nomor 1) berarti surat menunggu perbaikan dari Anda.
2. Klik **✎ Edit Dokumen** (nomor 2).
3. Tabel **Riwayat revisi** (nomor 3) mencatat siapa meminta revisi, catatannya, waktu kirim ulang, dan hasilnya (**Diterima** atau **Ditolak**).

![Catatan revisi di formulir](gambar/persuratan/revisi-catatan.png)

4. Catatan peminta revisi tampil di atas formulir (nomor 1). Perbaiki isian yang diminta, mulai dari **Data surat** (nomor 2) sampai isi surat.

![Kirim ulang setelah revisi](gambar/persuratan/revisi-ubah.png)

5. Di **Kirim ulang setelah revisi** (nomor 1), pilih **Lanjutkan dari peminta revisi** (persetujuan pemeriksa sebelumnya tetap berlaku) atau **Mulai ulang dari pemeriksa pertama**. Bila urutan atau orang di jalur sebelum peminta revisi diubah, sistem otomatis mengulang dari awal. Penanda tangan selalu menandatangani ulang.
6. Klik **👁 Preview** (nomor 2) untuk memeriksa hasil perbaikan.
7. Klik **➤ Kirim** (nomor 3).

## 17.6 Menerbitkan (Document Control)

Menu ini hanya untuk pegawai yang ditandai **Document Control**.

![Antrean terbit](gambar/persuratan/antrean.png)

1. Buka **Antrean Terbit** (nomor 1). Isinya surat yang sudah disetujui dan ditandatangani.
2. Klik **nomor agenda** (nomor 2).

![Menerbitkan surat](gambar/persuratan/terbitkan.png)

1. Periksa **Nomor Surat** usulan (nomor 1). Nomor mengikuti format di **Pengaturan persuratan** dan berurutan per kop per tahun. Anda boleh mengetik nomor manual yang belum dipakai.
2. Isi **Tanggal Surat** (nomor 2) dan pilih **Kop final** (nomor 3).
3. Bila perlu koreksi kecil, buka **Edit akhir isi surat (opsional)** (nomor 4).
4. Klik **Terbitkan dokumen** (nomor 5).
5. Bila surat belum layak terbit, tulis catatan di **Kembalikan ke pembuat — catatan revisi** (nomor 6), lalu klik **Kembalikan untuk revisi** (nomor 7).

Setelah terbit, halaman surat menampilkan hasilnya:

![Surat terbit](gambar/persuratan/terbit.png)

1. Status **Terbit** (nomor 1).
2. **Nomor surat** resmi (nomor 2).
3. **Sidik PDF final** (nomor 3): kode SHA-256 berkas PDF.
4. **Lihat PDF Final** (nomor 4) mengunduh PDF final ber-QR untuk dikirim ke penerima.
5. **Halaman verifikasi** (nomor 5) membuka halaman cek keaslian di portal, sama dengan tujuan kode QR di surat.

## 17.7 Verifikasi keaslian

Setiap PDF final memuat kode QR menuju halaman verifikasi di portal (`/portal/persuratan/verifikasi/…`). Penerima surat cukup memindai QR dengan kamera HP, atau mengetik kode verifikasinya di portal (**Lainnya → Cek Dokumen**, [Bab 12.9](50-portal-publik.md#129-cek-keaslian-dokumen)); tidak perlu akun.

![Halaman verifikasi surat](gambar/persuratan/verifikasi.png)

1. Kotak hijau **Surat terdaftar dan sah** (nomor 1) berarti surat benar diterbitkan lewat SimLahan.
2. Data surat (nomor 2): nomor, tanggal, jenis, hal, penerbit, penanda tangan, tanggal terbit, dan sidik PDF. Cocokkan dengan surat yang diterima. Perihal surat berklasifikasi selain *Biasa / terbuka* tidak ditampilkan.

Bila sidik PDF di halaman ini berbeda dengan berkas yang Anda terima, berkas itu sudah diubah setelah terbit.

## 17.8 Profil dan tanda tangan

Penanda tangan wajib punya gambar tanda tangan sebelum bisa menyetujui. Buka **Persuratan → Profil & tanda tangan**.

![Profil dan tanda tangan](gambar/persuratan/profil.png)

1. **Ganti sandi** (nomor 1) membuka halaman ganti kata sandi ([Bab 2.8](02-dasar-penggunaan.md#28-mengganti-kata-sandi)).
2. Isi **Nama pada tanda tangan** (nomor 2).
3. Pilih **Gambar tanda tangan** (nomor 3): PNG atau JPG, maksimal 2 MB. Pakai tanda tangan di kertas putih yang difoto atau dipindai dengan latar bersih.
4. Klik **Simpan tanda tangan** (nomor 4).

## 17.9 Pengaturan (Administrator)

- **Pengaturan persuratan**: domain surel pendaftaran, format nomor (penanda `{urut}`, `{kode_jenis}`, `{kop}`, `{bagian}`, `{bulan}`, `{bulan_romawi}`, `{tahun}`), jumlah digit urut, batas ukuran lampiran, wajib preview sebelum kirim, dan template umum.
- **Kategori surat** dan **Jenis surat**: kode, nama, tata letak (*Surat* atau *Naskah*), daftar pilihan hal, template isi (bisa diimpor dari .docx), dan isian khusus. Tombol **Pasang dari bawaan** memasang 17 jenis surat siap pakai; aksi **Pasang ulang dari bawaan** mengembalikan jenis bawaan ke template aslinya.
- **Kop surat (PT)**: nama, alamat, kontak, NIB, NPWP, rekening, serta gambar kop atas dan bawah.
- **Pengguna & pejabat**: wewenang **Pemeriksa / penanda tangan** dan **Document Control**, gambar tanda tangan.
- **Jalur persetujuan baku**: jalur per kode jenis surat (pemeriksa berurutan + penanda tangan).

## 17.10 Pertanyaan umum

**Tombol Kirim tidak aktif.** Klik **👁 Preview** dulu. Setiap perubahan isi setelah preview mewajibkan preview ulang.

**Penanda tangan tidak muncul di daftar.** Pejabat itu belum ditandai **Pemeriksa / penanda tangan** atau tidak aktif. Minta Administrator memeriksa **Pengguna & pejabat**.

**Nomor surat sudah dipakai.** Nomor manual harus unik. Kosongkan kolom agar sistem memberi nomor otomatis berikutnya.

**Tautan aktivasi tidak sampai.** Pastikan surel sudah didaftarkan admin, periksa folder spam, lalu minta lagi di **Aktivasi akun**.
