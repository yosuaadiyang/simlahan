import { SubmissionError } from "redux-form";
import type { ApiError } from "./types";

/**
 * Galat yang ditampilkan saat API menolak permintaan. Galat server (500, 502
 * dan sejenisnya) sudah berisi pesan siap baca dari `readResponseBody`;
 * selebihnya adalah galat isian atau "detail" (mis. 403) dari API.
 */
export const apiFailure = (
  body: Record<string, any> | null | undefined,
): ApiError =>
  body?.exception ? body : new SubmissionError({ ...(body ?? {}) });
