/**
 * Real time modul pengadaan: tanya versi data (/v1/realtime/?topik=pengadaan)
 * tiap beberapa detik selama tab terlihat dan langsung saat tab kembali
 * dibuka. Bila data pengadaan berubah (oleh pengguna lain atau aplikasi HP),
 * pelanggan diberi tahu lalu memuat ulang datanya diam-diam.
 *
 * Server: backend/utils/realtime.py. Permintaannya sangat ringan (satu SELECT
 * ke cache), dan dihentikan saat tab disembunyikan.
 */
import { apiGet } from "./api";

type Listener = () => void;

type VersionsResponse = {
  now: number;
  interval?: number;
  versions?: Record<string, number>;
};

const TOPICS = "pengadaan";
const MAX_BACKOFF = 60000;

const listeners = new Set<Listener>();
let seen: Record<string, number> | null = null;
let since = 0;
let startedAt = 0;
let interval = 3000;
let fails = 0;
let timer: ReturnType<typeof setTimeout> | null = null;
let inflight = false;
let lastPoll = 0;
let started = false;

const isHidden = () =>
  typeof document !== "undefined" && document.visibilityState === "hidden";

const schedule = () => {
  if (timer) clearTimeout(timer);
  timer = null;
  if (!listeners.size || isHidden()) return;
  const delay = fails
    ? Math.min(MAX_BACKOFF, interval * 2 ** Math.min(fails, 5))
    : interval;
  timer = setTimeout(poll, delay);
};

/** Topik yang berubah sejak pemeriksaan sebelumnya (murni, untuk diuji). */
export const changedTopics = (
  previous: Record<string, number> | null,
  versions: Record<string, number>,
  sinceServer: number,
): Array<string> =>
  Object.keys(versions).filter((topic) =>
    previous && topic in previous
      ? previous[topic] !== versions[topic]
      : versions[topic] > sinceServer,
  );

const poll = async () => {
  if (timer) clearTimeout(timer);
  timer = null;
  if (inflight || !listeners.size) return;
  if (typeof navigator !== "undefined" && navigator.onLine === false) {
    schedule();
    return;
  }
  inflight = true;
  lastPoll = Date.now();
  try {
    const data = await apiGet<VersionsResponse>("realtime/", { topik: TOPICS });
    const clientNow = Date.now();
    fails = 0;
    if (data.interval) {
      interval = Math.max(2000, Math.min(60000, data.interval * 1000));
    }
    if (!since) {
      // Waktu server saat pelanggan pertama mendaftar (data dimuat).
      since = data.now - (clientNow - startedAt);
    }
    const versions = data.versions || {};
    const changed = changedTopics(seen, versions, since);
    seen = { ...(seen || {}), ...versions };
    if (changed.length) {
      listeners.forEach((listener) => {
        try {
          listener();
        } catch (e) {
          // Satu pelanggan yang gagal tidak menghentikan yang lain.
          console.error(e);
        }
      });
    }
  } catch {
    fails += 1;
  } finally {
    inflight = false;
    schedule();
  }
};

const nudge = () => {
  if (isHidden()) {
    schedule();
    return;
  }
  if (Date.now() - lastPoll < 800) return;
  fails = Math.min(fails, 1);
  void poll();
};

const start = () => {
  if (started || typeof window === "undefined") return;
  started = true;
  document.addEventListener("visibilitychange", nudge);
  window.addEventListener("focus", nudge);
  window.addEventListener("online", nudge);
};

/** Daftarkan pelanggan; kembalian memutus langganan. */
export const subscribeLive = (listener: Listener): (() => void) => {
  start();
  if (!listeners.size) {
    seen = null;
    since = 0;
    startedAt = Date.now();
  }
  listeners.add(listener);
  if (!timer && !inflight) schedule();
  return () => {
    listeners.delete(listener);
    if (!listeners.size && timer) {
      clearTimeout(timer);
      timer = null;
    }
  };
};
