import Foundation

enum NativeFileImport {
    static let maximumBytes = 25 * 1024 * 1024
    static func copy(_ url: URL, directory: URL = FileManager.default.temporaryDirectory) async throws -> URL {
        try await Task.detached(priority: .userInitiated) {
            #if canImport(UIKit)
            let access = url.startAccessingSecurityScopedResource()
            defer { if access { url.stopAccessingSecurityScopedResource() } }
            #endif
            let size = try url.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
            guard size <= maximumBytes else { throw CocoaError(.fileReadTooLarge) }
            let suffix = url.pathExtension.isEmpty ? "bin" : url.pathExtension
            let target = directory.appendingPathComponent(UUID().uuidString).appendingPathExtension(suffix)
            do {
                let input = try FileHandle(forReadingFrom: url)
                defer { try? input.close() }
                guard FileManager.default.createFile(atPath: target.path, contents: nil) else { throw CocoaError(.fileWriteUnknown) }
                let output = try FileHandle(forWritingTo: target)
                defer { try? output.close() }
                var total = 0
                while let chunk = try input.read(upToCount: 65536), !chunk.isEmpty {
                    try Task.checkCancellation()
                    total += chunk.count
                    guard total <= maximumBytes else { throw CocoaError(.fileReadTooLarge) }
                    try output.write(contentsOf: chunk)
                }
                return target
            } catch { try? FileManager.default.removeItem(at: target); throw error }
        }.value
    }
}
