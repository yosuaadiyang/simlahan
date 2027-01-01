import Foundation

/*
 * Halaman layanan, rincian data, dan Beranda datang dari server sebagai blok bermakna (daftar, angka, fakta, langkah, …).
 * Di sini pengolahannya; gambarnya di BlockViews.swift. Kontraknya mobile/contracts/page-blocks.json, padanan Android: NativeBlocks.kt.
 */

/// Jenis blok yang punya tampilan native; tes membandingkannya dengan kontrak server.
let nativeBlockTypes: Set<String> = ["section", "heading", "text", "notice", "facts", "stats", "bars", "list", "links", "bullets", "steps", "progress", "chips", "thread", "map", "image", "actions",
                                     "filter", "form", "tabs", "pager", "simulator", "chart", "disclosure", "shortcuts"]

/// Satu bagian daftar bergrup: satu blok beserta judul bagiannya. `block` kosong = judul tanpa isi.
struct BlockGroup: Identifiable, Equatable {
    let id: String
    var header: JSONValue
    let block: JSONValue
    /// Blok bersarang diratakan: judul bagian menempel pada blok pertamanya.
    static func make(_ blocks: [JSONValue], prefix: String = "b") -> [BlockGroup] {
        var result: [BlockGroup] = []
        for (index, block) in blocks.enumerated() {
            let key = "\(prefix).\(index)"
            guard block["type"].text == "section" else {
                if nativeBlockTypes.contains(block["type"].text) { result.append(BlockGroup(id: key, header: .null, block: block)) }
                continue
            }
            var inner = make(block["blocks"].items, prefix: key)
            if !block["title"].text.isEmpty {
                if let first = inner.first, first.header == .null { inner[0].header = block }
                else { inner.insert(BlockGroup(id: key + ".judul", header: block, block: .null), at: 0) }
            }
            result += inner
        }
        return result
    }
}

enum NativeBlocks {
    /// Tautan ini bisa dibuka (halaman, layar, formulir, bacaan, foto 360°, atau situs luar).
    static func opens(_ link: JSONValue) -> Bool {
        link["form"] != .null || link["open"] != .null || link["command"] != .null || ["url", "path", "read", "panorama"].contains { !link[$0].text.isEmpty }
    }
    static func countRows(_ blocks: [JSONValue]) -> Int {
        blocks.reduce(0) { $0 + ($1["type"].text == "list" ? $1["items"].items.count : countRows($1["blocks"].items)) }
    }
    /// Hanya baris yang cocok; bagian yang jadi kosong dan blok lain (angka, grafik) disembunyikan selama mencari.
    static func filter(_ blocks: [JSONValue], query: String) -> [JSONValue] {
        let word = query.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !word.isEmpty else { return blocks }
        func matches(_ text: String) -> Bool { text.range(of: word, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
        return blocks.compactMap { block in
            switch block["type"].text {
            case "list":
                let rows = block["items"].items.filter { item in
                    ["title", "subtitle", "overline"].contains { matches(item[$0].text) } || item["facts"].items.contains { matches($0["value"].text) }
                }
                return rows.isEmpty ? nil : .object(["type": .string("list"), "items": .array(rows)])
            case "section", "disclosure":
                let inner = filter(block["blocks"].items, query: word)
                return inner.isEmpty ? nil : .object(["type": .string("section"), "title": block["title"], "blocks": .array(inner)])
            default: return nil
            }
        }
    }
    /// Teks untuk dibagikan: judul dan fakta-fakta pada rincian.
    static func summary(_ title: String, blocks: [JSONValue]) -> String {
        var lines = [title]
        func visit(_ blocks: [JSONValue]) {
            for block in blocks {
                if block["type"].text == "facts" { lines += block["items"].items.map { "\($0["label"].text): \($0["value"].text)" } } else { visit(block["blocks"].items) }
            }
        }
        visit(blocks)
        return lines.joined(separator: "\n")
    }
    /// Garis luar semua bidang dalam GeoJSON (bujur, lintang); titik menjadi satu koordinat.
    static func outlines(_ geometry: JSONValue, depth: Int = 0) -> [[(Double, Double)]] {
        guard depth <= 8 else { return [] }
        func pair(_ value: JSONValue) -> (Double, Double)? {
            guard value.items.count >= 2, let x = value.items[0].number, let y = value.items[1].number else { return nil }
            return (x, y)
        }
        func lines(_ value: JSONValue, _ level: Int) -> [[(Double, Double)]] {
            guard level <= 6, let first = value.items.first else { return [] }
            if let point = pair(value), first.items.isEmpty { return [[point]] }
            if first.items.first?.number != nil { return [value.items.compactMap(pair)] }
            return value.items.flatMap { lines($0, level + 1) }
        }
        var parts: [JSONValue] = geometry["features"].items + geometry["geometries"].items
        if geometry["geometry"] != .null { parts.append(geometry["geometry"]) }
        let inner: [[(Double, Double)]] = parts.flatMap { outlines($0, depth: depth + 1) }
        return inner + lines(geometry["coordinates"], 0)
    }
}

/// Hitungan yang sama dengan simulasi di portal: luas x tarif x lama.
struct CostSimulator {
    let block: JSONValue
    private func number(_ name: String) -> Decimal { Decimal(string: block[name].text, locale: Locale(identifier: "en_US_POSIX")) ?? 0 }
    private func whole(_ name: String, _ fallback: Double) -> Int { max(1, Int(block[name].number ?? fallback)) }
    func years(_ scheme: String) -> ClosedRange<Int> {
        if scheme == "sewa" { let low = whole("lease_min", 1); return low...max(low, whole("lease_max", 1)) }
        let term = whole("uwt_term", 30)
        return term...term
    }
    func total(_ scheme: String, years: Int) -> Decimal { number("area") * number(scheme == "sewa" ? "lease_rate" : "uwt_rate") * Decimal(years) }
    func note(_ scheme: String) -> String {
        let range = years(scheme)
        if scheme == "sewa" { return "Masa sewa \(range.lowerBound)\(range.count > 1 ? "–\(range.upperBound)" : "") tahun. Perkiraan, belum termasuk pajak." }
        let fee = number("admin_fee")
        return "UWT untuk \(range.lowerBound) tahun\(fee > 0 ? " + biaya administrasi " + Self.rupiah(fee) : ""). Perkiraan."
    }
    static func rupiah(_ value: Decimal) -> String {
        var source = value, rounded = Decimal()
        NSDecimalRound(&rounded, &source, 0, .plain)
        var digits = "\(rounded)", result = ""
        let minus = digits.hasPrefix("-")
        if minus { digits.removeFirst() }
        for (index, digit) in digits.enumerated() {
            if index > 0 && (digits.count - index) % 3 == 0 { result.append(".") }
            result.append(digit)
        }
        return "Rp " + (minus ? "-" : "") + result
    }
}
