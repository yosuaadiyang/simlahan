// Separate capture-only app target. This file and its fixtures are absent from SimLahan.app.
import SwiftUI
import Foundation

private enum StoreFixtures {
    static let data: JSONValue = {
        guard let url=Bundle.main.url(forResource:"scenes",withExtension:"json"),
              let data=try? Data(contentsOf:url), let value=try? JSONDecoder().decode(JSONValue.self,from:data) else { fatalError("Missing public screenshot fixture") }
        return value
    }()
}

private final class ScreenshotTransport: URLProtocol {
    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}
    override func startLoading() {
        let fixture=StoreFixtures.data
        let path=request.url?.path ?? ""
        let value: JSONValue
        if request.httpMethod != "GET" { value = .null }
        else if path.hasSuffix("/catalog/") || path.hasSuffix("/catalog") { value=fixture["catalog"] }
        else if path.hasSuffix("/command/") || path.hasSuffix("/command") { value=fixture["command"] }
        else if path.contains("resources/asetlahan.landasset/1") { value=fixture["schema"] }
        else if path.contains("resources/asetlahan.landasset") { value=fixture["records"] }
        else if path.contains("resources/portal.applications") { value=fixture["portal"] }
        else { value = .null }
        let status=value == .null ? 501 : 200
        let body=value == .null ? JSONValue.object(["detail":.string("Screenshot transport rejects this request.")]) : value
        let response=HTTPURLResponse(url:request.url!,statusCode:status,httpVersion:"HTTP/1.1",headerFields:["Content-Type":"application/json"])!
        client?.urlProtocol(self,didReceive:response,cacheStoragePolicy:.notAllowed)
        client?.urlProtocol(self,didLoad:Data(body.text.utf8)); client?.urlProtocolDidFinishLoading(self)
    }
}

@main @MainActor struct SimLahanCaptureApp: App {
    @StateObject private var model: AppModel
    private let scene: String
    init() {
        let args=ProcessInfo.processInfo.arguments
        let index=args.firstIndex(of:"--screenshot-scene")
        scene=index.flatMap { args.indices.contains($0+1) ? args[$0+1] : nil } ?? "01-beranda"
        let configuration=URLSessionConfiguration.ephemeral
        configuration.protocolClasses=[ScreenshotTransport.self]
        let model=AppModel(configuration:configuration)
        model.store.clear()
        try? model.store.setSession(access:"capture-only",refresh:"capture-only",owner:model.server+"|screenshot-example")
        model.authenticated=true
        model.catalog=StoreFixtures.data["catalog"]
        model.resources=model.catalog["resources"].items.map(Resource.init)
        _model=StateObject(wrappedValue:model)
    }
    var body: some Scene { WindowGroup { CaptureScene(scene:scene).environmentObject(model).tint(forest) } }
}

private struct CaptureScene: View {
    let scene: String
    private var asset: Resource { Resource(StoreFixtures.data["catalog"]["resources"].items[0]) }
    var body: some View {
        Group {
            switch scene {
            case "02-aset-lahan": NavigationStack { ResourceList(resource:asset) }
            case "03-detail-aset": NavigationStack { NativeFormView(route:RecordRoute(resource:asset,id:"1")) }
            case "04-pusat-komando": NavigationStack { NativeCommandView() }
            case "05-laporan-kegiatan": NavigationStack { WorkflowFormView(form:StoreFixtures.data["report"],command:true) }
            case "06-peta-bidang": NativeMapView(initial:StoreFixtures.data["geometry"],geometryType:"Geometry",readOnly:true,save:{_ in})
            case "07-grafik-wilayah": NavigationStack { CommandResultView(data:StoreFixtures.data["chart"],title:"Tren dukungan wilayah") }
            case "08-portal-pemohon": NavigationStack { ResourceList(resource:Resource(StoreFixtures.data["portal_resource"])) }
            default: RootView()
            }
        }.accessibilityIdentifier("store.scene."+scene)
    }
}
