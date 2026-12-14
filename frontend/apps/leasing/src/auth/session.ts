/**
 * Manajemen sesi JWT (login lokal SimLahan).
 *
 * - Access token hanya disimpan di memori (Redux).
 * - Refresh token juga hanya di memori tab ini (bukan localStorage, yang bisa
 *   dibaca skrip apa pun di origin yang sama); dirotasi setiap kali dipakai
 *   dan di-blacklist saat logout.
 * - Saat halaman dimuat ulang atau tab baru dibuka, sesi dipulihkan dari
 *   cookie sesi peramban (HttpOnly) lewat POST /v1/auth/session/. Cookie itu
 *   dibuat saat login dan berumur sama dengan refresh token.
 */
import store from "@/root/store";
import createUrl from "@/api/createUrl";
import { UI_ACCEPT_LANGUAGE_VALUE } from "@/api/constants";
import {
  clearApiToken,
  clearUser,
  receiveApiToken,
  userFound,
} from "./actions";
import {
  ACCESS_TOKEN_RENEW_MARGIN_SECONDS,
  REFRESH_TOKEN_STORAGE_KEY,
} from "./constants";
import type { AuthUser, TokenPair } from "./types";

let renewTimer: ReturnType<typeof setTimeout> | null = null;
let refreshInFlight: Promise<string | null> | null = null;

export class LoginError extends Error {}

/** Login perlu langkah kedua: kode OTP yang dikirim ke surel petugas. */
export class OtpRequiredError extends Error {
  otpToken: string;
  email: string;

  constructor(otpToken: string, email: string) {
    super("Masukkan kode OTP yang dikirim ke surel Anda.");
    this.otpToken = otpToken;
    this.email = email;
  }
}

let memoryRefreshToken: string | null = null;

/** Refresh token lama di localStorage (versi sebelumnya): dipakai sekali
 * untuk memulihkan sesi lalu langsung dihapus dari penyimpanan. */
const takeLegacyRefreshToken = (): string | null => {
  try {
    const token = localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
    if (token !== null) localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
    return token;
  } catch {
    return null;
  }
};

const hasLegacyRefreshToken = (): boolean => {
  try {
    return Boolean(localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY));
  } catch {
    return false;
  }
};

const readRefreshToken = (): string | null => {
  if (!memoryRefreshToken) memoryRefreshToken = takeLegacyRefreshToken();
  return memoryRefreshToken;
};

const writeRefreshToken = (token: string | null) => {
  memoryRefreshToken = token;
  // Pastikan tidak ada sisa token versi lama di penyimpanan peramban.
  takeLegacyRefreshToken();
};

/** Ambil klaim `exp` (detik epoch) dari JWT tanpa memverifikasi tanda tangan. */
export const getTokenExpiry = (token: string): number | null => {
  try {
    const payload = token.split(".")[1];
    const json = JSON.parse(
      atob(payload.replace(/-/g, "+").replace(/_/g, "/")),
    );
    return typeof json.exp === "number" ? json.exp : null;
  } catch {
    return null;
  }
};

const postJson = async (path: string, body: Record<string, any>) => {
  const response = await fetch(
    new Request(createUrl(path), {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept-Language": UI_ACCEPT_LANGUAGE_VALUE,
      },
      body: JSON.stringify(body),
    }),
  );
  let data: Record<string, any> = {};
  try {
    data = await response.json();
  } catch {
    data = {};
  }
  return { response, data };
};

export const normalizeUser = (data: Record<string, any>): AuthUser => ({
  ...(data as AuthUser),
  profile: {
    sub: data.uuid,
    name: data.name || data.username,
    email: data.email,
  },
});

const scheduleRenewal = (accessToken: string) => {
  if (renewTimer) clearTimeout(renewTimer);
  const exp = getTokenExpiry(accessToken);
  if (!exp) return;
  const delay = Math.max(
    (exp - ACCESS_TOKEN_RENEW_MARGIN_SECONDS) * 1000 - Date.now(),
    5000,
  );
  renewTimer = setTimeout(() => {
    refreshAccessToken();
  }, delay);
};

const applyTokens = (tokens: TokenPair) => {
  if (tokens.refresh) writeRefreshToken(tokens.refresh);
  store.dispatch(receiveApiToken(tokens.access));
  scheduleRenewal(tokens.access);
};

export const clearSession = () => {
  if (renewTimer) clearTimeout(renewTimer);
  renewTimer = null;
  writeRefreshToken(null);
  store.dispatch(clearApiToken());
  store.dispatch(clearUser());
  // Hapus draf formulir (PIB warga, permohonan) yang tersimpan di sesi tab:
  // tanpa ini, pengguna berikutnya di tab yang sama bisa membuka "pulihkan
  // perubahan yang belum disimpan" milik petugas sebelumnya.
  try {
    sessionStorage.clear();
  } catch {
    // Abaikan: sessionStorage tidak tersedia (mis. mode privat).
  }
};

/**
 * Perbarui access token memakai refresh token. Panggilan bersamaan berbagi
 * satu permintaan. Mengembalikan access token baru atau null (sesi berakhir).
 */
