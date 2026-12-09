import SwiftUI
import Charts

struct NativeCharts: View {
    let data: JSONValue
    var body: some View { ForEach(NativeChartData.charts(data)) { NativeChartView(chart:$0) } }
}
struct NativeChartView: View {
    let chart: NativeChart
    @State private var selected: String?
    private var labels: [String] { var result: [String]=[]; for p in chart.points where !result.contains(p.label) { result.append(p.label) }; return result }
    private var current: String { selected ?? labels.first ?? "" }
    private var series: [String] { var result: [String]=[]; for p in chart.points where !result.contains(p.series) { result.append(p.series) }; return result }
    private let palette = [SlColor.success600, SlColor.primary, SlColor.danger600]
    private func color(_ name: String) -> Color { palette[max(0, series.firstIndex(of: name) ?? 0) % palette.count] }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(chart.title).font(SlType.titleMedium).foregroundStyle(SlColor.gray950)
            Text("0–\(slDecimal(chart.percent ? 100 : max(1, chart.points.map(\.value).max() ?? 1))) \(chart.unit)").font(SlType.labelSmall).foregroundStyle(SlColor.textMuted)
            Chart(chart.points) { point in
                if chart.bars { BarMark(x: .value("Tanggal / indikator", point.label), y: .value(chart.unit, point.value)).foregroundStyle(by: .value("Seri", point.series)) }
                else {
                    LineMark(x: .value("Tanggal / indikator", point.label), y: .value(chart.unit, point.value)).foregroundStyle(by: .value("Seri", point.series))
                        .lineStyle(StrokeStyle(lineWidth: 2.5, lineCap: .round, lineJoin: .round))
                    PointMark(x: .value("Tanggal / indikator", point.label), y: .value(chart.unit, point.value)).foregroundStyle(by: .value("Seri", point.series))
                        .symbolSize(point.label == current ? 80 : 24)
                }
            }
            .chartForegroundStyleScale(domain: series, range: series.map { color($0) })
            .chartLegend(.hidden)
            .chartYScale(domain: 0...(chart.percent ? 100 : max(1, chart.points.map(\.value).max() ?? 1)))
            .chartXAxis { AxisMarks { _ in AxisValueLabel().font(.sl(11)).foregroundStyle(SlColor.textMuted) } }
            .chartYAxis { AxisMarks { _ in AxisGridLine().foregroundStyle(SlColor.gray200); AxisValueLabel().font(.sl(11)).foregroundStyle(SlColor.textMuted) } }
            .chartXSelection(value: $selected).frame(height: 190)
            if labels.count > 1 {
                Slider(value: Binding(get: { Double(labels.firstIndex(of: current) ?? 0) }, set: { selected = labels[min(labels.count - 1, max(0, Int($0.rounded())))] }),
                       in: 0...Double(labels.count - 1), step: 1).tint(SlColor.primary)
                    .accessibilityLabel("Tanggal / indikator").accessibilityValue(current)
            }
            Text(current).font(SlType.label).foregroundStyle(SlColor.gray950)
            ForEach(chart.points.filter { $0.label == current }) { point in
                HStack(spacing: 6) {
                    Circle().fill(color(point.series)).frame(width: 10, height: 10)
                    Text("\(point.series): \(slDecimal(point.value)) \(chart.unit)").font(SlType.bodySmall).foregroundStyle(SlColor.text)
                }
            }
        }
        .slCard()
    }
}

/// Angka desimal selalu berformat Indonesia (1.234,5), apa pun bahasa perangkat; sama dengan Android slDecimal.
func slDecimal(_ value: Double) -> String {
    let formatter = NumberFormatter()
    formatter.locale = Locale(identifier: "id_ID"); formatter.numberStyle = .decimal
    formatter.usesGroupingSeparator = true; formatter.groupingSeparator = "."; formatter.decimalSeparator = ","
    formatter.minimumFractionDigits = 1; formatter.maximumFractionDigits = 1
    return formatter.string(from: NSNumber(value: value)) ?? String(value)
}
