# Cakupan kandidat native

Dokumen ini membedakan **kode yang tersedia**, **pemeriksaan otomatis yang telah berjalan**, dan **penerimaan pengguna yang belum berjalan**. Keberhasilan katalog untuk suatu role bukan bukti seluruh proses bisnis role itu sudah diuji di perangkat.

## Modul dan kontrol

| Area | Implementasi kandidat | Batas verifikasi |
| --- | --- | --- |
| Login, OTP, refresh, password, logout | Input native, token mobile tersendiri, rotasi refresh, pemisahan akun/server | API, batas percobaan bersama, pencabutan kredensial dan isolasi sesi diuji; UI perangkat/OTP email produksi belum |
| Leasing, pengadaan, alokasi, aset, dokumen, operasi, persuratan, kawasan | Katalog resource menurut izin; daftar/pencarian/halaman, form native, inline, validasi, draf, aksi terdaftar | Semua resource yang dapat ditambah diuji menghasilkan schema; UAT tiap jenis record belum |
| Pengadaan tanah | Scope unit/proyek, serializer dan aturan milestone/Satgas, pembatasan penilaian final | Tes scope, form, penilaian final, dan 17 katalog role lolos; seluruh alur proyek nyata belum |
| Portal pemohon/investor | Profil, permohonan, investasi, tagihan, bukti bayar, tindakan dan alur portal menjadi form native | Kepemilikan record, simpan profil dengan CSRF, serta penerimaan versi penawaran investasi diuji; rangkaian permohonan lengkap belum |
| Dokumen/tanda tangan | Field berkas, unduhan private, proses server, tanda tangan jari menjadi PNG | Widget/otorisasi unduhan diuji; tanda tangan legal end-to-end dan perangkat belum |
| Laporan kegiatan | Jenis laporan bersyarat, Komsos/warga baru/sikap, temuan ilegal, patroli, temuan, bibit, SMART, foto majemuk, suara, GPS | Schema dan transformasi payload kedua platform diuji; semua variasi laporan dengan lampiran nyata belum |
| Absensi/izin | Form native masuk/pulang/izin dan keputusan izin | Service lama dipakai; GPS/foto/penolakan izin perangkat belum |
| Tugas | Daftar, detail resource, tombol transisi dari aturan server, catatan/foto/lokasi | Transisi mulai dan penolakan transisi ulang diuji melalui API native |
| Laporan harian | Kirim, kotak masuk, rincian, pengembalian/revisi/delegasi/penutupan menurut status/role | Buka laporan dan pengembalian diuji; rantai revisi panjang perlu UAT |
| Persetujuan | Antrean izin, dampak, tugas, laporan/revisi; tindakan atau rincian native | Otorisasi service lama tetap berlaku; seluruh kombinasi atasan/bawahan perlu UAT |
| Chat/SOS/Live | Chat native, kanal, polling saat aktif; SOS dengan ID tetap; GPS foreground | API chat diuji; koneksi putus, sensor/perangkat, penanganan SOS dan penghentian Live perlu UAT |
| Offline | Draf terenkripsi, antrean laporan yang aman untuk retry, lampiran lokal, kirim per item, hapus dengan konfirmasi | Kontrak ID/payload diuji; putus jaringan setelah commit dan reboot perangkat perlu UAT |
| Panorama 360° | Galeri sesuai izin, pintasan peta/lampiran private; renderer OpenGL ES Android dan Metal iOS, geser/cubit/zoom/reset, berkas asli, decode tekstur terbatas | Build serta tes decode/GPU iPhone lulus CI; rendering/interaksi GPU pada perangkat fisik tetap perlu UAT |
| Peta | osmdroid/MapKit; titik, garis, polygon, bentuk majemuk, tambah/edit/hapus lubang, ukur jarak/luas, warna tematik, GPS, baca GeoJSON dan peta pada data baca saja | WGS84, topologi, pemeliharaan lubang, dan penampilan titik awal diuji; interaksi pada data nyata perlu UAT perangkat |
| Peta kawasan & LoI | Layar peta native dari `screen` = `kawasan-map`: ketuk/cari/saring lot, pilih beberapa lot, panel rincian, KML, lapisan petugas; formulir bertahap (`steps`), tindakan samping (`extras`), draf, ringkasan, dan galat per langkah | Isi layar dan formulir diuji dari kontrak bersama `mobile/contracts/kawasan-screen.json` dan `loi-form.json` di server, Android, dan iOS; kiriman LoI dengan berkas nyata perlu UAT perangkat |
| Peta tematik & pembanding citra | Pemilih peta dasar XYZ/TMS, overlay XYZ/WMS 1.1.1 EPSG:3857, pilihan beberapa lapisan GeoJSON, pembatas citra sebelum/sesudah dalam satu peta native | Kontrak XYZ/WMS kedua platform, metadata serta izin backend diuji; penyedia ubin, transparansi dan interaksi pada data produksi perlu UAT |
| Grafik | Tren dukungan, kegiatan/poin harian atau mingguan, profil kinerja; pemilihan tanggal/indikator dan filter periode/wilayah | Transformasi angka, pengabaian nilai kosong, serta agregasi mingguan diuji. Sumber dan batas data tetap mengikuti API asli |
| OCR/analisis dokumen/foto/asisten | Form native dan hasil JSON API server; layanan AI/OCR asli yang melakukan pemrosesan | Ketersediaan API key, provider, quota, dan hasil produksi belum diuji |
| Impor bidang/uji PLTS | Pratinjau native, pilihan baris eksplisit, berkas dipertahankan untuk tahap terapkan | Alur API impor bidang diuji; UI, data penguasaan dan variasi berkas perlu UAT |
| Analisis satelit | Pilihan wilayah melalui peta native diubah menjadi bbox; API asli memeriksa luas dan kuota | Kontrak bbox kedua platform diuji; provider/hasil citra produksi belum |
| Rekap/ekspor | Rekap Excel, ekspor peringkat/tiket/uji PLTS, hasil aksi/unduhan server | Rekap Excel → tiket unduhan milik pengguna diuji |

