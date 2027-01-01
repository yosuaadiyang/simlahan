# Panduan SimLahan Native

Cara memakai aplikasi, dari masuk sampai mengirim laporan, ada di [Bab 19 buku panduan](../docs/panduan/72-aplikasi-hp.md). Berkas ini hanya memuat hal yang tidak dibahas di sana, untuk tim pengembang, pengujian, dan pengguna alat peta.

## Kontrol yang perlu diketahui penguji

- Layar data, pusat komando, dan halaman portal disusun server sebagai blok siap tampil; aplikasi menggambarnya dengan komponen sistem. Menu, kolom, dan tombol yang muncul selalu mengikuti izin akun di server.
- Formulir terbuka sebagai lembar. Isian yang berubah disimpan sebagai draf terenkripsi saat aplikasi ditinggalkan atau pengguna memilih **Simpan draf**; kata sandi dan lampiran tidak ikut.
- Hanya laporan kegiatan, uji tanah, dan SOS yang masuk antrean saat jaringan putus. ID laporan tetap sama saat dikirim ulang agar tidak ganda. Bila satu laporan ditolak validasi, laporan lain tetap bisa dikirim sendiri-sendiri.
- Token kedaluwarsa tidak menghapus draf atau antrean; keluar akun menghapus keduanya.
- Lampiran private diperiksa ulang oleh server dan tiket unduhannya sementara; ulangi unduhan bila kedaluwarsa.
- Kolom **Tanda tangan** digambar dengan jari. Gambar tanda tangan surat disimpan di **Profil & tanda tangan** dan dibubuhkan server saat penanda tangan menyetujui.
- Patroli Taman Buru: jarak diisi dalam **meter**; berkas SMART bisa dilampirkan.
- Peta 3D kawasan hanya ada di panel admin web.

## Menggambar bidang bertingkat

1. Untuk beberapa bidang atau jalur, buka menu titik tiga, pilih **Tambah bagian**, lalu pilih bagian yang diedit.
2. Pada bidang, pilih **Tepi luar** atau **Lubang**. **Tambah lubang** menggambar area yang dikecualikan di dalam batas; **Hapus lubang** melepasnya.
3. Lengkapi semua batas sebelum menekan **Gunakan**. Batas yang bersilangan atau lubang di luar bidang ditolak saat disimpan.

## Administrator

1. Pastikan API mobile terpasang dan HTTPS/email/penyimpanan private sehat sebelum merilis versi baru ke Google Play/App Store.
2. Atur grup, permission model/field, unit dan Korwil melalui mekanisme administrasi sistem.
3. Uji dengan akun role bersangkutan. Hak administrator tidak dapat dijadikan bukti bahwa role lain bekerja benar.
4. Hindari mengubah status proses melalui edit data umum bila sistem menyediakan tombol transisi khusus. Aturan serializer pengadaan dan service proses tetap berlaku.
5. Gunakan pemeriksaan penerimaan pada COVERAGE sebelum memperbolehkan penggunaan produksi.

## Menjelajahi foto 360°

1. Masuk menggunakan akun yang memiliki izin melihat foto situs 360°.
2. Buka **Lapangan → Foto 360°**, atau lapisan **Foto360** pada daftar peta.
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
