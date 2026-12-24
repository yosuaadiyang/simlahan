# Panduan SimLahan Native

Panduan pengguna lengkap bergambar untuk aplikasi HP ada di [Bab 19 buku panduan](../docs/panduan/72-aplikasi-hp.md). Berkas ini merangkum kontrol aplikasi native untuk tim pengembang dan pengujian.

## Mulai menggunakan

1. Pasang **SimLahan** dari Google Play (Android 8.0 atau lebih baru) atau App Store (iOS/iPadOS 17 atau lebih baru). Build uji (APK/TestFlight) hanya untuk tim pengembang.
2. Buka **SimLahan**. Jika alamat server perlu diubah, buka **Pengaturan koneksi** di layar masuk dan isi `https://rempang.ptijs.web.id`, kemudian **Simpan alamat**.
3. Masukkan nama pengguna/surel dan password akun sistem. Tekan **Masuk**.
4. Jika diminta OTP, buka surel akun, masukkan kode yang masih berlaku, kemudian tekan **Verifikasi & masuk**. Jika kode kedaluwarsa atau ingin memakai akun lain, tekan **Ulangi login**, masukkan kembali nama pengguna dan sandi untuk meminta kode baru. Jangan bagikan kode kepada orang lain.
5. Menu yang muncul mengikuti izin akun dari server. Menu yang tidak terlihat perlu diperiksa administrator; memasang aplikasi tidak menambah hak akses.

## Mengenali menu

| Menu | Kegunaan |
| --- | --- |
| Beranda | Modul yang diizinkan dan pintasan alur sistem |
| Data | Mencari, melihat, menambah, dan mengubah data sesuai izin |
| Lapangan | Modul lapangan dan Pusat komando untuk akun yang berhak |
| Akun | Alamat server, identitas akun, password, keluar |

## Melihat dan mengisi data

1. Pilih modul, misalnya pengadaan, aset, operasi, dokumen, persuratan, atau Kerja Sama Kawasan.
2. Gunakan pencarian; data berikutnya dimuat sendiri saat daftar digulir ke bawah. Tarik daftar ke bawah untuk memuat ulang. Pencarian hanya menampilkan data dalam cakupan akun.
3. Pilih record untuk melihat detail. Akun baca saja tidak memperoleh tombol simpan/hapus.
4. Untuk menambah record, gunakan **+ Tambah** (iPhone: **+** di kanan atas) bila tersedia. Isi kolom bertanda `*`. Kolom pilihan dapat dibuka lalu dicari; beberapa kolom memperbolehkan lebih dari satu pilihan.
5. Gunakan pemilih tanggal/waktu untuk kolom tanggal. Periksa zona waktu perangkat dan waktu laporan sebelum dikirim.
6. Gunakan **Tambah** pada bagian data terkait bila tersedia. Jangan mengganti ID tersembunyi atau mengisi data milik wilayah lain.
7. Untuk lampiran, pilih berkas atau kamera. Laporan kegiatan mendukung hingga lima foto. Lepaskan berkas bila salah memilih. Ikuti batas ukuran/format yang ditetapkan server.
8. Tekan **Simpan** di kanan atas. Jika ada pesan merah, perbaiki kolom yang ditandai dan kirim lagi. Penolakan server tidak berarti data berhasil tersimpan.
9. Gunakan **Simpan draf di perangkat** (Android: menu titik tiga; iPhone: bagian bawah formulir) bila ingin melanjutkan nanti. Draf disimpan pada akun/perangkat ini; lampiran form record tidak ikut menjadi draf otomatis.

## Persuratan dan Kerja Sama Kawasan

