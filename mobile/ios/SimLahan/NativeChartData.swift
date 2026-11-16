import Foundation

struct NativeChartPoint: Identifiable { let label: String, series: String; let value: Double; var id: String { label+"|"+series } }
struct NativeChart: Identifiable { let title: String, unit: String; let points: [NativeChartPoint]; var percent=false; var bars=false; var id: String { title } }
enum NativeChartData {
    static func charts(_ data: JSONValue) -> [NativeChart] {
        var charts: [NativeChart]=[]
        func add(_ title: String,_ unit: String,_ rows: [JSONValue],_ keys: [(String,String)],label: String="date",percent: Bool=false) {
            let points: [NativeChartPoint]=rows.flatMap { row in keys.compactMap { key,name -> NativeChartPoint? in
                let value: Double
                switch row[key] { case .number(let v): value=v; case .whole(let v): value=Double(v); default:return nil }
                guard value.isFinite else { return nil }
                return NativeChartPoint(label:row[label].text,series:name,value:value)
            } }
            if !points.isEmpty { charts.append(NativeChart(title:title,unit:unit,points:points,percent:percent,bars:title != "Tren dukungan")) }
        }
        add("Tren dukungan","%",data["trend"].items,[("pro_pct","Mendukung"),("neutral_pct","Netral"),("contra_pct","Menolak")],percent:true)
        let detail=data["detail"], daily=detail["daily"].items
        let rows=daily.count<=62 ? daily : detail["weekly"].items
        let label=daily.count<=62 ? "date" : "week"
        add("Kegiatan","kegiatan",rows,[("activities","Kegiatan")],label:label)
        add("Poin usaha","poin",rows,[("points","Poin")],label:label)
        add("Profil kinerja","%",detail["radar"].items,[("value","Nilai")],label:"label",percent:true)
        return charts
    }
}
