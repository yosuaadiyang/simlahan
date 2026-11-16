# Bukti pemeriksaan kandidat native

Basis checkout: `534707310fa22a3d0cdb7dd55077fa162e98beaa` (`origin/main`, diperiksa 15 November 2026 UTC). Kandidat mempertahankan pembaruan upstream, termasuk migrasi aktivasi pemohon, kuota alokasi, penghitung percobaan atomik, serta pencabutan kredensial. Perubahan mobile sudah diunggah ke [branch `feat/mobile-native`](https://github.com/yosuaadiyang/simlahan/tree/feat/mobile-native). Belum dipasang pada produksi.

| Pemeriksaan | Hasil |
| --- | --- |
| Backend dengan PostGIS pengujian terisolasi | **101 passed**: 34 tes API native dan 67 tes autentikasi, aktivasi, serta operasi yang sudah ada; 6 warning dependensi |
| Lint Python API mobile dan tes, complexity maksimal 10 | Lulus isort, Black dan flake8 |
| Kotlin/JVM: URL, payload dan klien HTTP produksi | **12 passed**: 3 URL, 4 payload, 5 jaringan |
| Swift/Foundation XCTest dengan compiler resmi Swift 6.2 | **14 passed**: 7 payload/URL, 5 jaringan, 2 impor berkas |
| Parser Swift seluruh source aplikasi | Lulus; bukan typecheck SwiftUI |
| HTTP server lokal pada backend terbaru | Lulus: login, katalog 186 resource admin uji, 21 form komando, JSON RPC, workflow publik, refresh/replay, logout |
| YAML workflow, XML scheme, Info.plist, PrivacyInfo.xcprivacy | Lulus parsing |
| Android debug/release APK dan AAB | Build berhasil; SHA256 paket tercatat dalam manifest |
| Android lint vital release | Lulus dalam build akhir |
| Lint source APK utama | **0 error, 15 warning**; dijalankan terpisah dari source tes |
| APK signing dan alignment | Signature APK debug valid; APK release unsigned; zip alignment 16 KiB dan ELF 64-bit diperiksa |
| Android UI Robolectric / lint source tes | Belum selesai: dependensi native runtime diarahkan Maven ke `gcp.mirrors.maven.org`, ditolak proxy environment (403) |
| Xcode build, simulator dan archive iOS | Sedang diperbaiki melalui CI macOS; build/test awal gagal dengan exit 65, archive belum berjalan |
| Kamera/GPS/suara/Keychain/keystore pada perangkat fisik | Belum dijalankan |
| Koneksi ke `https://rempang.ptijs.web.id` | Belum diverifikasi: host ditolak proxy environment (403) |
| Deployment API mobile pada produksi | Belum dilakukan |
| Release signing, TestFlight/Play Store/App Store | Belum dilakukan; tidak ada credential signing/store pada paket |
| UAT semua fitur dan role | Belum lengkap; lihat COVERAGE.md |

Tes API mencakup pemisahan token native/API lama, akses anonim/role, scope unit/proyek dan pemohon, permission field, validasi form, rotasi refresh, revokasi password, OTP, penilaian final, form seluruh resource yang dapat ditambah, 17 katalog role, CSRF pada workflow, JSON RPC, kontrol tanda tangan, pilihan inline, tombol form eksternal, kepemilikan/Unicode unduhan, laporan kompleks, transisi tugas, pengembalian laporan harian, ekspor Excel, dan impor bidang dua langkah. Tes terbaru juga membuktikan login memakai penghitung akun yang dinormalisasi, sinkronisasi unit setelah autentikasi, anggaran salah sandi bersama, revokasi token lama, serta penolakan penerimaan penawaran investasi yang diubah setelah investor membuka konfirmasi.

Tes jaringan Android memakai source `ApiClient.kt` produksi dalam modul JVM dengan penyimpanan uji; stub Android/penyimpanan tersebut tidak menjadi dependency APK. Tes Swift mengompilasi `JSONValue.swift`, `NativePayload.swift`, `NativeAPI.swift`, dan `NativeFileImport.swift` bersama XCTest. Pemeriksaan ini mencakup respons terlambat setelah pergantian server/akun, refresh lama yang gagal, penolakan HTML yang menyamar sebagai respons API sukses, serta batas impor berkas. Pengujian Keychain dan Keystore perangkat tetap terpisah.

Pemeriksaan parser Swift tidak menyelesaikan import Apple SDK dan tidak memastikan tipe SwiftUI/MapKit benar. CI macOS sudah terpicu pada branch kandidat. [Run awal](https://github.com/yosuaadiyang/simlahan/actions/runs/43783630997) gagal pada setup SDK Android serta build/test Xcode; hasil tersebut belum membuktikan kelulusan kedua platform. Ringkasan error dan perbaikan berikutnya dicatat melalui Actions. Archive unsigned bukan IPA yang siap dipasang.

Log lokal tersedia di `/workspace/simlahan-tools/`: `mobile-backend-tests.log`, `android-package.log`, `android-main-lint.log`, dan `swift-checks.log`. Paket beserta manifest dibuat melalui `python3 mobile/tools/package_native.py` setelah build dan verifikasi.

**Keputusan rilis: belum siap publik.** Selesaikan item implementasi yang masih terbuka dalam COVERAGE.md, CI iOS/Android UI, UAT, koneksi/deployment backend, serta signing sebelum distribusi produksi.
