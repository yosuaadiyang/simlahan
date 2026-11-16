import Foundation

enum NativeMultipart {
    static let maximumBytes=260*1024*1024
    private static func quoted(_ value: String) -> String {
        value.replacingOccurrences(of:"\\",with:"_").replacingOccurrences(of:"\"",with:"_").replacingOccurrences(of:"\r",with:"_").replacingOccurrences(of:"\n",with:"_").replacingOccurrences(of:"\0",with:"_")
    }
    static func prepare(body: JSONValue?, files: [String:URL], boundary: String, directory: URL=FileManager.default.temporaryDirectory) async throws -> URL {
        let worker=Task.detached(priority:.userInitiated) { () throws -> URL in
            let target=directory.appendingPathComponent("upload-"+UUID().uuidString)
            guard FileManager.default.createFile(atPath:target.path,contents:nil,attributes:[.posixPermissions:0o600]) else { throw CocoaError(.fileWriteUnknown) }
            do {
                let output=try FileHandle(forWritingTo:target); defer { try? output.close() }
                var total=0
                func write(_ data: Data) throws {
                    try Task.checkCancellation(); total += data.count
                    guard total<=maximumBytes else { throw CocoaError(.fileReadTooLarge) }
                    try output.write(contentsOf:data)
                }
                func line(_ value: String) throws { try write(Data((value+"\r\n").utf8)) }
                for name in (body?.dictionary ?? [:]).keys.sorted() {
                    let value=body?[name] ?? .null
                    let values: [JSONValue]; if case .array(let items)=value { values=items } else { values=[value] }
                    for item in values {
                        try line("--"+boundary); try line("Content-Disposition: form-data; name=\"\(quoted(name))\""); try line("")
                        try line(item == .bool(true) ? "on" : item == .bool(false) ? "" : item.text)
                    }
                }
                for key in files.keys.sorted() {
                    let file=files[key]!
                    let name=key.components(separatedBy:"\u{001f}")[0]
                    try line("--"+boundary); try line("Content-Disposition: form-data; name=\"\(quoted(name))\"; filename=\"\(quoted(file.lastPathComponent))\"")
                    try line("Content-Type: application/octet-stream"); try line("")
                    let input=try FileHandle(forReadingFrom:file); defer { try? input.close() }
                    var size=0
                    while let chunk=try input.read(upToCount:65536), !chunk.isEmpty {
                        size += chunk.count
                        guard size<=NativeFileImport.maximumBytes else { throw CocoaError(.fileReadTooLarge) }
                        try write(chunk)
                    }
                    try line("")
                }
                try line("--"+boundary+"--")
                return target
            } catch { try? FileManager.default.removeItem(at:target); throw error }
        }
        return try await withTaskCancellationHandler { try await worker.value } onCancel: { worker.cancel() }
    }
}
