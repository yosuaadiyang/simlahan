package id.web.ptijs.simlahan

import android.graphics.Bitmap
import java.nio.file.Files
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class NativePanoramaTest {
    @Test fun largePanoramaIsDownsampledBeforeTextureAllocation() {
        val file = Files.createTempFile("native-panorama-", ".png").toFile()
        try {
            val source = Bitmap.createBitmap(3000, 1500, Bitmap.Config.ARGB_8888)
            try { file.outputStream().use { assertTrue(source.compress(Bitmap.CompressFormat.PNG, 100, it)) } }
            finally { source.recycle() }
            val decoded = panoramaBitmap(file, 1024)
            try {
                assertTrue(decoded.width in 1..1024)
                assertTrue(decoded.height in 1..1024)
            } finally { decoded.recycle() }
        } finally { file.delete() }
    }

    @Test fun invalidPanoramaIsRejectedBeforeTextureAllocation() {
        val file = Files.createTempFile("native-panorama-", ".jpg").toFile()
        try {
            file.writeText("This is not an image")
            assertTrue(runCatching { panoramaBitmap(file, 1024) }.exceptionOrNull() is IllegalArgumentException)
        } finally { file.delete() }
    }
}
