import SwiftUI

/// Grafik digambar sendiri dengan ukuran yang sama dengan Android NativeChartView. Mulai dari nilai terbaru; ketuk atau geser mendatar untuk membaca nilai lain.
struct NativeChartView: View {
    let chart: NativeChart
    @State private var selected: String?
    private let labels: [String], series: [String]
    private let top: Double
    init(chart: NativeChart) {
        self.chart = chart
        var labels: [String] = [], series: [String] = []
        for point in chart.points { if !labels.contains(point.label) { labels.append(point.label) }; if !series.contains(point.series) { series.append(point.series) } }
        self.labels = labels; self.series = series
        top = chart.full ?? max(1, chart.points.map(\.value).max() ?? 1)
    }
    private var current: String { selected ?? labels.last ?? "" }
    /// Warna seri dari server, sama dengan batang dan peta; tanpa itu biru merek.
    private func color(_ name: String) -> Color { chart.points.first { $0.series == name }.flatMap { slServerColor($0.color) } ?? SlColor.primary }
    private func text(_ value: Double) -> String { slDecimal(value) + (chart.unit.isEmpty ? "" : chart.unit == "%" ? "%" : " " + chart.unit) }
    private func choose(_ x: CGFloat, _ width: CGFloat) {
        let index = chartIndex(at: x, total: width, inset: 8, count: labels.count)
        if labels.indices.contains(index) { selected = labels[index] }
    }
    private func step(_ by: Int) { if let now = labels.firstIndex(of: current) { selected = labels[min(labels.count - 1, max(0, now + by))] } }
    private var values: [NativeChartPoint] { chart.points.filter { $0.label == current } }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if !chart.title.isEmpty { Text(chart.title).font(.headline).foregroundStyle(SlColor.text) }
            SlFlow(spacing: 12) {
                Text(chartLabel(current)).font(.subheadline.weight(.semibold)).foregroundStyle(SlColor.text)
                ForEach(values) { point in
                    HStack(spacing: 6) {
                        Circle().fill(color(point.series)).frame(width: 8, height: 8)
                        Text([point.series, text(point.value)].filter { !$0.isEmpty }.joined(separator: " ")).font(.subheadline).monospacedDigit().foregroundStyle(SlColor.textMuted)
                    }
                }
            }
            GeometryReader { proxy in
                Canvas { context, size in draw(&context, size) }
                    .contentShape(Rectangle())
                    .onTapGesture(coordinateSpace: .local) { choose($0.x, proxy.size.width) }
                    // Hanya geseran mendatar; geseran tegak tetap menggulir halaman.
                    .simultaneousGesture(DragGesture(minimumDistance: 12).onChanged { if abs($0.translation.width) > abs($0.translation.height) { choose($0.location.x, proxy.size.width) } })
            }
            .frame(height: 170)
            HStack {
                if let first = labels.first { Text(chartLabel(first)).frame(maxWidth: labels.count == 1 ? .infinity : nil) }
                if labels.count > 1, let last = labels.last { Spacer(); Text(chartLabel(last)) }
            }
            .font(.caption).foregroundStyle(SlColor.textMuted)
        }
        .padding(.vertical, 6)
        .sensoryFeedback(.selection, trigger: current)
        .accessibilityElement(children: .ignore).accessibilityLabel(chart.title.isEmpty ? "Grafik" : chart.title)
        .accessibilityValue(chartLabel(current) + ": " + values.map { [$0.series, text($0.value)].filter { !$0.isEmpty }.joined(separator: " ") }.joined(separator: ", "))
        .accessibilityAdjustableAction { step($0 == .increment ? 1 : -1) }
    }

    private func draw(_ context: inout GraphicsContext, _ size: CGSize) {
        let inset: CGFloat = 8, width = size.width - 2 * inset, height = size.height - 12, pad: CGFloat = 6
        for i in 0..<5 {
            let y = pad + (height - pad) * CGFloat(i) / 4
            var line = Path(); line.move(to: CGPoint(x: inset, y: y)); line.addLine(to: CGPoint(x: inset + width, y: y))
            context.stroke(line, with: .color(SlColor.gray200), lineWidth: 0.5)
        }
        func x(_ label: String) -> CGFloat { CGFloat(chartX(index: labels.firstIndex(of: label) ?? 0, count: labels.count, inset: Double(inset), width: Double(width))) }
        func y(_ value: Double) -> CGFloat { pad + (height - pad) * (1 - CGFloat(min(1, max(0, value / top)))) }
        if !chart.bars {
            var guide = Path(); guide.move(to: CGPoint(x: x(current), y: pad)); guide.addLine(to: CGPoint(x: x(current), y: height))
            context.stroke(guide, with: .color(SlColor.textMuted.opacity(0.5)), style: StrokeStyle(lineWidth: 1, dash: [3, 3]))
        }
        for name in series {
            let tint = color(name), points = chart.points.filter { $0.series == name }
            if chart.bars {
                let barWidth = min(18, width / CGFloat(max(1, labels.count)) * 0.6)
                for p in points {
                    let base = y(0), high = min(y(p.value), base - 1)
                    let bar = Path(roundedRect: CGRect(x: x(p.label) - barWidth / 2, y: high, width: barWidth, height: base - high), cornerRadius: min(4, barWidth / 2))
                    context.fill(bar, with: .color(tint.opacity(p.label == current ? 1 : 0.45)))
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
