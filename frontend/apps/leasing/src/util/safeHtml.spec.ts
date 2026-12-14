import { readFileSync, readdirSync, statSync } from "fs";
import { join, resolve } from "path";
import { describe, expect, it } from "vitest";
import { escapeHtml, safeHtml } from "./helpers";

const SRC = resolve(__dirname, "..");
const PAYLOAD = `<img src=x onerror="alert(1)">'`;

const sourceFiles = (dir: string): string[] =>
  readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return sourceFiles(path);
    return /\.(ts|tsx)$/.test(name) && !/\.spec\./.test(name) ? [path] : [];
  });

describe("safeHtml (audit F-004: XSS popup peta)", () => {
  it("meng-escape setiap nilai, termasuk tanda kutip", () => {
    const html = safeHtml`<p><strong>${"Budi"}</strong><br/>${PAYLOAD}</p>`;
    expect(html).toBe(
      "<p><strong>Budi</strong><br/>&lt;img src=x onerror=&quot;alert(1)&quot;&gt;&#39;</p>",
    );
    const element = document.createElement("div");
    element.innerHTML = html;
    expect(element.querySelector("img")).toBe(null);
    expect(element.textContent).toContain(PAYLOAD);
  });

  it("nilai kosong menjadi teks kosong", () => {
    expect(safeHtml`<p>${null}${undefined}${0}</p>`).toBe("<p>0</p>");
    expect(escapeHtml(undefined)).toBe("");
  });

  it("setiap popup/tooltip Leaflet memakai safeHtml", () => {
    const offenders: string[] = [];
    for (const file of sourceFiles(SRC)) {
      const text = readFileSync(file, "utf8");
      if (!/\.bind(Popup|Tooltip)\(/.test(text)) continue;
      // Isi popup harus dirakit dengan safeHtml`…` atau escapeHtml(…).
      const raw = text.match(/popupContent\s*=\s*`/g) || [];
      const direct = text.match(/\.bind(Popup|Tooltip)\(\s*`/g) || [];
      if (raw.length || direct.length) offenders.push(file);
      if (!/safeHtml`|escapeHtml\(/.test(text)) offenders.push(file);
    }
    expect(offenders).toEqual([]);
  });
});
