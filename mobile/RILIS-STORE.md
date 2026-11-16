# Merilis SimLahan ke Google Play dan App Store

Akun: Google Play Console **perorangan** dan Apple Developer Program **perorangan**. ID app `id.web.ptijs.simlahan` (permanen). Server produksi `https://rempang.ptijs.web.id`.

Build dan upload berjalan di GitHub Actions lewat workflow **Mobile release** (`.github/workflows/mobile-release.yml`). Teks listing, ikon, dan grafis ada di [`store/`](store/listing.md).

Urutan singkat:

1. Pastikan server produksi sudah memakai `main` terbaru dan `https://rempang.ptijs.web.id/portal/privasi/` bisa dibuka.
2. Buat akun demo untuk reviewer (bagian A).
3. Siapkan Android (bagian B), lalu iOS (bagian C).
4. Isi formulir store (bagian D), lalu kirim ke review.

## A. Akun demo untuk reviewer

Reviewer Google dan Apple wajib bisa masuk. Akun petugas memakai OTP surel yang tidak bisa diterima reviewer. Jadi buat **akun pemohon** khusus review:

1. Buka `https://rempang.ptijs.web.id/portal/daftar/` dan daftar memakai surel yang kamu kontrol, misalnya `review@ptijs.web.id`.
2. Aktifkan lewat surel, lalu masuk sekali dari app untuk memastikan berhasil.
3. Jangan isi data pribadi asli. Simpan nama pengguna dan sandinya untuk formulir store.

## B. Google Play

### B1. Kunci upload (sekali saja)

Jalankan di komputer kamu, bukan di server. Simpan berkas `.jks` dan kedua sandinya di pengelola sandi. Kalau hilang, kunci harus direset lewat dukungan Google.

```bash
keytool -genkeypair -v -keystore simlahan-upload.jks -alias simlahan-upload \
  -keyalg RSA -keysize 4096 -validity 10000
base64 -w0 simlahan-upload.jks > simlahan-upload.jks.b64   # macOS: base64 -i simlahan-upload.jks -o simlahan-upload.jks.b64
```

Isi di GitHub: **repo → Settings → Secrets and variables → Actions → New repository secret**.

| Secret | Isi |
| --- | --- |
| `SIMLAHAN_UPLOAD_KEYSTORE_BASE64` | Isi berkas `simlahan-upload.jks.b64` |
| `SIMLAHAN_UPLOAD_STORE_PASSWORD` | Sandi keystore |
| `SIMLAHAN_UPLOAD_KEY_ALIAS` | `simlahan-upload` |
| `SIMLAHAN_UPLOAD_KEY_PASSWORD` | Sandi kunci (sama dengan sandi keystore bila tidak dibedakan) |

### B2. Buat app dan upload pertama (manual)

Google tidak mengizinkan upload pertama lewat API, jadi yang pertama lewat Play Console.

1. Play Console → **Buat aplikasi**: nama `SimLahan`, bahasa default Indonesia, Aplikasi, Gratis.
2. GitHub → **Actions → Mobile release → Run workflow**: platform `android`, versi `1.0.0`, **matikan "Unggah ke store"**.
3. Setelah hijau, unduh artifact `android-release-<nomor>` dan ekstrak berkas `.aab`-nya.
4. Play Console → **Uji dan rilis → Pengujian → Pengujian tertutup** → track bawaan **Alpha** → **Buat rilis**. Saat ditanya, pakai **Penandatanganan aplikasi Play** dengan kunci buatan Google. Unggah `.aab`, isi catatan rilis dari `store/listing.md`, simpan.

### B3. Upload otomatis berikutnya (opsional, disarankan)

1. Google Cloud Console → buat project → aktifkan **Google Play Android Developer API**.
2. **IAM → Service accounts** → buat service account → **Keys → Add key → JSON** → unduh.
3. Play Console → **Pengguna dan izin → Undang pengguna baru** → isi surel service account → izin app SimLahan: *Rilis ke track pengujian* (dan *Rilis ke produksi* bila ingin).
4. Secret `PLAY_SERVICE_ACCOUNT_JSON` = seluruh isi berkas JSON.

Setelah itu cukup **Run workflow** dengan "Unggah ke store" aktif. Track `alpha` adalah pengujian tertutup tadi. Selama app belum pernah dipublikasikan, status harus `draft`; rilis lalu diluncurkan dari Play Console.

### B4. Syarat akun Play perorangan