1. Akun yang memakai persuratan melihat **Surat saya**, **Persetujuan surat**, dan **Tulis surat** di Beranda. Buka surat untuk membaca jalur pemeriksa, lalu pilih **Setuju**, **Revisi**, atau **Tolak** dengan catatan saat giliran Anda. Preview dan PDF final terbuka sebagai unduhan.
2. Gambar tanda tangan disimpan di **Profil & tanda tangan** dan dibubuhkan server saat penanda tangan menyetujui.
3. Akun Kerja Sama Kawasan melihat **Papan permohonan kawasan**, **Tugas tim kawasan**, dan **Rekap kawasan**. Lot, zona, register perusahaan, dan surat lot ada di menu Data. Peta 3D kawasan hanya tersedia di panel admin web.
4. **Peta kawasan** (tamu dan investor) serta **Ruang kerja kawasan** (petugas) adalah layar native sejak 1.0.7: ketuk lot, saring menurut warna dan zona, pilih beberapa lot, unduh KML, lalu ajukan LoI dalam lima langkah. Draf LoI disimpan terenkripsi di perangkat setiap pindah langkah, tanpa kata sandi dan lampiran.

## Petugas lapangan / operasi

1. Buka **Pusat komando** dari menu yang disediakan akun.
2. Untuk absensi, pilih **Absen masuk/pulang**, tentukan lokasi, tambahkan foto bila wajib, lalu kirim. Absensi memerlukan koneksi dan validasi server.
3. Untuk kegiatan, pilih **Laporan kegiatan** lalu jenis kegiatan. Kolom tambahan berubah mengikuti jenis laporan.
4. Isi narasi, waktu, Korwil, lokasi, tugas/warga terkait, foto dan rekaman suara bila diperlukan. Untuk Komsos, tambahkan warga baru satu per satu; daftar warga terkait dapat dicari. Perubahan sikap memerlukan izin yang sesuai.
5. Untuk patroli Taman Buru, isi rute, jarak **dalam meter**, temuan, bibit, dan kondisi patroli. Berkas SMART dapat dilampirkan. Periksa lagi titik GPS dan setiap item sebelum menyimpan.
6. Untuk uji tanah, isi hasil pengukuran dan titik pengambilan sampel. Jangan mengubah satuan dari label form.
7. Buka daftar tugas/SOS/persetujuan izin. Tombol tindakan yang disediakan server membuka form konfirmasi native. Isi catatan/bukti, kemudian kirim. Server tetap memeriksa kewenangan dan status terakhir.
8. Chat tim: pilih kanal, tulis pesan, tekan **Kirim**. Pembaruan berlangsung saat layar chat aktif dan jaringan tersedia.

## Lokasi dan peta

1. Tekan **pilih di peta** pada kolom lokasi/batas bidang.
2. Untuk titik, ketuk lokasi atau **GPS saya**. Jika izin ditolak, pilih titik manual atau ubah izin di pengaturan perangkat.
3. Untuk garis/polygon, ketuk titik berurutan; gunakan **Urungkan titik** bila salah. Periksa bidang sebelum **Gunakan**.
4. Untuk beberapa bidang/jalur, pilih bagian yang diedit. Pada bidang, pilih **Tepi luar** atau **Lubang**; gunakan **Tambah lubang** untuk menggambar area yang dikecualikan di dalam batas, dan **Hapus lubang** untuk melepasnya. Bagian lainnya tetap disimpan. Lengkapi semua batas sebelum menekan **Gunakan**.
5. Peta baca saja menyediakan **Ukur jarak**: ketuk titik berurutan, lalu baca perkiraan jaraknya; **Urungkan/Ukur ulang** mengoreksi pengukuran. **GPS saya** membawa peta ke lokasi perangkat. **Kosongkan** tersedia untuk kolom lokasi yang tidak wajib. Ketersediaan tile membutuhkan jaringan; ini bukan peta offline lengkap.
6. Luas/jarak di peta adalah perkiraan. Batas yang bersilangan atau lubang di luar bidang ditolak saat disimpan; perbaiki bagian yang ditandai.
7. **Bagikan posisi Live** mengirim lokasi selama layar komando aktif. Matikan toggle untuk berhenti. Aplikasi juga menghentikan pembaruan ketika layar ditinggalkan/aplikasi masuk background; posisi terakhir di server mengikuti masa kedaluwarsa sistem jika permintaan berhenti tidak sampai.

## Saat jaringan putus

