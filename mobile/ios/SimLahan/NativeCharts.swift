import SwiftUI

struct NativeCharts: View {
    let data: JSONValue
    /// Satu bagian daftar bergrup per grafik.
    var body: some View { ForEach(NativeChartData.charts(data)) { chart in Section { NativeChartView(chart: chart) } } }
}
/// Grafik digambar sendiri dengan ukuran yang sama persis dengan Android NativeChartView:
/// tinggi 170, 5 garis bantu, satu titik di tengah, label tanggal sekali bila hanya satu tanggal.
struct NativeChartView: View {
    let chart: NativeChart
    @State private var selected: String?
    private var labels: [String] { var result: [String]=[]; for p in chart.points where !result.contains(p.label) { result.append(p.label) }; return result }
    private var current: String { selected ?? labels.first ?? "" }
    private var series: [String] { var result: [String]=[]; for p in chart.points where !result.contains(p.series) { result.append(p.series) }; return result }
    private var top: Double { chart.percent ? 100 : max(1, chart.points.map(\.value).max() ?? 1) }
    private let palette = [SlColor.success600, SlColor.primary, SlColor.danger600]
    private func color(_ name: String) -> Color { palette[max(0, series.firstIndex(of: name) ?? 0) % palette.count] }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(chart.title).font(SlType.titleMedium).foregroundStyle(SlColor.gray950)
            Text("0–\(slDecimal(top)) \(chart.unit)").font(SlType.labelSmall).foregroundStyle(SlColor.textMuted)
            GeometryReader { proxy in
                Canvas { context, size in draw(&context, size) }
                    .contentShape(Rectangle())
                    .onTapGesture(coordinateSpace: .local) { location in
                        let index = chartIndex(at: location.x, total: proxy.size.width, inset: 8, count: labels.count)
                        if labels.indices.contains(index) { selected = labels[index] }
                    }
            }
            .frame(height: 170)
            .accessibilityElement().accessibilityLabel(chart.title)
            if labels.count == 1 {
                Text(chartLabel(labels[0])).font(SlType.labelSmall).foregroundStyle(SlColor.textMuted).frame(maxWidth: .infinity)
            } else if let first = labels.first, let last = labels.last {
                HStack { Text(chartLabel(first)); Spacer(); Text(chartLabel(last)) }.font(SlType.labelSmall).foregroundStyle(SlColor.textMuted)
            }
            if labels.count > 1 {
                Slider(value: Binding(get: { Double(labels.firstIndex(of: current) ?? 0) }, set: { selected = labels[min(labels.count - 1, max(0, Int($0.rounded())))] }),
                       in: 0...Double(labels.count - 1), step: 1).tint(SlColor.primary)
                    .accessibilityLabel("Tanggal / indikator").accessibilityValue(chartLabel(current))
            }
            Text(chartLabel(current)).font(SlType.label).foregroundStyle(SlColor.gray950)
            ForEach(chart.points.filter { $0.label == current }) { point in
                HStack(spacing: 6) {
                    Circle().fill(color(point.series)).frame(width: 10, height: 10)
                    Text("\(point.series): \(slDecimal(point.value)) \(chart.unit)").font(SlType.bodySmall).foregroundStyle(SlColor.text)
                }
            }
        }
        .padding(.vertical, 6)
    }

    private func draw(_ context: inout GraphicsContext, _ size: CGSize) {
        let inset: CGFloat = 8, width = size.width - 2 * inset, height = size.height - 12, pad: CGFloat = 6
        for i in 0..<5 {
            let y = pad + (height - pad) * CGFloat(i) / 4
            var line = Path(); line.move(to: CGPoint(x: inset, y: y)); line.addLine(to: CGPoint(x: inset + width, y: y))
            context.stroke(line, with: .color(SlColor.gray200), lineWidth: 1)
        }
        func x(_ label: String) -> CGFloat { chartX(index: labels.firstIndex(of: label) ?? 0, count: labels.count, inset: inset, width: width) }
        func y(_ value: Double) -> CGFloat { pad + (height - pad) * (1 - CGFloat(min(1, max(0, value / top)))) }
        for name in series {
            let tint = color(name)
            let points = chart.points.filter { $0.series == name }
            if chart.bars {
                let barWidth = min(14, width / CGFloat(max(1, labels.count)) * 0.6)
                for p in points {
                    var bar = Path(); bar.move(to: CGPoint(x: x(p.label), y: y(0))); bar.addLine(to: CGPoint(x: x(p.label), y: y(p.value)))
                    context.stroke(bar, with: .color(tint), lineWidth: barWidth)
                }
            } else {
                var path = Path()
                for (i, p) in points.enumerated() { let point = CGPoint(x: x(p.label), y: y(p.value)); if i == 0 { path.move(to: point) } else { path.addLine(to: point) } }
                context.stroke(path, with: .color(tint), style: StrokeStyle(lineWidth: 2.5, lineCap: .round, lineJoin: .round))
                for p in points {
                    let r: CGFloat = p.label == current ? 5 : 3
                    context.fill(Path(ellipseIn: CGRect(x: x(p.label) - r, y: y(p.value) - r, width: 2 * r, height: 2 * r)), with: .color(tint))
                }
            }
        }
    }
}

/// Label sumbu X: tanggal ISO menjadi dd-mm-yyyy; sama dengan Android chartLabel.
func chartLabel(_ raw: String) -> String { summaryValue(.string(raw)) }

/// Posisi X titik ke-index dari count; satu titik berada di tengah. Sama dengan Android chartX.
func chartX(index: Int, count: Int, inset: CGFloat, width: CGFloat) -> CGFloat {
    count <= 1 ? inset + width / 2 : inset + CGFloat(index) / CGFloat(count - 1) * width
}

/// Indeks tanggal terdekat dari ketukan di x. Sama dengan Android chartIndexAt.
func chartIndex(at x: CGFloat, total: CGFloat, inset: CGFloat, count: Int) -> Int {
    guard count > 1 else { return 0 }
    return min(count - 1, max(0, Int((((x - inset) / max(1, total - 2 * inset)) * CGFloat(count - 1)).rounded())))
}

/// Angka desimal selalu berformat Indonesia (1.234,5), apa pun bahasa perangkat; sama dengan Android slDecimal.
func slDecimal(_ value: Double) -> String {
    let formatter = NumberFormatter()
    formatter.locale = Locale(identifier: "id_ID"); formatter.numberStyle = .decimal
    formatter.usesGroupingSeparator = true; formatter.groupingSeparator = "."; formatter.decimalSeparator = ","
    formatter.minimumFractionDigits = 1; formatter.maximumFractionDigits = 1
    return formatter.string(from: NSNumber(value: value)) ?? String(value)
}
