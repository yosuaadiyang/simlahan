import Foundation

struct NativeChartPoint: Identifiable, Equatable { let label: String, series: String; let value: Double; var color = ""; var id: String { label + "|" + series } }

/// Blok "chart" dari server; `full` = nilai penuh sumbu (100 untuk persen), `line` = garis, selain itu batang.
struct NativeChart: Equatable {
    let title: String, unit: String
    let points: [NativeChartPoint]
    let full: Double?
    let bars: Bool
    init(_ block: JSONValue) {
        title = block["title"].text; unit = block["unit"].text
        points = block["points"].items.compactMap { point in
            let value: Double
            switch point["value"] { case .number(let v): value = v; case .whole(let v): value = Double(v); default: return nil }
            return value.isFinite ? NativeChartPoint(label: point["label"].text, series: point["series"].text, value: value, color: point["color"].text) : nil
        }
        full = block["full"].number; bars = !block["line"].flag
    }
}

/// Label sumbu X: tanggal ISO menjadi dd-mm-yyyy; sama dengan Android chartLabel.
func chartLabel(_ raw: String) -> String { summaryValue(.string(raw)) }

/// Posisi X titik ke-index dari count; satu titik berada di tengah. Sama dengan Android chartX.
func chartX(index: Int, count: Int, inset: Double, width: Double) -> Double {
    count <= 1 ? inset + width / 2 : inset + Double(index) / Double(count - 1) * width
}

/// Indeks tanggal terdekat dari ketukan di x. Sama dengan Android chartIndexAt.
func chartIndex(at x: Double, total: Double, inset: Double, count: Int) -> Int {
    guard count > 1 else { return 0 }
    return min(count - 1, max(0, Int((((x - inset) / max(1, total - 2 * inset)) * Double(count - 1)).rounded())))
}

/// Angka desimal selalu berformat Indonesia (1.234,5), apa pun bahasa perangkat; sama dengan Android slDecimal.
func slDecimal(_ value: Double) -> String {
    let formatter = NumberFormatter()
    formatter.locale = Locale(identifier: "id_ID"); formatter.numberStyle = .decimal
    formatter.usesGroupingSeparator = true; formatter.groupingSeparator = "."; formatter.decimalSeparator = ","
    formatter.minimumFractionDigits = 0; formatter.maximumFractionDigits = 1
    return formatter.string(from: NSNumber(value: value)) ?? String(value)
}
