# SimLahan Native — Android & iOS

Aplikasi ini memakai **Kotlin + Jetpack Compose** di Android dan **Swift + SwiftUI** di iOS. Kontrol form, kamera, GPS, perekam suara, tanda tangan, berkas, dan peta memakai komponen native. Tidak ada WebView, WKWebView, Flutter, React Native, atau halaman web yang dijalankan di dalam aplikasi.

Server bawaan: **https://rempang.ptijs.web.id**. ID aplikasi: `id.web.ptijs.simlahan`. Versi saat ini: `1.1.0` (build `16`). Android minimal 8.0/API 26; iOS minimal 17.

**Status: siap diajukan ke Google Play dan App Store.** Langkah upload, secret, dan formulir store ada di [RILIS-STORE.md](RILIS-STORE.md). APK debug dapat dibangun untuk pengujian lokal. APK release/AAB yang dihasilkan tanpa kunci penandatanganan adalah **unsigned**. Proyek iOS memerlukan Xcode di macOS untuk build SwiftUI, simulator, archive, dan penandatanganan. Lihat [VALIDATION.md](VALIDATION.md) untuk bukti pemeriksaan dan batasannya.

Untuk mengunduh APK dan hasil iPhone dari GitHub, ikuti [DOWNLOADS.md](DOWNLOADS.md). File workspace pada chat tidak diperlukan untuk menggunakan tautan unduhan GitHub tersebut.

## Struktur