1. Hanya form yang ditandai aman untuk antrean—laporan kegiatan, uji tanah, dan SOS—yang disimpan setelah pengiriman gagal karena jaringan. Pembayaran, persetujuan, absensi, dan perubahan data umum tidak dikirim ulang otomatis.
2. Pesan **belum terkirim** berarti server belum dikonfirmasi menerima laporan. Buka Pusat komando untuk melihat antrean.
3. Setelah jaringan tersedia, kirim satu laporan (**Kirim laporan ini**; iPhone: geser laporan ke kiri lalu **Kirim**) atau semuanya (**Kirim semua**; iPhone: **Kirim semua antrean**). ID laporan tetap sama saat pengiriman ulang untuk mencegah duplikasi.
4. Jika satu item ditolak validasi server, item lain dapat dikirim satu per satu. Periksa pesan kesalahan; jangan menganggap seluruh antrean berhasil.
5. **Hapus** memerlukan konfirmasi dan membuang laporan serta lampiran lokalnya. Bila perlu, isi ulang laporan yang diperbaiki.
6. **SOS yang berada dalam antrean belum terkirim**. Segera hubungi koordinator/nomor darurat melalui sarana lain jika jaringan tidak tersedia.
7. Jangan keluar akun atau menghapus aplikasi sebelum antrean terkirim. Keluar akun menghapus sesi, draf, dan antrean lokal akun tersebut setelah konfirmasi. Token kedaluwarsa tidak menghapus draf/antrean; masuk kembali ke akun dan server yang sama.

## Koordinator, pemeriksa, dan approver

1. Buka daftar yang masuk cakupan role/wilayah Anda.
2. Periksa detail, bukti, dan status terakhir sebelum bertindak.
3. Pilih tindakan yang ditampilkan: misalnya mulai/lapor/verifikasi/kembalikan tugas, penanganan SOS, atau keputusan izin.
4. Untuk proses dokumen/alokasi khusus, buka **Lampiran & proses terkait**. Form dan tombol server ditampilkan sebagai kontrol native.
5. Isi alasan/catatan bila diminta, lalu konfirmasi. Jika server menolak karena status berubah atau izin tidak cukup, muat ulang data dan periksa kewenangan dengan administrator.

## Pemohon / investor

1. Masuk menggunakan akun pemohon yang sudah terdaftar. Gunakan pintasan portal pada layar masuk untuk alur pendaftaran/pemulihan akun yang disediakan sistem.
2. Buka **Profil pemohon**, periksa identitas, dan simpan perbaikan.
3. Buka **Permohonan saya** atau **Permintaan investasi**. Pilih record atau tambah permohonan bila diizinkan.
4. Lengkapi isian, lampiran, dan langkah portal terkait. Ikuti pesan validasi; status permohonan menentukan apakah masih dapat diedit/diajukan/dibatalkan.
5. Buka **Tagihan & bukti bayar**, unggah bukti ke tagihan yang tepat, lalu tunggu verifikasi petugas.
6. Untuk penawaran investasi, baca detail sebelum **Terima/Tolak**; isi alasan bila diminta.
7. Anda hanya dapat mengakses data milik akun pemohon tersebut. Menu administrasi petugas tidak tersedia bagi akun pemohon.

## Administrator

1. Pastikan API mobile terpasang dan HTTPS/email/penyimpanan private sehat sebelum merilis versi baru ke Google Play/App Store.
2. Atur grup, permission model/field, unit dan Korwil melalui mekanisme administrasi sistem.
3. Uji dengan akun role bersangkutan. Hak administrator tidak dapat dijadikan bukti bahwa role lain bekerja benar.
4. Hindari mengubah status proses melalui edit data umum bila sistem menyediakan tombol transisi khusus. Aturan serializer pengadaan dan service proses tetap berlaku.
5. Gunakan pemeriksaan penerimaan pada COVERAGE sebelum memperbolehkan penggunaan produksi.

## Unduhan, tanda tangan, dan akun

