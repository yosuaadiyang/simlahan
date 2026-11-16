import Foundation

enum NativeTiles {
    static func url(_ spec: JSONValue, z: Int, x: Int, y: Int) -> URL? {
        guard (0...22).contains(z), x >= 0, y >= 0, x < (1 << z), y < (1 << z) else { return nil }
        let wms = spec["wms"].text
        var target = wms.isEmpty ? spec["url"].text : wms
        for (key, value) in ["{s}": "a", "{z}": String(z), "{x}": String(x), "{y}": String(y), "{-y}": String((1 << z) - y - 1), "{r}": ""] { target = target.replacingOccurrences(of: key, with: value) }
        guard var c = URLComponents(string: target), c.scheme == "https", c.host != nil, c.user == nil, c.password == nil, c.fragment == nil else { return nil }
        if !wms.isEmpty {
            guard !spec["layers"].text.isEmpty else { return nil }
            let span = 40075016.68557849 / pow(2, Double(z))
            let west = -20037508.342789244 + Double(x) * span, north = 20037508.342789244 - Double(y) * span
            let bbox = [west,north-span,west+span,north].map { String($0) }.joined(separator:",")
            let params: [String:String] = ["SERVICE":"WMS", "REQUEST":"GetMap", "VERSION":"1.1.1", "SRS":"EPSG:3857", "LAYERS":spec["layers"].text, "STYLES":"", "FORMAT":"image/png", "TRANSPARENT":"true", "WIDTH":"256", "HEIGHT":"256", "BBOX":bbox]
            var items: [URLQueryItem] = (c.queryItems ?? []).filter { params[$0.name.uppercased()] == nil }
            for key in params.keys.sorted() { items.append(URLQueryItem(name:key,value:params[key])) }
            c.queryItems=items
        }
        return c.url
    }
}