Akun perorangan yang dibuat setelah 13 November 2023 **wajib** menjalankan pengujian tertutup dengan **minimal 12 penguji yang ikut serta terus-menerus selama 14 hari** sebelum bisa mengajukan akses produksi.

1. Di track pengujian tertutup, tambahkan daftar surel Google minimal 12 orang (disarankan 15–20 sebagai cadangan).
2. Bagikan link ikut serta. Penguji harus menerima undangan dan memasang app.
3. Setelah 14 hari, buka **Dasbor → Ajukan akses produksi** dan isi kuesionernya.
4. Setelah disetujui, buat rilis di track **Produksi** (lewat Play Console atau workflow dengan track `production`).

Play Console juga bisa meminta verifikasi identitas dan verifikasi memakai HP Android sungguhan lewat app Play Console. Ikuti saja bila muncul.

## C. App Store

Langkah C1 sampai C3 dilakukan sekali di [developer.apple.com/account](https://developer.apple.com/account) dan [App Store Connect](https://appstoreconnect.apple.com).

### C1. ID app, sertifikat, dan profil

1. **Certificates, IDs & Profiles → Identifiers → +** → App IDs → App → *Explicit* `id.web.ptijs.simlahan`, deskripsi `SimLahan`. Tidak perlu mencentang capability apa pun.
2. **Certificates → +** → **Apple Distribution**. Unggah CSR:
   - Di Mac: Keychain Access → Certificate Assistant → *Request a Certificate From a Certificate Authority* → *Saved to disk*. Unduh `.cer`, klik dua kali, lalu di Keychain Access klik kanan sertifikat **Apple Distribution** → *Export* → `.p12` dengan sandi.
   - Tanpa Mac (Linux, OpenSSL 3):
     ```bash
     openssl req -new -newkey rsa:2048 -nodes -keyout dist.key -out dist.csr -subj "/CN=SimLahan Distribution/C=ID"
     # unggah dist.csr, unduh distribution.cer
     openssl x509 -inform DER -in distribution.cer -out dist.pem
     openssl pkcs12 -export -legacy -inkey dist.key -in dist.pem -out dist.p12   # -legacy wajib agar terbaca di macOS
     ```
3. **Profiles → +** → *App Store Connect* → pilih App ID `id.web.ptijs.simlahan` → pilih sertifikat tadi → nama `SimLahan App Store` → unduh `.mobileprovision`.
4. Team ID ada di **Membership details** (10 karakter).

### C2. Record app dan kunci API

1. App Store Connect → **Apps → + → New App**: iOS, nama `SimLahan`, bahasa utama Indonesian, Bundle ID `id.web.ptijs.simlahan`, SKU `simlahan-ios`, akses penuh.
2. **Users and Access → Integrations → App Store Connect API → Team Keys → +**, akses *App Manager*. Unduh `.p8` (hanya bisa sekali). Catat **Key ID** dan **Issuer ID**.

### C3. Secret GitHub untuk iOS

| Secret | Isi |
| --- | --- |
| `APPLE_TEAM_ID` | Team ID |
| `IOS_DIST_CERT_P12_BASE64` | `base64 -i dist.p12` (Linux: `base64 -w0 dist.p12`) |
| `IOS_DIST_CERT_PASSWORD` | Sandi `.p12` |
| `IOS_APPSTORE_PROFILE_BASE64` | `base64` dari berkas `.mobileprovision` |
| `ASC_KEY_ID` | Key ID |
| `ASC_ISSUER_ID` | Issuer ID |
| `ASC_KEY_P8` | Seluruh isi teks berkas `.p8`, termasuk baris `BEGIN/END PRIVATE KEY` |

### C4. Upload ke TestFlight

**Actions → Mobile release → Run workflow**: platform `ios` (atau keduanya), versi `1.0.0`. Build masuk ke App Store Connect → TestFlight setelah diproses Apple (biasanya 10–30 menit). Penguji internal (maks. 100 orang di tim App Store Connect) bisa langsung mencoba. Penguji eksternal perlu Beta App Review singkat.

Sertifikat distribusi berlaku 1 tahun dan profil ikut kedaluwarsa. Saat diperpanjang, perbarui ketiga secret iOS terkait.

## D. Formulir store

### D1. Google Play → Konten aplikasi

| Formulir | Jawaban |
| --- | --- |
| Kebijakan privasi | `https://rempang.ptijs.web.id/portal/privasi/` |
| Akses aplikasi | Sebagian fitur dibatasi → tambahkan akun demo (bagian A) + catatan reviewer dari `store/listing.md` |
| Iklan | Tidak ada iklan |
| Rating konten | Kategori *Semua jenis aplikasi lainnya*. Kekerasan/seks/narkoba/judi: tidak. Pengguna dapat berinteraksi: **ya** (chat tim petugas). Membagikan lokasi pengguna ke pengguna lain: **ya** (posisi live petugas ke koordinator). Pembelian digital: tidak |
| Target audiens | 18 tahun ke atas |
| App berita / kesehatan / keuangan | Bukan |
| App pemerintah | Jawab sesuai kenyataan. App diterbitkan akun perorangan, bukan oleh/atas nama instansi pemerintah |
| Penghapusan data | URL `https://rempang.ptijs.web.id/portal/hapus-akun/`; pengguna juga bisa meminta lewat app |

**Keamanan data**: data dikumpulkan; dienkripsi saat transit; pengguna dapat meminta penghapusan; **tidak dibagikan** ke pihak ketiga (penyedia layanan yang memproses atas nama kita tidak termasuk "berbagi"). Semua tujuan: *Fungsi aplikasi* dan *Pengelolaan akun*.

| Kategori Play | Jenis data | Wajib/opsional |
| --- | --- | --- |
| Info pribadi | Nama, Alamat email, ID pengguna | Wajib |
| Info pribadi | Alamat, Nomor telepon, Info lainnya (NIK/NIB/NPWP) | Opsional |
| Info keuangan | Info pembayaran pengguna, Info keuangan lainnya (tagihan, bukti bayar) | Opsional |
| Lokasi | Lokasi akurat, Perkiraan lokasi | Opsional |
| Pesan | Pesan lain dalam aplikasi (chat tim) | Opsional |
| Foto dan video | Foto | Opsional |
| Audio | Rekaman suara | Opsional |
| File dan dokumen | File dan dokumen | Opsional |
| Aktivitas aplikasi | Konten buatan pengguna lainnya (laporan, permohonan) | Opsional |

### D2. App Store Connect → App Privacy

Jawab **Ya, kami mengumpulkan data**. Untuk setiap jenis di bawah: *Linked to the user* = ya, *Used for tracking* = tidak, tujuan *App Functionality*. Daftar ini sama dengan `ios/SimLahan/PrivacyInfo.xcprivacy`.

Contact Info (Name, Email Address, Phone Number, Physical Address) · User Content (Photos or Videos, Audio Data, Other User Content) · Identifiers (User ID) · Location (Precise Location) · Financial Info (Payment Info, Other Financial Info) · Sensitive Info.

### D3. App Store Connect → halaman versi

- Teks, kata kunci, URL: `store/listing.md`.
- Screenshot iPhone 6,9" dan iPad 13".
- **App Review Information**: akun demo + catatan reviewer dari `store/listing.md`, nomor HP dan surel kontak kamu.
- **Age Rating**: isi kuesioner sesuai kenyataan (tanpa konten dewasa; ada fitur pesan antar pengguna untuk petugas).
- Ekspor enkripsi sudah dijawab otomatis lewat `ITSAppUsesNonExemptEncryption = false`.
- Pilih build dari TestFlight → **Add for Review → Submit**.

## E. Rilis berikutnya

1. Merge perubahan ke `main` dan deploy server lebih dulu bila API berubah.
2. **Run workflow** dengan versi baru (mis. `1.0.1`). Nomor build otomatis naik mengikuti nomor run. Isi manual hanya bila perlu, dan selalu lebih besar dari upload terakhir.
3. Play: luncurkan dari track pengujian ke produksi. App Store: buat versi baru, pilih build, kirim review.

## Risiko review yang perlu diketahui

- **Fitur terbatas untuk organisasi.** Apple bisa menolak app yang hanya untuk karyawan satu organisasi. SimLahan juga melayani publik (pendaftaran pemohon dan investor, daftar lahan), jadi catatan reviewer menonjolkan alur publik itu.
- **Kesan app pemerintah.** Akun penerbit perorangan, jadi teks listing sengaja tidak memakai kata "resmi" atau nama instansi. Jangan menambahkannya tanpa surat otorisasi dari instansi terkait.
- **Server harus hidup** selama review. Bila server mati atau akun demo gagal masuk, review langsung ditolak.
