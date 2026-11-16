# Paket screenshot untuk App Store dan Google Play

Screenshot dibuat dari kontrol native aplikasi versi terbaru dengan data contoh fiktif. Android memakai emulator dan instrumentation test. iOS memakai target `SimLahanCapture` dengan UI produksi yang sama, bundle ID terpisah, serta transport fixture yang menolak tindakan tulis. Target capture dan datanya tidak masuk ke APK/IPA rilis.

## Isi paket yang ditargetkan

| Folder | Ukuran PNG native | Jumlah |
| --- | --- | --- |
| `android-phone` | 1080 × 1920 | 8 |
| `android-tablet-7` | 1200 × 1920 | 8 |
| `android-tablet-10` | 1600 × 2560 | 8 |
| `ios-iphone-69` | 1320 × 2868 | 8 |
| `ios-ipad-13` | 2064 × 2752 | 8 |

Delapan layar: beranda sesuai peran, daftar aset, detail aset, pusat komando, laporan kegiatan, peta bidang, grafik wilayah, dan portal pemohon. Paket berisi layar utama yang mewakili penggunaan aplikasi; bukan bukti pengujian seluruh alur bisnis.

Selain screenshot, paket akhir menyalin aset branding yang sudah ada di repository: ikon Google Play 512 × 512, feature graphic Google Play 1024 × 500, dan ikon iOS 1024 × 1024.

## Mengambil hasil

Unduhan langsung tersedia pada branch `feat/mobile-native`: [ZIP screenshot](https://github.com/yosuaadiyang/simlahan/raw/refs/heads/feat/mobile-native/mobile/store/simlahan-store-screenshots.zip). Ekstrak semua isinya dan ikuti [petunjuk unggah](PANDUAN-UNGGAH.md). Galeri dapat dibuka dari `index.html` hasil ekstrak atau `README.md` di GitHub. Berkas `.zip.sha256` disediakan di sebelah ZIP untuk memeriksa integritas unduhan.

1. Buka workflow [Native store screenshots](https://github.com/yosuaadiyang/simlahan/actions/workflows/mobile-store-screenshots.yml), lalu pilih run yang selesai hijau.
2. Pada **Artifacts**, unduh `mobile-store-submission-screenshots` dan ekstrak ZIP.
3. Paket tunggal bernama `simlahan-store-screenshots.zip`. Di dalamnya ada folder tiap perangkat, `manifest.json`, checksum, keterangan gambar `captions-id.csv`, serta galeri `index.html`.
4. Hasil yang berhasil juga disimpan pada branch `feat/mobile-native` di `mobile/store/screenshots/`. Buka `README.md` untuk melihat gambar langsung di GitHub.

## Memasukkan ke store

1. **App Store Connect:** buka halaman versi aplikasi dan bagian screenshot. Pilih slot iPhone 6,9 inci untuk gambar `ios-iphone-69`, lalu slot iPad 13 inci untuk `ios-ipad-13`. Aplikasi mendukung iPhone dan iPad. Periksa kembali label slot serta ukuran yang diterima pada akun saat pengajuan.
2. **Google Play Console:** buka listing utama bahasa Indonesia dan bagian gambar/screenshot. Gunakan `android-phone` untuk ponsel serta folder tablet untuk kategorinya masing-masing. Ikon dan feature graphic berada di `branding/`.
3. Pertahankan urutan nama berkas `01`–`08`. Gunakan file PNG asli dari paket; jangan meregangkan, memotong kontrol, atau menambahkan tampilan fitur yang tidak ada.
4. Tinjau semua gambar ukuran penuh. Pastikan isi sesuai versi APK/IPA yang benar-benar akan diajukan, teks terbaca, data hanya contoh, serta tidak ada keyboard, dialog izin, atau pesan error yang menghalangi fitur.

## Bukti teknis dan batas verifikasi

Pipeline memeriksa jumlah, ukuran native, PNG RGB tanpa transparansi, gambar tidak kosong, kesamaan commit, dan hash berkas. Jika alpha awal seluruhnya opak, ekspor membuang kanal alpha tanpa mengubah satu pun piksel RGB atau dimensi; hash piksel disimpan dalam manifest.

Spesifikasi target mengikuti resolusi perangkat native yang dipakai. Referensi resmi: [Apple screenshot specifications](https://developer.apple.com/help/app-store-connect/reference/screenshot-specifications/) dan [Google preview assets](https://support.google.com/googleplay/android-developer/answer/9866151?hl=en). Kedua halaman ditolak jaringan Cloud saat penyiapan ini, sehingga ketentuan terbaru harus dikonfirmasi di console ketika pengajuan.

Screenshot tidak menjamin lolos review. Apple/Google juga memeriksa aplikasi bertanda tangan, fungsi backend, akses akun reviewer, privasi, penghapusan akun, permission, metadata, dan kebijakan yang berlaku. Ikuti [panduan rilis store](../RILIS-STORE.md) dan selesaikan pengujian aplikasi sebelum pengajuan publik.
