# Bukti pemeriksaan kandidat native

Basis checkout: `eb2c77114e0b8daaace100ef6c4c80bd9f3f4c2c` (`origin/main`, diperiksa 16 November 2026 UTC). Kandidat mempertahankan pembaruan upstream, termasuk migrasi aktivasi pemohon, kuota alokasi, penghitung percobaan atomik, pencabutan kredensial, serta audit keamanan terbaru pada dokumen, pengadaan, pembatasan unit, dan pembaca berkas unggahan. Perubahan mobile sudah diunggah ke [branch `feat/mobile-native`](https://github.com/yosuaadiyang/simlahan/tree/feat/mobile-native). Belum dipasang pada produksi.

| Pemeriksaan | Hasil |
| --- | --- |
| Backend dengan PostGIS pengujian terisolasi | **153 passed**: 42 tes API native dan 111 tes autentikasi, aktivasi, dashboard, operasi, serta audit keamanan terbaru; 7 warning dependensi |
| Lint Python API mobile dan tes, complexity maksimal 10 | Lulus isort, Black dan flake8 |
| Kotlin/JVM: URL, payload dan klien HTTP produksi | **20 passed**: 3 URL, 4 payload, 5 jaringan, 3 geometri, 3 ubin, 2 grafik |
| Swift/Foundation XCTest dengan compiler resmi Swift 6.2 | **26 passed**: 7 payload/URL, 6 jaringan, 2 impor berkas, 3 geometri, 3 ubin, 2 grafik, 3 multipart |
| Parser Swift seluruh source aplikasi | Lulus; bukan typecheck SwiftUI |
| HTTP server lokal pada backend terbaru | Lulus: login, katalog 186 resource admin uji, 21 form komando, JSON RPC, workflow publik, refresh/replay, logout |
| YAML workflow, XML scheme, Info.plist, PrivacyInfo.xcprivacy | Lulus parsing |
| Android debug/release APK dan AAB | Build berhasil; SHA256 paket tercatat dalam manifest |
| Android lint vital release | Lulus dalam build akhir |
| Lint source APK utama | **0 error, 20 warning**; dijalankan terpisah dari source tes |
| APK signing dan alignment | Signature APK debug valid; APK release unsigned; zip alignment 16 KiB dan ELF 64-bit diperiksa |
| Android JVM + UI Robolectric + lint debug lengkap di CI | **43 tests, 0 failures, 0 skipped** pada run `43804055846`; APK/AAB dan laporan berhasil diunggah |
| Xcode build, simulator dan archive iOS | Run `43804055846` lulus **33 tests, 0 failures, 0 skipped**, export 2 screenshot asli simulator dan archive perangkat unsigned |
| Kamera/GPS/suara/Keychain/keystore pada perangkat fisik | Belum dijalankan |
| Koneksi ke `https://rempang.ptijs.web.id` | Belum diverifikasi: host ditolak proxy environment (403) |
| Deployment API mobile pada produksi | Belum dilakukan |
| Release signing, TestFlight/Play Store/App Store | Belum dilakukan; tidak ada credential signing/store pada paket |
| UAT semua fitur dan role | Belum lengkap; lihat COVERAGE.md |

Tes API mencakup pemisahan token native/API lama, akses anonim/role, scope unit/proyek dan pemohon, permission field, validasi form, rotasi refresh, revokasi password, OTP, penilaian final, form seluruh resource yang dapat ditambah, 17 katalog role, CSRF pada workflow, JSON RPC, kontrol tanda tangan, pilihan inline, tombol form eksternal, kepemilikan/Unicode unduhan, laporan kompleks, transisi tugas, pengembalian laporan harian, ekspor Excel, dan impor bidang dua langkah. Tes tambahan memeriksa pemeliharaan koordinat WGS84 saat memakai widget GIS Django, validasi lubang di luar bidang, display geometri dari storage proyeksi, pemeliharaan HTML/JSON pada field edit, metadata peta sesuai izin, permintaan rincian grafik dengan filter periode, serta penyembunyian field dokumen rahasia dari akun baca saja mengikuti fieldsets admin terbaru. Tes terbaru juga membuktikan login memakai penghitung akun yang dinormalisasi, sinkronisasi unit setelah autentikasi, anggaran salah sandi bersama, revokasi token lama, serta penolakan penerimaan penawaran investasi yang diubah setelah investor membuka konfirmasi.

Tes jaringan Android memakai source `ApiClient.kt` produksi dalam modul JVM dengan penyimpanan uji; stub Android/penyimpanan tersebut tidak menjadi dependency APK. Tes Swift mengompilasi source Foundation produksi untuk JSON, payload, API, impor berkas, multipart, geometri, ubin dan grafik bersama XCTest. Pemeriksaan ini mencakup respons terlambat setelah pergantian server/akun, refresh lama yang gagal, penolakan HTML yang menyamar sebagai respons API sukses, serta batas impor berkas. Pengujian Keychain dan Keystore perangkat tetap terpisah.

Pemeriksaan parser Swift lokal tidak menyelesaikan import Apple SDK. Build SwiftUI/MapKit/Metal, tes simulator termasuk UI, dan archive perangkat sudah lulus pada [run pembanding citra](https://github.com/yosuaadiyang/simlahan/actions/runs/43801385820), commit `74d2b75`. Run tersebut mencatat 38 tes Android dan 27 tes iPhone tanpa kegagalan/skip. [Run grafik dan upload](https://github.com/yosuaadiyang/simlahan/actions/runs/43802347850), commit `6fcb4bd`, lulus dengan 43 tes Android dan 33 tes iPhone tanpa kegagalan/skip, termasuk grafik dan unggahan multipart. Integrasi main dan adapter field setelahnya mempertahankan source Android/iOS yang sama (dibandingkan dengan `git diff`). Regresi backend sesudah integrasi diperiksa terpisah. Archive unsigned bukan IPA yang siap dipasang; ikuti [DOWNLOADS.md](DOWNLOADS.md) untuk mengambil paket yang tepat.

CI ulang sesudah integrasi main dan pembatasan field readonly juga **lulus seluruhnya** pada [run 43804055846](https://github.com/yosuaadiyang/simlahan/actions/runs/43804055846), commit `b65d0d7`: 43 tes Android, 33 tes iPhone, tanpa kegagalan atau skip; archive iOS unsigned serta 2 screenshot simulator berhasil diunggah. Gunakan artifact run ini sebagai kandidat gabungan terbaru.

Log lokal tersedia di `/workspace/simlahan-tools/`: `mobile-upstream-regression.log`, `android-package.log`, `android-main-lint.log`, dan `swift-final.log`. Paket beserta manifest dibuat melalui `python3 mobile/tools/package_native.py` setelah build dan verifikasi.

**Keputusan rilis: belum siap publik.** Selesaikan audit alur dan UAT yang masih terbuka dalam COVERAGE.md, verifikasi koneksi/deployment backend, serta signing sebelum distribusi produksi.
