import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const apiGet = vi.fn();
vi.mock("./api", () => ({
  apiGet: (...args: Array<unknown>) => apiGet(...args),
}));

import { changedTopics, subscribeLive } from "./live";

describe("Real time pengadaan", () => {
  beforeEach(() => {
    vi.useFakeTimers();
    apiGet.mockReset();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("mengenali perubahan sejak data dimuat dan sejak pemeriksaan terakhir", () => {
    expect(changedTopics(null, { "pengadaan.parcel": 100 }, 150)).toEqual([]);
    expect(changedTopics(null, { "pengadaan.parcel": 200 }, 150)).toEqual([
      "pengadaan.parcel",
    ]);
    expect(
      changedTopics(
        { "pengadaan.parcel": 200 },
        { "pengadaan.parcel": 200, "pengadaan.party": 300 },
        150,
      ),
    ).toEqual(["pengadaan.party"]);
    expect(
      changedTopics(
        { "pengadaan.parcel": 200 },
        { "pengadaan.parcel": 201 },
        150,
      ),
    ).toEqual(["pengadaan.parcel"]);
  });

  it("memberi tahu pelanggan hanya saat versi berubah", async () => {
    const now = Date.now();
    apiGet
      .mockResolvedValueOnce({
        now,
        interval: 3,
        versions: { "pengadaan.parcel": now - 60000 },
      })
      .mockResolvedValueOnce({
        now,
        interval: 3,
        versions: { "pengadaan.parcel": now - 60000 },
      })
      .mockResolvedValueOnce({
        now,
        interval: 3,
        versions: { "pengadaan.parcel": now + 5 },
      });
    const listener = vi.fn();
    const stop = subscribeLive(listener);
    await vi.advanceTimersByTimeAsync(3000);
    expect(apiGet).toHaveBeenCalledWith("realtime/", { topik: "pengadaan" });
    expect(listener).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(3000);
    expect(listener).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(3000);
    expect(listener).toHaveBeenCalledTimes(1);
    stop();
    await vi.advanceTimersByTimeAsync(10000);
    expect(apiGet).toHaveBeenCalledTimes(3);
  });
});
