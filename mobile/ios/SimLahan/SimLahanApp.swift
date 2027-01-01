import Combine
import QuickLook
import SwiftUI

@main @MainActor struct SimLahanApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) private var delegate
    @StateObject private var model = AppModel()
    var body: some Scene {
        WindowGroup {
            RootView().environmentObject(model).tint(SlColor.primary)
                #if DEBUG
                .preferredColorScheme(SlFixture.dark ? .dark : nil)
                #endif
        }
    }
}

/// Akar aplikasi: satu tumpukan navigasi per tab setelah masuk, atau halaman masuk sebelum itu.
/// Formulir, pratinjau berkas, dan kunci layar tampil di atasnya. Padanan Android: NativeApp.kt.
struct RootView: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.scenePhase) private var phase
    @AppStorage(unofficialAckKey) private var acknowledged = false
    private func screens(_ root: Route) -> some View {
        RouteView(route: root).navigationDestination(for: StackItem.self) { RouteView(route: $0.route) }
    }
    var body: some View {
        Group {
            if model.authenticated {
                // Ketuk tab yang sedang aktif memanggil select lagi: kembali ke akar, lalu ke atas daftar.
                TabView(selection: Binding(get: { model.tab }, set: { model.select($0) })) {
                    ForEach(model.tabs) { tab in
                        NavigationStack(path: model.path(tab)) { screens(model.root(tab)) }
                            .tabItem { Label(tab.label, systemImage: tab.symbol) }
                            .badge(tab == .command ? model.outboxCount : 0)
                            .tag(tab)
                    }
                }
            } else {
                NavigationStack(path: $model.guestPath) { screens(model.guest) }
            }
        }
        .onAppear { if !acknowledged { model.showUnofficial = true } }
        .sheet(isPresented: $model.showUnofficial) {
            UnofficialSourcesSheet(
                acknowledge: { acknowledged = true; model.showUnofficial = false },
                allSources: { acknowledged = true; model.showUnofficial = false; model.showSourcesPage = true })
                .interactiveDismissDisabled(!acknowledged)
        }
        .fullScreenCover(isPresented: $model.showSourcesPage) { OfficialSourcesPage { model.showSourcesPage = false }.environmentObject(model) }
        .sheet(item: Binding(get: { model.form }, set: { if $0 == nil { model.formDismissed() } })) { FormSheet(route: $0).environmentObject(model).tint(SlColor.primary) }
        // Selama formulir terbuka, berkas ditampilkan di atas formulirnya.
        .filePresenters(active: model.form == nil)
        .sensoryFeedback(.success, trigger: model.notice) { _, new in !new.isEmpty }
        .sensoryFeedback(.error, trigger: model.error) { _, new in !new.isEmpty }
        .onChange(of: phase) { old, new in
            if new == .background { model.enterBackground() } else if new == .active { model.enterForeground() }
            LockWindow.shared.update(model, hidden: new != .active)
        }
        .onChange(of: model.locked, initial: true) { LockWindow.shared.update(model, hidden: phase == .background) }
        .onReceive(AppShortcut.requested) { name in
            guard let name else { return }
            AppShortcut.requested.send(nil); model.openShortcut(name)
        }
    }
}

// MARK: - Berkas

/// Pratinjau berkas sistem (lihat, simpan, bagikan) dan foto 360°.
private struct FilePresenters: ViewModifier {
    @EnvironmentObject private var model: AppModel
    let active: Bool
    func body(content: Content) -> some View {
        content
            .quickLookPreview(Binding(get: { active ? model.document : nil }, set: { if active { model.document = $0 } }))
            .fullScreenCover(item: Binding(get: { active ? model.panorama : nil }, set: { if active { model.panorama = $0 } })) { NativePanoramaView(file: $0.file, title: $0.title).environmentObject(model) }
    }
}
extension View { func filePresenters(active: Bool) -> some View { modifier(FilePresenters(active: active)) } }

// MARK: - Kunci layar

/// Layar kunci di jendela sendiri supaya lembar dan pratinjau yang terbuka ikut tertutup, termasuk di pengalih aplikasi.
@MainActor private final class LockWindow {
    static let shared = LockWindow()
    private var window: UIWindow?
    func update(_ model: AppModel, hidden: Bool) {
        let covered = model.authenticated && (model.locked || (model.lockEnabled && hidden))
        guard covered else { window?.isHidden = true; window = nil; return }
        guard window == nil, let scene = UIApplication.shared.connectedScenes.compactMap({ $0 as? UIWindowScene }).first else { return }
        let window = UIWindow(windowScene: scene)
        window.windowLevel = .alert + 1
        window.rootViewController = UIHostingController(rootView: LockScreen().environmentObject(model))
        window.isHidden = false
        self.window = window
    }
}

private struct LockScreen: View {
    @EnvironmentObject private var model: AppModel
    var body: some View {
        VStack(spacing: 14) {
            Spacer()
            SlLogo(size: 84)
            Text("SimLahan terkunci").font(.title2.weight(.bold)).foregroundStyle(SlColor.text)
            if model.locked {
                Button { Task { await model.unlock() } } label: { Label("Buka kunci", systemImage: "lock.open").font(.headline).padding(.horizontal, 12) }
                    .buttonStyle(.borderedProminent).controlSize(.large).tint(SlColor.primary).padding(.top, 6)
            }
            Spacer()
        }
        .frame(maxWidth: .infinity).background(SlColor.bg.ignoresSafeArea())
        .slDisclaimer()
        .task(id: model.locked) { if model.locked { await model.unlock() } }
    }
}

// MARK: - Pintasan ikon aplikasi

/// Tekan lama ikon aplikasi: peta kawasan, data, atau lapangan (UIApplicationShortcutItems di Info.plist).
enum AppShortcut { @MainActor static let requested = CurrentValueSubject<String?, Never>(nil) }

final class AppDelegate: NSObject, UIApplicationDelegate {
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        if let item = options.shortcutItem { AppShortcut.requested.send(item.type) }
        let configuration = UISceneConfiguration(name: nil, sessionRole: session.role)
        configuration.delegateClass = SceneDelegate.self
        return configuration
    }
}

final class SceneDelegate: NSObject, UIWindowSceneDelegate {
    func windowScene(_ windowScene: UIWindowScene, performActionFor shortcutItem: UIApplicationShortcutItem, completionHandler: @escaping (Bool) -> Void) {
        AppShortcut.requested.send(shortcutItem.type); completionHandler(true)
    }
}

/// Gulir daftar yang terlihat ke atas (ketukan kedua pada tab aktif).
@MainActor func slScrollToTop() {
    func find(_ view: UIView) -> UIScrollView? {
        if view.isHidden || view.alpha == 0 { return nil }
        for child in view.subviews.reversed() { if let found = find(child) { return found } }
        guard let scroll = view as? UIScrollView, scroll.bounds.height > 240, scroll.contentSize.height > scroll.bounds.height else { return nil }
        return scroll
    }
    let window = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }.first
    guard let window, let scroll = find(window) else { return }
    scroll.setContentOffset(CGPoint(x: scroll.contentOffset.x, y: -scroll.adjustedContentInset.top), animated: true)
}
