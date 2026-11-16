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
    var body: some View {
        VStack(alignment:.leading,spacing:10) {
            Text(chart.title).font(.headline)
            Chart(chart.points) { point in
                if chart.bars { BarMark(x:.value("Tanggal / indikator",point.label),y:.value(chart.unit,point.value)) }
                else {
                LineMark(x:.value("Tanggal / indikator",point.label),y:.value(chart.unit,point.value)).foregroundStyle(by:.value("Seri",point.series))
                PointMark(x:.value("Tanggal / indikator",point.label),y:.value(chart.unit,point.value)).foregroundStyle(by:.value("Seri",point.series))
                }
            }.chartYScale(domain:0...(chart.percent ? 100 : max(1,chart.points.map(\.value).max() ?? 1)))
                .chartXSelection(value:$selected).frame(height:190)
            Picker("Tanggal / indikator",selection:Binding(get:{current},set:{selected=$0})) { ForEach(labels,id:\.self) { Text($0).tag($0) } }
            ForEach(chart.points.filter { $0.label==current }) { point in Text("\(point.series): \(point.value,specifier:"%.1f") \(chart.unit)").font(.caption) }
        }.padding(.vertical,8)
    }
}
