import SwiftUI

@main @MainActor struct SimLahanApp: App {
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup { RootView().environmentObject(model).tint(forest).task { await model.restore() } }
    }
}