Adapter workflow mengubah HTML **di server** menjadi metadata form, tabel, paragraf, dan tautan. Klien menggambar kontrol native; skrip halaman tidak dijalankan. Karena itu kesamaan sumber backend tidak boleh dianggap otomatis menjamin kesamaan seluruh interaksi web.

## Verifikasi dan batas penggunaan

- Pembanding citra, grafik, serta pemilihan lapisan sudah memiliki implementasi native. Uji data representatif, filter, pemilihan citra, koneksi penyedia, dan cakupan role sebelum menerima kesetaraannya dengan proses web instansi.
- Peta offline lengkap, push notification APNs/FCM, serta pelacakan GPS di background tidak tersedia. Live yang tersedia berjalan saat layar aktif; fitur tambahan tersebut memerlukan implementasi tersendiri bila dibutuhkan.
- Penyuntingan lubang dan pengukuran native tersedia pada source terbaru. Verifikasi interaksi peta, akurasi yang diperlukan instansi, dan data representatif dalam UAT perangkat.
- Editor mencakup Point, MultiPoint, LineString, MultiLineString, Polygon dan MultiPolygon. GeometryCollection dapat ditampilkan, tetapi belum memiliki editor koleksi campuran. Provider peta memerlukan URL HTTPS tanpa user/password dalam URL; WMS yang didukung adalah 1.1.1 EPSG:3857.
- Viewer tematik membatasi gabungan lapisan pada 25.000 objek dan menampilkan pesan untuk mempersempit pilihan bila batas terlampaui. Ia tidak memotong data diam-diam; API lapisan asli juga mempunyai batasnya sendiri.
- Audit seluruh custom action/API pengadaan, pembayaran, invoice, dokumen, dan proses lain terhadap skenario operasional instansi. Katalog/form generik tidak membuktikan seluruh custom action sudah memiliki pintasan native khusus.
- Build/test SwiftUI dan UI Android sudah lulus pada kandidat dasar. Penambahan fitur berikutnya harus lulus CI juga; UAT seluruh alur, sensor, peta dan GPU pada perangkat kedua platform masih diperlukan.

UAT dan audit proses masih terbuka. Kandidat belum boleh disebut “100% seluruh fitur tercakup”, “tanpa error”, atau “siap publik” berdasarkan kelulusan build saja.

## Penerimaan per role

API katalog diuji terhadap seluruh 17 anggota `utils.group_permissions.UserGroup`. Role portal pemohon/investor diuji terpisah dari grup petugas.

| Kelompok role | Skenario penerimaan yang wajib dicoba pada kedua aplikasi |
| --- | --- |
| 7 role inti leasing (`SELAILIJA` sampai `PAAKAYTTAJA`) | Menu/field sesuai izin, pencarian, kontak, sewa, tagihan, dokumen, aksi khusus; pembatasan data/field antarrole |
| Pelaksana pengadaan | Proyek, bidang, pihak berhak, dokumen, seluruh milestone dan hasil/ekspor |
| Satgas pengadaan | Hanya proyek/unit serta milestone/field yang menjadi tugasnya; penolakan akses milestone lain |
| Penilai | Penilaian, lampiran, finalisasi dan penolakan perubahan penilaian final |
| Instansi pemohon | Cakupan proyek yang diizinkan, melihat progres/dokumen, penolakan data unit lain |
| Petugas alokasi / tim verifikasi | Pemeriksaan permohonan, penilaian, kelengkapan, keputusan, invoice dan bukti bayar |
| Petugas aset / hukum | Aset, bidang, kontrak, dokumen, tugas, proses legal, lampiran private |
| Petugas lapangan | Absensi, izin, semua subtype laporan, foto/suara/GPS, tugas, SOS, chat, offline |
| Koordinator wilayah | Semua cakupan wilayah, keputusan izin, verifikasi tugas/dampak, laporan harian berjenjang, penanganan SOS |
| Administrator/superuser | Pengaturan akses, kontrol field, audit, semua tindakan administratif yang memang diizinkan |
| Pemohon / investor | Pendaftaran/pemulihan, profil, permohonan, investasi, dokumen, pembayaran, tanda tangan; tidak dapat membaca milik pemohon lain |

Gunakan akun uji terpisah, data uji, dan lampiran nonproduksi. Catat versi app/backend, perangkat/OS, langkah, hasil yang diharapkan, hasil aktual, serta screenshot asli. Jangan mengisi kolom “lulus” sebelum alurnya benar-benar dijalankan.