- Lampiran private diperiksa ulang oleh server. Tiket unduhan sementara terikat akun; buat ulang unduhan bila kedaluwarsa. Gunakan share hanya ke aplikasi/penerima yang sesuai.
- Kolom **Tanda tangan** dapat digambar dengan jari. Periksa gambar sebelum mengirim. Jangan menandatangani atas nama orang lain.
- Untuk mengganti password, isi password lama, password baru, dan pengulangan. Sesi lama dicabut setelah berhasil.
- Jika aplikasi menampilkan API tidak ditemukan, minta administrator memeriksa versi backend dan alamat server.
- Jika unggahan/unduhan ditolak, periksa format/ukuran, status proses, izin role, dan kondisi layanan pemindai berkas server.

- Hapus akun: **Akun → Hapus akun**, isi kata sandi dan alasan (opsional), lalu **Kunci & hapus** (iPhone: **Kunci & hapus akun**). Akun langsung dikunci dan penghapusan diselesaikan pengelola sistem.

CI menyertakan screenshot simulator iPhone untuk login dan koneksi pada artifact `ios-native-tests-…` untuk iOS 18 dan 26; screenshot toko ada di `mobile/store/screenshots/`.

## Menjelajahi foto 360°

1. Masuk menggunakan akun yang memiliki izin melihat foto situs 360°.
2. Buka **Pusat komando → Galeri foto 360°**, atau lapisan **Foto360** pada daftar peta.
3. Pilih **Lihat foto 360°** pada foto yang diinginkan. Pembukaan awal memerlukan koneksi server untuk memeriksa akses dan mengunduh foto.
4. Geser dengan jari untuk melihat sekeliling; cubit untuk memperbesar atau memperkecil. Tombol **Kiri**, **Kanan**, **+**, **−**, dan **Atur ulang** juga tersedia.
5. Tekan **Berkas asli** untuk menyimpan atau membagikan gambar asli, atau **Tutup** untuk kembali. Gunakan foto panorama equirectangular dengan rasio 2:1 agar hasil tampil sesuai.

## Peta tematik dan pembanding citra

1. Buka pintasan **Peta tematik** pada modul aset sesuai izin akun, lalu tekan **Buka peta & lapisan**.
2. Pilih peta dasar, misalnya OpenStreetMap atau citra satelit. Centang overlay citra dan lapisan data yang diperlukan, lalu tekan **Muat lapisan**. Pilihan lapisan tidak menambah hak akses.
3. Geser/cubit peta untuk menjelajah. Ketuk penanda untuk melihat keterangannya. Untuk mengganti filter status/kategori, tutup peta, isi form filter pada halaman terkait, terapkan, lalu buka petanya lagi.
4. Pada **Pembanding citra**, pilih citra **Kiri (sebelum)** dan **Kanan (sesudah)** pada form, lalu tekan **Bandingkan**. Tekan **Buka pembanding citra** pada hasilnya.
5. Geser pembatas untuk melihat bagian kiri/kanan. Kedua citra mengikuti pusat dan zoom yang sama. Nama sumber tercantum pada layar; gunakan **Tutup** untuk kembali.
6. Ubin memerlukan jaringan serta layanan penyedia yang aktif. Area kosong bukan bukti bahwa bidang atau citra tidak ada. Periksa koneksi/sumber; bila objek terlalu banyak, pilih lebih sedikit lapisan atau persempit filter.

## Membaca grafik dan kinerja

1. Buka **Pusat komando → Ringkasan wilayah** untuk tren dukungan, atau **Kinerja** untuk rincian pekerjaan.
2. Pada laporan yang menyediakan filter, pilih periode/wilayah lalu tekan tombol judul laporan untuk menampilkan hasil. Pilihan **Kinerja** meminta rincian grafik dari server.
3. Ketuk grafik atau gunakan pemilih tanggal/indikator di bawahnya. Nilai yang tampil mengikuti tanggal/indikator tersebut. Data yang kosong tidak dianggap bernilai nol.
4. Kegiatan dan poin ditampilkan harian untuk periode hingga 62 hari, lalu memakai agregasi mingguan dari server untuk periode lebih panjang. Periksa satuan `%`, kegiatan, atau poin pada grafik.
5. Nilai dan cakupan data mengikuti izin serta aturan perhitungan sistem. Gunakan rincian teks dan daftar di bawah grafik untuk memeriksa sumber hasil.
