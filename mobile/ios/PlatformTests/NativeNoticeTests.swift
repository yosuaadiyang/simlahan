import XCTest
@testable import SimLahan

/// Kebijakan toko: pernyataan bukan aplikasi pemerintah + tautan sumber resmi.
final class NativeNoticeTests: XCTestCase {
    func testOfficialLinksAreHttpsGovernmentSites() {
        XCTAssertGreaterThanOrEqual(officialLinks.count, 4)
        for link in officialLinks {
            XCTAssertEqual(link.url.scheme, "https", link.url.absoluteString)
            XCTAssertTrue(link.url.host?.hasSuffix(".go.id") ?? false, link.url.absoluteString)
        }
        XCTAssertTrue(unofficialNotice.contains("bukan aplikasi resmi pemerintah"))
    }

    func testDisclaimerStripNamesUnofficialStatus() {
        XCTAssertTrue(unofficialBarText.hasPrefix("Bukan aplikasi resmi pemerintah"))
        XCTAssertFalse(unofficialAckKey.isEmpty)
    }
}