| Lokasi | Isi |
| --- | --- |
| `android/` | Aplikasi Compose, wrapper Gradle, pengujian JVM dan UI |
| `ios/SimLahan/` | Aplikasi SwiftUI, MapKit, Keychain, kamera, suara |
| `ios/SimLahan.xcodeproj` | Proyek dan scheme Xcode bersama |
| `ios/Tests/` | Tes XCTest untuk payload, jaringan dan impor berkas |
| `contracts/` | Contoh jawaban server yang dipakai bersama oleh tes server, Android, dan iOS |
| `tools/` | Generator proyek, tes kontrak Swift, pengemasan lokal |
| `../backend/users/mobile_*.py` | API `/v1/mobile/` dan adapter aturan bisnis |
| `../backend/users/tests/api/test_mobile.py` | Tes integrasi API native |
| `../.github/workflows/mobile-native.yml` | CI Android, simulator iOS dan archive iOS unsigned; [hasil Actions](https://github.com/yosuaadiyang/simlahan/actions/workflows/mobile-native.yml) |

## Tampilan

Kedua aplikasi memakai komponen sistem asli, bukan tampilan kustom, sehingga mengikuti gaya, mode gelap, ukuran huruf, dan aksesibilitas perangkat:

- **Android (Material 3):** `SlTheme.kt` berisi skema warna terang/gelap dan huruf sistem (Roboto); `SlComponents.kt` membungkus `Scaffold`, `LargeTopAppBar`, `NavigationBar`, `ListItem`, `OutlinedTextField`, `ModalBottomSheet`, `DatePickerDialog`, snackbar, dan tarik-untuk-memuat-ulang.
- **iOS (SwiftUI):** `SlTheme.swift` memakai warna dinamis, SF Pro, dan SF Symbols; layar memakai `TabView`, `NavigationStack` dengan judul besar, `List`/`Form` bergrup, `searchable`, sheet, `confirmationDialog`, dan menu toolbar.
- **Adaptif & aksesibel:** Android memakai `NavigationBar` di ponsel dan `NavigationRail` mulai lebar 600dp (tablet, lanskap), gerakan kembali prediktif (`enableOnBackInvokedCallback`), dan target sentuh minimal 48dp. iOS memakai target sentuh minimal 44pt dan ikon yang ikut Dynamic Type (`@ScaledMetric`).
- Layar memakai token `SlColor` yang menyesuaikan mode terang/gelap. `tools/generate_design.py` hanya membuat ikon dan logo dari sumber web (`SlGenerated.*`); `--cek` memastikan hasilnya masih sama.
- Strip "Bukan aplikasi resmi pemerintah · Sumber resmi" tetap tampil di bawah bilah judul setiap layar (syarat Google Play).
- Mode contoh iOS untuk tangkapan layar: jalankan dengan argumen `-sl-ui-fixture` (data fiktif dari `contracts/`, tanpa jaringan; variabel `SIMLAHAN_CONTRACTS_DIR` menunjuk foldernya) dan `-sl-dark` untuk mode gelap. Hanya ada di build Debug.

## Layar dari server

Isi layar disusun server sebagai blok bermakna, lalu digambar satu kali per platform (`NativeBlocks.kt`, `BlockViews.swift`). Menambah menu atau kolom di server tidak memerlukan rilis aplikasi.

| Berkas server | Layar |
| --- | --- |
| `mobile_home.py` | Beranda: pekerjaan yang menunggu dan akses cepat |
| `mobile_lists.py`, `mobile_details.py` | Daftar dengan saringan dan urutan; rincian data |
| `mobile_command_menu.py`, `mobile_results.py` | Tab Lapangan; hasil, grafik, dan tindakan pusat komando |
| `mobile_blocks.py` | Halaman portal dan admin lain menjadi blok |
| `mobile_targets.py` | Tautan web menjadi layar aplikasi |

Kontraknya hanya boleh ditambah, karena aplikasi versi lama masih membacanya: blok dikirim bila aplikasi meminta `blok=1`, dan pesan hasil formulir ikut di jawaban pengalihan bila aplikasi meminta `hasil=1`.

## Menyiapkan backend

1. Gunakan checkout SimLahan dengan model, form, permission, dan service yang kompatibel dengan basis implementasi ini; basis sumber tercatat dalam manifest paket.
2. Pasang semua file `backend/users/mobile_*.py` dan penambahan URL `path("v1/mobile/", include("users.mobile_api"))` pada `backend/mvj/urls.py`, sebelum rute API umum.
3. Gunakan dependensi backend yang sudah ditetapkan proyek. Tidak ada database produksi, kunci, password, atau akun baru yang disertakan dalam paket mobile.
4. Ikuti prosedur deployment backend yang berlaku: backup, pemeriksaan konfigurasi, migrasi proyek bila diperlukan, dan restart worker/web. Adapter mobile sendiri tidak menambah model atau migrasi.
5. Pastikan JWT blacklist, cache, penyimpanan private, email OTP, dan layanan pemrosesan dokumen yang dipakai sistem telah dikonfigurasi. Gunakan cache bersama untuk deployment multiworker agar challenge dan tiket unduhan tersedia antarworker.
6. Uji `GET /v1/mobile/catalog/` tanpa token: respons yang diharapkan `401`. Uji login menggunakan akun uji sesuai role. Endpoint mobile tidak akan tersedia pada server yang belum menerima pembaruan backend.
7. Jalankan `pytest users/tests/api/test_mobile.py` dari `backend/` dengan database PostGIS pengujian, bukan database produksi.

API mengikuti queryset scope, object permission, field permission, form, serializer pengadaan, validasi, audit, dan service transisi yang sudah ada. Akun pemohon dibatasi ke portal miliknya. Token mobile dibedakan dari token API petugas lama. Refresh dirotasi dan token lama diblacklist. Perubahan password mencabut sesi terdahulu.

Untuk menjalankan kandidat lokal, gunakan alamat dev backend sendiri. Android debug mengizinkan HTTP hanya untuk `localhost`, `127.0.0.1`, dan `10.0.2.2`; build distribusi memerlukan HTTPS. iOS memerlukan konfigurasi ATS pengembangan tersendiri bila backend lokal menggunakan HTTP; jangan melonggarkan ATS pada build distribusi.

## Android

Prasyarat: JDK 21, Android SDK platform 36 dan build tools 36.0.0. Gunakan SDK resmi/Android Studio. Set `ANDROID_HOME` atau `sdk.dir` dalam `local.properties` yang tidak dimasukkan ke Git.

```bash
cd mobile/android
./gradlew :contracts:test
./gradlew :app:testDebugUnitTest :app:lintDebug
./gradlew :app:assembleDebug :app:assembleRelease :app:bundleRelease
```

Hasil utama:

```text
app/build/outputs/apk/debug/app-debug.apk
app/build/outputs/apk/release/app-release-unsigned.apk
app/build/outputs/bundle/release/app-release.aab
```

Pasang APK debug pada perangkat uji dengan `adb install -r app/build/outputs/apk/debug/app-debug.apk`. Buka aplikasi, pastikan alamat server benar, lalu masuk dengan akun uji. Debug APK bukan paket untuk Play Store.

Keystore rilis (upload key Play App Signing) harus dimiliki organisasi dan disimpan di luar repositori. Build rilis membacanya dari `mobile/android/keystore.properties` (diabaikan Git) atau variabel lingkungan:

```properties
# mobile/android/keystore.properties — jangan di-commit
storeFile=/lokasi/aman/simlahan-upload.jks
storePassword=...
keyAlias=simlahan
keyPassword=...
```

Variabel lingkungan padanannya: `SIMLAHAN_UPLOAD_STORE_FILE`, `SIMLAHAN_UPLOAD_STORE_PASSWORD`, `SIMLAHAN_UPLOAD_KEY_ALIAS`, `SIMLAHAN_UPLOAD_KEY_PASSWORD`. Setiap unggahan ke Play Console wajib memakai versionCode lebih tinggi:

```bash
./gradlew :app:bundleRelease -Psimlahan.versionCode=16 -Psimlahan.versionName=1.1.0
```

Tanpa keystore, APK/AAB rilis tetap tidak bertanda tangan. CI memeriksa jalur penandatanganan dengan kunci sekali pakai (bukan untuk diunggah). Periksa hasil dengan `apksigner verify --verbose`.

## iOS

Prasyarat: macOS dengan Xcode yang mendukung iOS 17 atau lebih baru. Untuk distribusi, gunakan versi Xcode/SDK yang memenuhi persyaratan App Store pada saat rilis. Tidak ada dependensi CocoaPods/SPM eksternal.

```bash
python3 mobile/tools/generate_ios_project.py
open mobile/ios/SimLahan.xcodeproj
```

Pilih scheme **SimLahan**, simulator iPhone yang tersedia, kemudian **Product → Test**. Sebelum setiap unggahan ke App Store Connect, naikkan `CFBundleVersion` (dan `CFBundleShortVersionString` bila versi berubah) di `ios/SimLahan/Info.plist`. Untuk perangkat, pilih Team milik organisasi pada Signing & Capabilities dan aktifkan provisioning yang sah. Gunakan **Product → Archive** untuk TestFlight/App Store setelah pemeriksaan rilis selesai.

Contoh pemeriksaan simulator:

```bash
cd mobile/ios
xcodebuild test -project SimLahan.xcodeproj -scheme SimLahan \
  -destination 'platform=iOS Simulator,name=<nama simulator tersedia>' \
  CODE_SIGNING_ALLOWED=NO
```

`python3 mobile/tools/test_swift_contracts.py` menguji payload, klien jaringan, dan impor berkas yang memakai Foundation. Keberhasilannya **tidak membuktikan** bahwa SwiftUI, MapKit, kamera, Keychain, atau archive iOS berhasil dibangun. Pemeriksaan itu tetap memerlukan Xcode. Workflow GitHub juga menyiapkan archive iOS **unsigned**; archive tersebut perlu ditandatangani dan diekspor menggunakan akun Apple Developer organisasi agar bisa dipasang pada perangkat atau dikirim ke TestFlight.

## Cara memakai

Panduan pengguna ada di [Bab 19 buku panduan](../docs/panduan/72-aplikasi-hp.md); hal khusus untuk penguji ada di [PANDUAN-PENGGUNA.md](PANDUAN-PENGGUNA.md). Cakupan, alur yang masih perlu penerimaan pengguna, dan perbedaan dengan sistem web ada di [COVERAGE.md](COVERAGE.md).

Jangan menambahkan token, password, data pemohon, foto lapangan, file `.env`, atau kunci signing ke commit/paket unduhan. Berkas yang dibagikan melalui tombol share mengikuti pilihan pengguna dan aplikasi tujuan.

## Rilis

1. Jalankan seluruh CI, termasuk simulator iOS; selesaikan kegagalan yang ditemukan.
2. Jalankan pengujian penerimaan setiap role menggunakan data uji representatif; verifikasi tindakan persetujuan, penolakan, unduhan private, dan perpindahan akun.
3. Uji kamera/GPS/suara/tanda tangan/offline di perangkat Android dan iPhone, termasuk izin ditolak, aplikasi masuk background, token kedaluwarsa, dan koneksi putus setelah server menerima laporan.
4. Selesaikan item yang belum terverifikasi pada COVERAGE dan VALIDATION. Pastikan backend produksi mendukung API baru dan HTTPS valid.
5. Isi **Nama otoritas** dan **Surel kontak** di pengaturan layanan portal (admin alokasi), lalu pakai `https://<server>/portal/privasi/` sebagai URL kebijakan privasi dan `https://<server>/portal/hapus-akun/` sebagai URL hapus akun di Play Console/App Store Connect. Permintaan hapus akun masuk ke admin **Pengguna → Permintaan hapus akun**; akunnya sudah terkunci, superuser menghapus akun dan data pribadi yang tidak wajib disimpan, lalu menandai selesai. Lengkapi juga dukungan pengguna, deklarasi Data Safety/App Privacy berdasarkan konfigurasi produksi, screenshot asli perangkat, identitas penerbit, signing, versioning, dan distribusi beta.
6. Build bertanda tangan dan upload ke Play/TestFlight lewat workflow **Mobile release**; panduan lengkap di [RILIS-STORE.md](RILIS-STORE.md). Publikasikan ke store hanya setelah persetujuan pemilik sistem.
