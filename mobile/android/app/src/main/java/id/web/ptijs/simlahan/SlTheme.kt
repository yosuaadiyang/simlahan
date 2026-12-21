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
 * warna merek #1d82f5, permukaan tonal tanpa garis tepi. Palet web mentah ada di SlWeb
 * (SlGenerated.kt); SlColor di bawah adalah warna layar yang mengikuti mode gelap.
 * Padanan iOS: SlTheme.swift.
 */

/** Huruf sistem. Nama lama tetap ada agar pemanggil lama tidak berubah. */
val SlFont: FontFamily = FontFamily.Default
val SlW650 = FontWeight.SemiBold
val SlW750 = FontWeight.Bold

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
    val primaryFill get() = scheme.primary
    val primaryHover get() = pick(0xFF0B5FCC, 0xFFD6E3FF)
    val primaryStrong get() = pick(0xFF0A4EA8, 0xFFD6E3FF)
    val primaryFg get() = scheme.onPrimary
    val primarySoft get() = scheme.primaryContainer
    val link get() = pick(0xFF0B5FCC, 0xFFA9C7FF)
    val brand100 get() = pick(0xFFD2E5FD, 0xFF00468C)
    val brand200 get() = pick(0xFFACD0FB, 0xFF1F5FA8)
    val brand700 get() = pick(0xFF0B5FCC, 0xFFA9C7FF)
    val brand800 get() = scheme.onPrimaryContainer
    val accent100 get() = scheme.tertiaryContainer
    val accent500 get() = pick(0xFFF5B700, 0xFFF5C842)

    // Hero / bilah gelap merek (kartu sambutan, peta)
    val chrome get() = pick(0xFF0F2B46, 0xFF15334F)
    val chromeRaised get() = pick(0xFF173A5C, 0xFF1E4266)
    val chromeFg get() = Color.White
    val chromeMuted get() = Color(0xFFA9BFD4)
    val chromeLine get() = Color(255, 255, 255, 36)

    // Teks & permukaan
    val text get() = scheme.onSurface
    val textMuted get() = scheme.onSurfaceVariant
    val textSubtle get() = scheme.outline
    val bg get() = scheme.surface
    val surface get() = scheme.surfaceContainer
    val surfaceMuted get() = scheme.surfaceContainerHigh
    val border get() = scheme.outlineVariant
    val borderStrong get() = scheme.outline

    // Abu (dipetakan ke peran Material agar terbaca di mode gelap)
    val gray50 get() = scheme.surfaceContainerLow
    val gray100 get() = scheme.surfaceContainerHigh
    val gray200 get() = scheme.surfaceContainerHighest
    val gray400 get() = scheme.outline
    val gray500 get() = scheme.outline
    val gray700 get() = scheme.onSurfaceVariant
    val gray800 get() = scheme.onSurface
    val gray900 get() = scheme.onSurface
    val gray950 get() = scheme.onSurface

    // Status
    val success600 get() = pick(0xFF1E7B4F, 0xFF7DD8A6)
    val success700 get() = pick(0xFF165C3B, 0xFF9CE6BC)
    val warning50 get() = pick(0xFFFFF4D6, 0xFF3A3000)
    val warning100 get() = pick(0xFFFDE9A8, 0xFF504500)
    val warning700 get() = pick(0xFF7A5000, 0xFFF3D66F)
    val danger50 get() = scheme.errorContainer
    val danger100 get() = pick(0xFFFADCD9, 0xFF93000A)
    val danger600 get() = scheme.error
    val danger700 get() = pick(0xFF9F1D16, 0xFFFFDAD6)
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
