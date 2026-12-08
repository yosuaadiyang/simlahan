package id.web.ptijs.simlahan

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Shapes
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.TextUnit
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

/*
 * Tema SimLahan "bingkai peta", sama dengan web (backend/utils/static/simlahan/tokens.css):
 * bilah navy dengan garis tepi peta kuning-putih, huruf Plus Jakarta Sans, biru #1d82f5,
 * tombol isi #1570dc, kartu putih bergaris #e0e7ee. Nilai warna ada di SlGenerated.kt.
 */

val SlW650 = FontWeight(650)
val SlW750 = FontWeight(750)

val SlFont = FontFamily(
    Font(R.font.plus_jakarta_sans_w400, FontWeight.W400),
    Font(R.font.plus_jakarta_sans_w500, FontWeight.W500),
    Font(R.font.plus_jakarta_sans_w600, FontWeight.W600),
    Font(R.font.plus_jakarta_sans_w650, SlW650),
    Font(R.font.plus_jakarta_sans_w700, FontWeight.W700),
    Font(R.font.plus_jakarta_sans_w750, SlW750),
    Font(R.font.plus_jakarta_sans_w800, FontWeight.W800),
)

private fun style(size: Int, weight: FontWeight, line: Float, tracking: TextUnit = 0.sp, color: Color = Color.Unspecified) =
    TextStyle(fontFamily = SlFont, fontWeight = weight, fontSize = size.sp, lineHeight = (size * line).sp, letterSpacing = tracking, color = color)

/** Skala huruf web: h1 750/-0.03em, h2 700/-0.02em, h3 650/-0.01em, isi 15–16 px. */
val SlTypography = Typography(
    displaySmall = style(30, SlW750, 1.2f, (-0.03).em),
    headlineLarge = style(26, SlW750, 1.22f, (-0.03).em),
    headlineMedium = style(24, SlW750, 1.25f, (-0.02).em),
    headlineSmall = style(22, SlW750, 1.25f, (-0.02).em),
    titleLarge = style(19, FontWeight.W700, 1.3f, (-0.02).em),
    titleMedium = style(17, SlW650, 1.3f, (-0.01).em),
    titleSmall = style(15, SlW650, 1.35f, (-0.01).em),
    bodyLarge = style(16, FontWeight.W400, 1.5f),
    bodyMedium = style(15, FontWeight.W400, 1.5f),
    bodySmall = style(13, FontWeight.W400, 1.45f),
    labelLarge = style(15, FontWeight.W600, 1.3f),
    labelMedium = style(13, FontWeight.W600, 1.35f),
    labelSmall = style(12, FontWeight.W500, 1.35f),
)

val SlColorScheme = lightColorScheme(
    primary = SlColor.primary, onPrimary = SlColor.primaryFg,
    primaryContainer = SlColor.primarySoft, onPrimaryContainer = SlColor.brand800,
    secondary = SlColor.chrome, onSecondary = SlColor.chromeFg,
    secondaryContainer = SlColor.primarySoft, onSecondaryContainer = SlColor.brand800,
    tertiary = SlColor.accent500, onTertiary = SlColor.chrome,
    tertiaryContainer = SlColor.accent100, onTertiaryContainer = SlColor.warning700,
    background = SlColor.bg, onBackground = SlColor.text,
    surface = SlColor.surface, onSurface = SlColor.text,
    surfaceVariant = SlColor.surfaceMuted, onSurfaceVariant = SlColor.textMuted,
    surfaceTint = Color.Transparent,
    surfaceContainerLowest = SlColor.surface, surfaceContainerLow = SlColor.surface, surfaceContainer = SlColor.surface,
    surfaceContainerHigh = SlColor.surface, surfaceContainerHighest = SlColor.gray100,
    surfaceBright = SlColor.surface, surfaceDim = SlColor.gray100,
    inverseSurface = SlColor.chrome, inverseOnSurface = SlColor.chromeFg, inversePrimary = SlColor.brand200,
    outline = SlColor.borderStrong, outlineVariant = SlColor.border,
    error = SlColor.danger600, onError = Color.White,
    errorContainer = SlColor.danger50, onErrorContainer = SlColor.danger700,
    scrim = SlColor.gray950,
)

val SlShapes = Shapes(
    extraSmall = RoundedCornerShape(SlSize.radiusXs.dp),
    small = RoundedCornerShape(SlSize.radiusSm.dp),
    medium = RoundedCornerShape(SlSize.radius.dp),
    large = RoundedCornerShape(SlSize.radiusLg.dp),
    extraLarge = RoundedCornerShape(SlSize.radiusXl.dp),
)

@Composable fun SlTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = SlColorScheme, typography = SlTypography, shapes = SlShapes, content = content)
}
