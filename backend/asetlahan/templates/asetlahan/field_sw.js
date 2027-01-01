/* Aplikasi lapangan sudah menjadi bagian pusat komando (/komando/, tab Lapor).
 * Service worker ini menggantikan yang lama di ponsel petugas: menghapus halaman
 * dan batas bidang yang tersimpan, lalu melepas dirinya. Antrean laporan yang
 * belum terkirim (IndexedDB) tidak disentuh; pusat komando yang mengirimnya. */
"use strict";

self.addEventListener("install", function () { self.skipWaiting(); });

self.addEventListener("activate", function (event) {
  event.waitUntil(caches.keys().then(function (keys) {
    return Promise.all(keys.filter(function (key) { return key.indexOf("lapangan-") === 0; })
      .map(function (key) { return caches.delete(key); }));
  }).then(function () { return self.registration.unregister(); }));
});
