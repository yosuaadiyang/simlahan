package id.web.ptijs.simlahan

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp

/*
 * Tema native Android: Material 3 dengan huruf sistem (Roboto), skema terang/gelap dari
 * warna merek #1d82f5, permukaan tonal tanpa garis tepi. SlColor di bawah adalah warna layar
 * yang mengikuti mode gelap.
 * Padanan iOS: SlTheme.swift.
 */

/** Skala huruf Material 3 bawaan. */
val SlTypography = Typography()

private val Light = lightColorScheme(
    primary = Color(0xFF1570DC), onPrimary = Color.White,
    primaryContainer = Color(0xFFD6E3FF), onPrimaryContainer = Color(0xFF00468C),
    inversePrimary = Color(0xFFA9C7FF),
    secondary = Color(0xFF545F71), onSecondary = Color.White,
    secondaryContainer = Color(0xFFD8E3F8), onSecondaryContainer = Color(0xFF3C4758),
    tertiary = Color(0xFF6B5D00), onTertiary = Color.White,
    tertiaryContainer = Color(0xFFF8E287), onTertiaryContainer = Color(0xFF504500),
    background = Color(0xFFF8F9FF), onBackground = Color(0xFF191C20),
    surface = Color(0xFFF8F9FF), onSurface = Color(0xFF191C20),
    surfaceVariant = Color(0xFFDFE2EB), onSurfaceVariant = Color(0xFF43474E),
    surfaceTint = Color(0xFF1570DC),
    inverseSurface = Color(0xFF2E3035), inverseOnSurface = Color(0xFFEFF0F7),
    error = Color(0xFFBA1A1A), onError = Color.White,
    errorContainer = Color(0xFFFFDAD6), onErrorContainer = Color(0xFF93000A),
    outline = Color(0xFF73777F), outlineVariant = Color(0xFFC3C6CF),
    scrim = Color.Black,
    surfaceBright = Color(0xFFF8F9FF), surfaceDim = Color(0xFFD8DAE0),
    surfaceContainerLowest = Color.White, surfaceContainerLow = Color(0xFFF2F3FA),
    surfaceContainer = Color(0xFFECEEF4), surfaceContainerHigh = Color(0xFFE6E8EE),
    surfaceContainerHighest = Color(0xFFE1E2E8),
)

private val Dark = darkColorScheme(
    primary = Color(0xFFA9C7FF), onPrimary = Color(0xFF003063),
    primaryContainer = Color(0xFF00468C), onPrimaryContainer = Color(0xFFD6E3FF),
    inversePrimary = Color(0xFF1570DC),
    secondary = Color(0xFFBCC7DB), onSecondary = Color(0xFF263141),
    secondaryContainer = Color(0xFF3C4758), onSecondaryContainer = Color(0xFFD8E3F8),
    tertiary = Color(0xFFDBC66E), onTertiary = Color(0xFF383000),
    tertiaryContainer = Color(0xFF504500), onTertiaryContainer = Color(0xFFF8E287),
    background = Color(0xFF111318), onBackground = Color(0xFFE1E2E8),
    surface = Color(0xFF111318), onSurface = Color(0xFFE1E2E8),
    surfaceVariant = Color(0xFF43474E), onSurfaceVariant = Color(0xFFC3C6CF),
    surfaceTint = Color(0xFFA9C7FF),
    inverseSurface = Color(0xFFE1E2E8), inverseOnSurface = Color(0xFF2E3035),
    error = Color(0xFFFFB4AB), onError = Color(0xFF690005),
    errorContainer = Color(0xFF93000A), onErrorContainer = Color(0xFFFFDAD6),
    outline = Color(0xFF8D9199), outlineVariant = Color(0xFF43474E),
    scrim = Color.Black,
    surfaceBright = Color(0xFF37393E), surfaceDim = Color(0xFF111318),
    surfaceContainerLowest = Color(0xFF0C0E13), surfaceContainerLow = Color(0xFF191C20),
    surfaceContainer = Color(0xFF1D2024), surfaceContainerHigh = Color(0xFF282A2F),
    surfaceContainerHighest = Color(0xFF33353A),
)

/**
 * Warna layar yang mengikuti mode gelap sistem. Nilai `dark` diatur MainActivity sebelum
 * setContent (pergantian mode membuat ulang activity), jadi warna dibaca langsung tanpa state.
 */
object SlColor {
    @Volatile var dark = false
    private fun pick(light: Long, night: Long) = Color(if (dark) night else light)
    val scheme get() = if (dark) Dark else Light

    // Merek & aksi
    val primary get() = scheme.primary
    val primaryFg get() = scheme.onPrimary
    val primarySoft get() = scheme.primaryContainer
    val link get() = pick(0xFF0B5FCC, 0xFFA9C7FF)
    val brand800 get() = scheme.onPrimaryContainer

    // Teks & permukaan
    val text get() = scheme.onSurface
    val textMuted get() = scheme.onSurfaceVariant
    val bg get() = scheme.surface
    val surface get() = scheme.surfaceContainer

    val gray200 get() = scheme.surfaceContainerHighest

    // Status
    val success600 get() = pick(0xFF1E7B4F, 0xFF7DD8A6)
    val success700 get() = pick(0xFF165C3B, 0xFF9CE6BC)
    val warning700 get() = pick(0xFF7A5000, 0xFFF3D66F)
    val danger600 get() = scheme.error
}

val SlShapes = Shapes(
    extraSmall = RoundedCornerShape(4.dp),
    small = RoundedCornerShape(8.dp),
    medium = RoundedCornerShape(12.dp),
    large = RoundedCornerShape(16.dp),
    extraLarge = RoundedCornerShape(28.dp),
)

/** Tema aplikasi. `dark` bawaan mengikuti sistem; SlColor diselaraskan bila berbeda. */
@Composable fun SlTheme(dark: Boolean = isSystemInDarkTheme(), content: @Composable () -> Unit) {
    SlColor.dark = dark
    MaterialTheme(colorScheme = if (dark) Dark else Light, typography = SlTypography, shapes = SlShapes, content = content)
}
