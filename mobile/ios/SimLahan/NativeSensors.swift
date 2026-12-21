import SwiftUI
import AVFoundation
import CoreLocation

final class NativeVoiceRecorder: NSObject, ObservableObject, AVAudioRecorderDelegate {
    @Published var recording = false
    @Published var completed: URL?
    @Published var message = ""
    private var recorder: AVAudioRecorder?
    func begin() {
        AVAudioSession.sharedInstance().requestRecordPermission { [weak self] granted in
            DispatchQueue.main.async {
                guard let self else { return }
                guard granted else { self.message = "Izin mikrofon ditolak. Anda tetap dapat memilih berkas suara."; return }
                do {
                    let session = AVAudioSession.sharedInstance()
                    try session.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
                    try session.setActive(true)
                    let target = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".m4a")
                    let audio = try AVAudioRecorder(url: target, settings: [AVFormatIDKey: kAudioFormatMPEG4AAC, AVSampleRateKey: 44100, AVNumberOfChannelsKey: 1, AVEncoderBitRateKey: 64000])
                    audio.delegate = self
                    guard audio.record(forDuration: 180) else { throw CocoaError(.fileWriteUnknown) }
                    self.recorder = audio; self.recording = true; self.message = "Sedang merekam · maksimal 3 menit"
                } catch { self.message = "Rekaman belum dapat dimulai. Periksa mikrofon atau pilih berkas suara." }
            }
        }
    }
    func finish() {
        guard let recorder else { return }
        recorder.stop(); completed = recorder.url; self.recorder = nil; recording = false
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        message = "Rekaman dipilih sebagai lampiran."
    }
    func audioRecorderDidFinishRecording(_ recorder: AVAudioRecorder, successfully flag: Bool) {
        recording = false
        if flag { completed = recorder.url; message = "Rekaman dipilih sebagai lampiran." }
        else { message = "Rekaman belum tersimpan. Silakan coba kembali." }
        self.recorder = nil; try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}

struct VoiceRecorderControl: View {
    @Environment(\.scenePhase) private var phase
    @StateObject private var recorder = NativeVoiceRecorder()
    @Binding var file: URL?
    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Button { if recorder.recording { recorder.finish() } else { recorder.begin() } } label: {
                Label(recorder.recording ? "Selesai rekam" : "Rekam suara", systemImage: recorder.recording ? "stop.circle.fill" : "mic")
            }
            .foregroundStyle(recorder.recording ? SlColor.danger600 : SlColor.link)
            if !recorder.message.isEmpty { Text(recorder.message).font(.footnote).foregroundStyle(SlColor.textMuted) }
        }
        .onReceive(recorder.$completed) { if let url = $0 { file = url } }
        .onChange(of: phase) { _, value in if value != .active { recorder.finish() } }
        .onDisappear { recorder.finish() }
    }
}

struct LivePositionControl: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.scenePhase) private var phase
    @StateObject private var location = NativeLocation()
    let path: String
    @State private var sharing = false
    @State private var lastSent = Date.distantPast
    @State private var pending: Task<Void, Never>?
    @State private var message = ""
    private func stop() {
        sharing = false; location.stopTracking(); message = "Perangkat berhenti memperbarui posisi."
        let previous = pending
        let owner = model.store.owner
        pending = Task { await previous?.value; guard model.store.owner == owner else { return }; var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: path)]; _ = try? await model.api.call("rpc/?" + (c.percentEncodedQuery ?? ""), method: "POST", body: .object(["stop": .string("1")])) }
    }
    var body: some View {
        let status = message.isEmpty ? location.message : message
        Toggle(isOn: Binding(get: { sharing }, set: { value in if value { sharing = true; location.startTracking() } else { stop() } })) {
            HStack(spacing: 14) {
                SlIconTile(icon: .locate, color: sharing ? SlColor.success600 : nil)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Bagikan posisi Live").foregroundStyle(SlColor.text)
                    Text(status.isEmpty ? "Aktif selama layar ini terbuka" : status).font(.footnote)
                        .foregroundStyle(sharing ? SlColor.success700 : SlColor.textMuted)
                }
            }
        }
        .tint(SlColor.success600)
        .onReceive(location.$position) { point in
            guard sharing, phase == .active, let point, Date().timeIntervalSince(lastSent) >= 15 else { return }
            lastSent = Date()
            let previous = pending
            let owner = model.store.owner
            pending = Task {
                await previous?.value
                guard sharing && model.store.owner == owner else { return }
                var c = URLComponents(); c.queryItems = [URLQueryItem(name: "path", value: path)]
                do { _ = try await model.api.call("rpc/?" + (c.percentEncodedQuery ?? ""), method: "POST", body: .object(["lat": .number(point.latitude), "lng": .number(point.longitude), "accuracy": .number(location.accuracy)])); message = "Posisi sedang dibagikan." }
                catch { message = "Posisi belum terkirim. Periksa jaringan." }
            }
        }
        .onChange(of: phase) { _, value in if value != .active && sharing { stop() } }
        .onDisappear { if sharing { stop() } }
    }
}
