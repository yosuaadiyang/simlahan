package id.web.ptijs.simlahan

import org.junit.Assert.*
import org.junit.Test

class ServerAddressTest {
    @Test fun acceptsInstitutionServerAndNormalizesTrailingSlash() {
        assertEquals("https://rempang.ptijs.web.id", ServerAddress.normalize(" rempang.ptijs.web.id/ "))
    }
    @Test fun rejectsCleartextCredentialsAndUnexpectedPaths() {
        for (input in listOf("http://example.org", "https://user:password@example.org", "https://example.org/path", "https://example.org?token=secret", "https://example.org#fragment", "file:///etc/passwd", "javascript:alert(1)")) {
            assertThrows(IllegalArgumentException::class.java) { ServerAddress.normalize(input) }
        }
    }
    @Test fun developmentExceptionOnlyAllowsLocalEmulator() {
        assertEquals("http://10.0.2.2:8000", ServerAddress.normalize("http://10.0.2.2:8000", true))
        assertThrows(IllegalArgumentException::class.java) { ServerAddress.normalize("http://10.0.2.2:8000") }
        assertThrows(IllegalArgumentException::class.java) { ServerAddress.normalize("http://example.org", true) }
    }
}
