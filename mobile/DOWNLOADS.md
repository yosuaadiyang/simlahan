# Mengunduh kandidat Android dan iOS

Source tersedia di [branch feat/mobile-native](https://github.com/yosuaadiyang/simlahan/tree/feat/mobile-native). Paket build tersedia melalui [GitHub Actions Native mobile](https://github.com/yosuaadiyang/simlahan/actions/workflows/mobile-native.yml).

Seluruh source branch juga bisa diambil melalui [Download source ZIP](https://github.com/yosuaadiyang/simlahan/archive/refs/heads/feat/mobile-native.zip).

1. Masuk ke GitHub dengan akun yang dapat mengakses repository.
2. Buka run yang ditautkan dalam [VALIDATION.md](VALIDATION.md) dan pastikan kedua job **android** dan **ios** berwarna hijau.
3. Gulir ke **Artifacts** di bagian bawah halaman run, lalu klik paket yang dibutuhkan. Artifact disimpan 14 hari; bila kedaluwarsa, jalankan workflow kembali melalui **Run workflow** pada branch kandidat.
4. Ekstrak ZIP setelah unduhan selesai.

| Artifact | Berkas / kegunaan |
| --- | --- |
| `android-native` | APK uji di `app/build/outputs/apk/debug/app-debug.apk`; release APK di `app/build/outputs/apk/release/app-release-unsigned.apk`; AAB di `app/build/outputs/bundle/release/app-release.aab`; laporan tes/lint disertakan |
| `ios-native-tests-macos-15-intel` (iOS 18), `ios-native-tests-macos-26-intel` (iOS 26), dan `ios-native-tests-xcode-27` (iOS 27) | Hasil simulator XCTest, log build, `test-summary.json`, dan screenshot asli login/koneksi di `Screenshots/` |
| `ios-native-archive-unsigned-xcode-27` | Isi `.xcarchive` hasil Xcode untuk ditandatangani/diekspor memakai akun Apple Developer organisasi; bukan IPA yang dapat langsung dipasang |

Untuk mencoba Android, salin APK **debug** ke perangkat uji dan izinkan pemasangan dari sumber tersebut, atau gunakan `adb install -r app-debug.apk`. Setelah dibuka, pastikan alamat server dan akun uji benar. Backend harus sudah menyediakan `/v1/mobile/`; memasang APK tidak memasang pembaruan backend.

Untuk mencoba iPhone fisik, administrator perlu Team/provisioning Apple yang sah dan build bertanda tangan atau TestFlight. Proyek Xcode, archive unsigned, APK, dan AAB tidak dapat dipasang langsung pada iPhone. Langkah build/signing tersedia di [README.md](README.md).

Paket lokal di `mobile/artifacts/` memuat source ZIP, patch backend, APK/AAB lokal, manifest serta `SHA256SUMS`. Paket ini dibuat terpisah dari artifact CI. Keystore debug lokal dan CI berbeda, sehingga checksum serta signature APK dari kedua sumber tidak harus sama. Jangan memakai manifest lokal untuk memverifikasi APK yang diunduh dari run GitHub.
