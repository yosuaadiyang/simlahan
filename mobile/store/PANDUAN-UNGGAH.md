# Memakai paket screenshot SimLahan

## 1. Buka dan periksa paket

1. Unduh `simlahan-store-screenshots.zip`, lalu ekstrak seluruh isinya.
2. Buka `index.html` dari folder hasil ekstrak untuk melihat galeri. Klik gambar untuk ukuran penuh. Gambar juga dapat dilihat langsung melalui `README.md` di GitHub.
3. Gunakan PNG di folder perangkat, bukan gambar pratinjau/contact sheet. Nama `01` sampai `08` adalah urutan unggah yang disarankan.
4. `manifest.json` mencatat commit aplikasi, sumber proses capture, dimensi, dan checksum. Paket memakai UI native dan data contoh fiktif.

| Tujuan unggah | Folder | Ukuran tiap PNG | Jumlah |
| --- | --- | --- | --- |
| Google Play — ponsel | `android-phone` | 1080 × 1920 | 8 |
| Google Play — tablet 7 inci | `android-tablet-7` | 1200 × 1920 | 8 |
| Google Play — tablet 10 inci | `android-tablet-10` | 1600 × 2560 | 8 |
| App Store — iPhone 6,9 inci | `ios-iphone-69` | 1320 × 2868 | 8 |
| App Store — iPad 13 inci | `ios-ipad-13` | 2064 × 2752 | 8 |

Delapan layar mewakili beranda, daftar aset, detail aset, pusat komando, laporan kegiatan, peta bidang, grafik wilayah, dan portal pemohon. Ini adalah aset listing store; bukan panduan semua langkah atau bukti semua fitur telah lulus UAT.

## 2. Google Play Console

1. Masuk ke Play Console dan pilih aplikasi **SimLahan**.
2. Buka **Kehadiran di Google Play → Listingan Play Store utama**. Nama menu dapat berbeda menurut bahasa atau pembaruan console.
3. Pilih listing bahasa Indonesia.
4. Pada screenshot ponsel, unggah `android-phone/01-beranda.png` sampai `08-portal-pemohon.png` berurutan.
5. Pada screenshot tablet 7 inci, unggah delapan PNG dari `android-tablet-7`.
6. Pada screenshot tablet 10 inci, unggah delapan PNG dari `android-tablet-10`.
7. Unggah `branding/play-icon-512.png` sebagai ikon dan `branding/play-feature-graphic-1024x500.png` sebagai grafis fitur.
8. Periksa pratinjau setiap kategori. Pastikan gambar tetap utuh, berurutan, dan memenuhi validasi console, kemudian simpan.

## 3. App Store Connect

1. Masuk ke App Store Connect → **Apps → SimLahan → versi iOS yang akan diajukan**.
2. Pilih lokalisasi bahasa Indonesia dan bagian **App Previews and Screenshots**.
3. Pilih kelompok layar **iPhone 6,9 inci**. Bila tidak terlihat, buka pengelola seluruh ukuran perangkat. Unggah delapan PNG dari `ios-iphone-69` berurutan.
4. Pilih kelompok **iPad 13 inci**, lalu unggah delapan PNG dari `ios-ipad-13`.
5. Periksa tampilan gambar dan simpan. Gunakan slot yang menerima resolusi asli tersebut; jangan meregangkan gambar bila ukuran yang dipilih salah.
6. `branding/ios-app-icon-1024.png` adalah salinan aset ikon. Ikon aplikasi dipasang melalui build Xcode yang dikirim ke Apple.

## 4. Sebelum menekan Submit

- Cocokkan tampilan screenshot dengan build **SimLahan** yang benar-benar akan diajukan. Commit sumber ada di manifest. Target `SimLahanCapture` dan data contoh khusus capture tidak boleh menjadi aplikasi yang dirilis.
- Pastikan APK/AAB dan IPA sudah ditandatangani untuk organisasi/akun pemilik, backend produksi aktif, dan login serta alur utama berhasil pada perangkat nyata.
- Sediakan akses reviewer yang memungkinkan fitur sesuai peran pada screenshot diperiksa. Akun pemohon saja tidak membuka menu petugas. Jelaskan pembagian peran serta proses OTP yang dapat dijalankan reviewer di catatan review; selesaikan akses ini sebelum pengajuan.
- Lengkapi deskripsi, dukungan, privasi, deklarasi data, permission, rating usia, dan penghapusan akun sesuai perilaku aplikasi. Jangan masukkan kredensial atau data pribadi asli ke paket publik ini.
- Ikuti validasi dan ketentuan yang tampil pada akun console saat pengajuan, termasuk persyaratan pengujian akun yang berlaku.

Screenshot telah diperiksa sebagai berkas gambar; kelulusan review tetap menjadi keputusan Google dan Apple. Paket ini tidak otomatis mempublikasikan aplikasi.
