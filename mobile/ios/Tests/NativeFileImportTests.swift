import XCTest
import Foundation
@testable import SimLahan

final class NativeFileImportTests: XCTestCase {
    func testOversizedFileIsRejectedWithoutCopyingToCache() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let output = root.appendingPathComponent("output")
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let input = root.appendingPathComponent("large.gpkg")
        XCTAssertTrue(FileManager.default.createFile(atPath: input.path, contents: nil))
        let handle = try FileHandle(forWritingTo: input)
        try handle.truncate(atOffset: UInt64(NativeFileImport.maximumBytes + 1))
        try handle.close()
        do { _ = try await NativeFileImport.copy(input, directory: output); XCTFail("Oversized file was accepted") }
        catch let error as CocoaError { XCTAssertEqual(error.code, .fileReadTooLarge) }
        XCTAssertTrue(try FileManager.default.contentsOfDirectory(atPath: output.path).isEmpty)
    }
    func testSuccessfulImportPreservesGISFormatAndFileContent() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let output = root.appendingPathComponent("output")
        try FileManager.default.createDirectory(at: output, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: root) }
        let input = root.appendingPathComponent("field-data.gpkg")
        let content = Data("SQLite format 3\0test fixture".utf8)
        try content.write(to: input)
        let result = try await NativeFileImport.copy(input, directory: output)
        XCTAssertEqual(result.pathExtension, "gpkg")
        XCTAssertEqual(try Data(contentsOf: result), content)
    }
}