export const refreshAccessToken = (): Promise<string | null> => {
  if (refreshInFlight) return refreshInFlight;
  const refresh = readRefreshToken();
  if (!refresh) return Promise.resolve(null);
  refreshInFlight = (async () => {
    try {
      const { response, data } = await postJson("auth/refresh/", { refresh });
      if (!response.ok || !data.access) {
        clearSession();
        return null;
      }
      applyTokens({ access: data.access, refresh: data.refresh });
      return data.access as string;
    } catch {
      // Jaringan bermasalah: pertahankan sesi, coba lagi nanti.
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();
  return refreshInFlight;
};

const fetchCurrentUser = async (accessToken: string): Promise<AuthUser> => {
  const response = await fetch(
    new Request(createUrl("auth/me/"), {
      headers: {
        Authorization: `Bearer ${accessToken}`,
        "Accept-Language": UI_ACCEPT_LANGUAGE_VALUE,
      },
    }),
  );
  if (!response.ok) throw new LoginError("Sesi tidak valid.");
  return normalizeUser(await response.json());
};

const TOO_MANY_ATTEMPTS =
  "Terlalu banyak percobaan masuk. Coba lagi dalam satu menit.";

const completeLogin = (data: Record<string, any>): AuthUser => {
  applyTokens({ access: data.access, refresh: data.refresh });
  const user = normalizeUser(data.user);
  store.dispatch(userFound(user));
  return user;
};

export const login = async (
  username: string,
  password: string,
): Promise<AuthUser> => {
  const { response, data } = await postJson("auth/login/", {
    username,
    password,
  });
  if (!response.ok) {
    if (response.status === 429) {
      throw new LoginError(TOO_MANY_ATTEMPTS);
    }
    throw new LoginError(data.detail || "Nama pengguna atau kata sandi salah.");
  }
  if (data.otp_required) {
    throw new OtpRequiredError(data.otp_token, data.email || "");
  }
  return completeLogin(data);
};

/** Langkah kedua login: tukar kode OTP dengan token sesi. */
export const verifyOtp = async (
  otpToken: string,
  code: string,
): Promise<AuthUser> => {
  const { response, data } = await postJson("auth/login/otp/", {
    otp_token: otpToken,
    code,
  });
  if (!response.ok) {
    if (response.status === 429) {
      throw new LoginError(TOO_MANY_ATTEMPTS);
    }
    throw new LoginError(
      data.detail || "Kode OTP salah atau sudah kedaluwarsa.",
    );
  }
  return completeLogin(data);
};

/** Pulihkan sesi dari refresh token tersimpan (saat aplikasi dimuat). */
export const restoreSession = async (): Promise<AuthUser | null> => {
  const access = await refreshAccessToken();
  if (!access) return null;
  try {
    const user = await fetchCurrentUser(access);
    store.dispatch(userFound(user));
    return user;
  } catch {
    clearSession();
    return null;
  }
};

const readCsrfToken = (): string | null => {
  try {
    const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : null;
  } catch {
    return null;
  }
};

/**
 * Peramban mungkin sudah masuk lewat halaman server (pusat komando, panel
 * admin): sesi itu bisa ditukar dengan token aplikasi ini tanpa login ulang.
 */
export const hasBrowserSession = (): boolean => Boolean(readCsrfToken());

/** Tukar sesi peramban dengan token aplikasi petugas; null bila tidak ada sesi. */
export const restoreFromBrowserSession = async (): Promise<AuthUser | null> => {
  const csrfToken = readCsrfToken();
  if (!csrfToken) return null;
  try {
    const response = await fetch(
      new Request(createUrl("auth/session/"), {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "Accept-Language": UI_ACCEPT_LANGUAGE_VALUE,
          "X-CSRFToken": csrfToken,
        },
        body: "{}",
      }),
    );
    if (!response.ok) return null;
    const data = await response.json();
    if (!data.access || !data.user) return null;
    return completeLogin(data);
  } catch {
    return null;
  }
};

/**
 * Hapus data pusat komando (/komando/) yang tersimpan di perangkat: cache
 * halaman & lapisan peta serta antrean laporan luring. Tanpa ini data warga
 * dan posisi petugas tetap tersedia luring bagi pengguna berikutnya.
 *
 * Cache aplikasi lapangan (/aset/lapangan/: halaman & batas bidang sesuai
 * unit petugas) ikut dihapus. Antrean laporan lapangan yang belum terkirim
 * tetap disimpan; setiap laporan bertanda pemilik dan hanya ditampilkan &
 * dikirim saat pemiliknya masuk lagi.
 */
export const clearKomandoDeviceData = async () => {
  try {
    if (typeof caches !== "undefined") {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter(
            (key) =>
              key.startsWith("komando-") ||
              key.startsWith("lapangan-data-") ||
              key.startsWith("lapangan-shell-"),
          )
          .map((key) => caches.delete(key)),
      );
    }
  } catch {
    // Abaikan: penyimpanan cache tidak tersedia (mis. mode privat).
  }
  try {
    if (typeof indexedDB !== "undefined") {
      indexedDB.deleteDatabase("simlahan-komando");
    }
  } catch {
    // Abaikan.
  }
};

export const logout = async () => {
  const refresh = readRefreshToken();
  clearSession();
  await clearKomandoDeviceData();
  try {
    // Selalu dipanggil: juga mengakhiri sesi peramban panel /admin/ & /komando/.
    await postJson("auth/logout/", refresh ? { refresh } : {});
  } catch {
    // Abaikan: token tetap akan kedaluwarsa.
  }
};

export const hasStoredSession = (): boolean =>
  Boolean(memoryRefreshToken) || hasLegacyRefreshToken();
