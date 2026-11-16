import XCTest
import Foundation
@testable import SimLahan

final class NativeMultipartTests: XCTestCase {
    func testFieldsRepeatedFilesAndHeaderEscaping() async throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        defer { try? FileManager.default.removeItem(at:root) }
        let input=root.appendingPathComponent("foto\"\r\nInjected.jpg")
        try Data("photo-data".utf8).write(to:input)
        let fields: JSONValue = .object(["aktif":.bool(true),"pilihan":.array([.string("a"),.string("b")])])
        let output=try await NativeMultipart.prepare(body:fields,files:["photos":input,"photos\u{001f}1":input],boundary:"test-boundary",directory:root)
        let text=try String(contentsOf:output,encoding:.utf8)
        XCTAssertTrue(text.contains("name=\"aktif\"\r\n\r\non\r\n"))
        XCTAssertEqual(text.components(separatedBy:"name=\"pilihan\"").count-1,2)
        XCTAssertEqual(text.components(separatedBy:"name=\"photos\"").count-1,2)
        XCTAssertFalse(text.contains("\u{001f}")); XCTAssertFalse(text.contains("\r\nInjected"))
        XCTAssertTrue(text.hasSuffix("--test-boundary--\r\n"))
    }
    func testMultipleAttachmentsCanExceedTheOldCombined26MBCap() async throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at:root,withIntermediateDirectories:true)
        defer { try? FileManager.default.removeItem(at:root) }
        let input=root.appendingPathComponent("photo.jpg")
        XCTAssertTrue(FileManager.default.createFile(atPath:input.path,contents:nil))
        let handle=try FileHandle(forWritingTo:input); try handle.truncate(atOffset:14*1024*1024); try handle.close()
        let output=try await NativeMultipart.prepare(body:nil,files:["photos":input,"photos\u{001f}1":input],boundary:"test",directory:root)
        let size=try output.resourceValues(forKeys:[.fileSizeKey]).fileSize ?? 0
        XCTAssertGreaterThan(size,28*1024*1024)
    }
    func testOversizedAttachmentRemovesPartialUpload() async throws {
        let root=FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let output=root.appendingPathComponent("output")
        try FileManager.default.createDirectory(at:output,withIntermediateDirectories:true)
        defer { try? FileManager.default.removeItem(at:root) }
        let input=root.appendingPathComponent("oversized.jpg")
        XCTAssertTrue(FileManager.default.createFile(atPath:input.path,contents:nil))
        let handle=try FileHandle(forWritingTo:input); try handle.truncate(atOffset:UInt64(NativeFileImport.maximumBytes+1)); try handle.close()
        do { _=try await NativeMultipart.prepare(body:nil,files:["photo":input],boundary:"test",directory:output); XCTFail("Oversized file was accepted") }
        catch let error as CocoaError { XCTAssertEqual(error.code,.fileReadTooLarge) }
        XCTAssertTrue(try FileManager.default.contentsOfDirectory(atPath:output.path).isEmpty)
    }
}
