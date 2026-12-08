@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.compose.ui.unit.sp

/*
 * Komponen bersama aplikasi native, mengikuti komponen web:
 * bilah atas pusat komando (.topbar + garis tepi peta), kartu (.card), tombol (.btn),
 * isian (.field input), bilah tab (.tabbar), pesan (.galat/.info), dan penyangkalan (.official-disclaimer).
 * Padanannya di iOS ada di SlComponents.swift; ubah keduanya bersamaan.
 */

// ---------------------------------------------------------------- Ikon & gambar
private val iconCache = HashMap<String, ImageVector>()
private val pathCache = HashMap<String, Path>()

/** Ikon garis web (24x24, stroke 1.8, ujung bulat). */
fun slIcon(name: String, stroke: Float = 1.8f): ImageVector = iconCache.getOrPut("$name@$stroke") {
    val builder = ImageVector.Builder(name = name, defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
    for ((data, filled) in SlIconPaths[name] ?: error("Ikon tidak dikenal: $name")) {
        builder.addPath(
            pathData = PathParser().parsePathString(data).toNodes(),
            fill = if (filled) SolidColor(Color.Black) else null,
            stroke = if (filled) null else SolidColor(Color.Black),
            strokeLineWidth = if (filled) 0f else stroke,
            strokeLineCap = StrokeCap.Round,
            strokeLineJoin = StrokeJoin.Round,
        )
    }
    builder.build()
}

@Composable fun SlIcon(name: String, contentDescription: String? = null, modifier: Modifier = Modifier, tint: Color = LocalContentColor.current, size: Dp = 20.dp, stroke: Float = 1.8f) {
    Icon(slIcon(name, stroke), contentDescription, modifier.size(size), tint = tint)
}

private fun layerPath(data: String): Path = pathCache.getOrPut(data) { PathParser().parsePathString(data).toPath() }

private fun DrawScope.drawLayers(layers: List<SlVectorLayer>, alpha: Float = 1f) {
    for (layer in layers) {
        val path = layerPath(layer.path)
        layer.fill?.let { drawPath(path, Color(it).copy(alpha = layer.opacity * alpha)) }
        layer.stroke?.let {
            drawPath(path, Color(it).copy(alpha = layer.opacity * alpha), style = Stroke(
                width = layer.width, cap = StrokeCap.Round, join = StrokeJoin.Round,
                pathEffect = if (layer.dash.isEmpty()) null else PathEffect.dashPathEffect(layer.dash.toFloatArray())))
        }
    }
}

/** Logo SimLahan (logo-mark.svg). */
@Composable fun SlLogo(size: Dp = 34.dp, modifier: Modifier = Modifier) {
    Canvas(modifier.size(size)) {
        val scale = this.size.width / 32f
        withTransform({ scale(scale, scale, pivot = Offset.Zero) }) { drawLayers(SlLogoLayers) }
    }
}

/** Garis tepi peta: segmen kuning/putih 28dp (--sl-neatline). */
@Composable fun SlNeatline(modifier: Modifier = Modifier, colors: List<Color> = SlNeatlineColors, height: Dp = 3.dp) {
    Canvas(modifier.fillMaxWidth().height(height)) {
        val segment = SlSize.neatlineSegment.dp.toPx()
        var x = 0f
        var index = 0
        while (x < size.width) {
            drawRect(colors[index % colors.size], Offset(x, 0f), Size(minOf(segment, size.width - x), size.height))
            x += segment; index++
        }
    }
}

/** Pola persil (--sl-parcels) seperti halaman masuk: kanan -120, bawah -40, lebar min(1100, 140%). */
fun Modifier.slParcelsLogin(): Modifier = drawBehind {
    val width = minOf(1100.dp.toPx(), size.width * 1.4f)
    val scale = width / SlParcelsWidth
    val height = SlParcelsHeight * scale
    translate(size.width + 120.dp.toPx() - width, size.height + 40.dp.toPx() - height) {
        withTransform({ scale(scale, scale, pivot = Offset.Zero) }) { drawLayers(SlParcelLayers) }
    }
}

/** Pola persil pada kartu/hero navy (portal di layar HP: posisi 40% 100%, tinggi 120%, opasitas .35). */
fun Modifier.slParcelsHero(alpha: Float = 0.35f): Modifier = drawBehind {
    val height = size.height * 1.2f
    val scale = height / SlParcelsHeight
    val width = SlParcelsWidth * scale
    translate((size.width - width) * 0.4f, size.height - height) {
        withTransform({ scale(scale, scale, pivot = Offset.Zero) }) { drawLayers(SlParcelLayers, alpha) }
    }
}

// ---------------------------------------------------------------- Bilah atas & tab
/** Bilah atas navy + garis tepi peta, seperti .topbar pusat komando. */
@Composable fun SlTopBar(title: String, subtitle: String?, onBack: (() -> Unit)? = null, actions: @Composable RowScope.() -> Unit = {}) {
    Column(Modifier.fillMaxWidth().background(SlColor.chrome)) {
        Row(
            Modifier.fillMaxWidth().statusBarsPadding().heightIn(min = 58.dp)
                .padding(start = if (onBack != null) 2.dp else 14.dp, end = 10.dp, top = 6.dp, bottom = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (onBack != null) IconButton(onClick = onBack) { SlIcon("back", "Kembali", tint = SlColor.chromeFg, size = 22.dp) }
            SlLogo(34.dp)
            Spacer(Modifier.width(10.dp))
            Column(Modifier.weight(1f)) {
                Text(title, color = SlColor.chromeFg, fontFamily = SlFont, fontWeight = SlW750, fontSize = 16.sp, letterSpacing = (-0.01).em, maxLines = 1, overflow = TextOverflow.Ellipsis)
                if (!subtitle.isNullOrBlank()) Text(subtitle, color = SlColor.chromeMuted, fontFamily = SlFont, fontSize = 12.sp, lineHeight = 16.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            actions()
        }
        SlNeatline()
    }
}

/** Tombol kecil di bilah navy (.topbar .btn-small): garis tipis putih, ikon/teks putih. */
@Composable fun SlChromeButton(onClick: () -> Unit, icon: String, contentDescription: String, label: String? = null, enabled: Boolean = true) {
    val shape = RoundedCornerShape(SlSize.radius.dp)
    val description = contentDescription
    Row(
        Modifier.heightIn(min = 40.dp).widthIn(min = 40.dp).clip(shape).border(1.dp, SlColor.chromeLine, shape)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics { this.contentDescription = description }
            .padding(horizontal = 9.dp, vertical = 6.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.Center,
    ) {
        SlIcon(icon, null, tint = SlColor.chromeFg.copy(alpha = if (enabled) 1f else .5f), size = 18.dp)
        if (label != null) { Spacer(Modifier.width(6.dp)); Text(label, color = SlColor.chromeFg, fontFamily = SlFont, fontWeight = FontWeight.W600, fontSize = 13.sp) }
    }
}

data class SlTab(val route: String, val label: String, val icon: String)

/** Bilah tab bawah (.tabbar): tab aktif bergaris kuning di atas, latar abu muda, ikon lebih tebal. */
@Composable fun SlTabBar(tabs: List<SlTab>, selected: String, enabled: Boolean, onSelect: (String) -> Unit) {
    Column(Modifier.fillMaxWidth().background(SlColor.surface)) {
        HorizontalDivider(thickness = 1.dp, color = SlColor.border)
        Row(Modifier.fillMaxWidth().navigationBarsPadding().height(58.dp)) {
            tabs.forEach { tab ->
                val active = tab.route == selected
                Column(
                    Modifier.weight(1f).fillMaxHeight()
                        .background(if (active) SlColor.gray50 else Color.Transparent)
                        .drawBehind { if (active) drawRect(SlColor.accent500, size = Size(size.width, 3.dp.toPx())) }
                        .selectable(selected = active, enabled = enabled, role = Role.Tab, onClick = { onSelect(tab.route) }),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.Center,
                ) {
                    SlIcon(tab.icon, null, tint = if (active) SlColor.chrome else SlColor.textMuted, size = 22.dp, stroke = if (active) 2.1f else 1.8f)
                    Spacer(Modifier.height(3.dp))
                    Text(tab.label, fontFamily = SlFont, fontSize = 11.sp, lineHeight = 14.sp, fontWeight = if (active) SlW750 else FontWeight.W500,
                        color = if (active) SlColor.chrome else SlColor.textMuted, maxLines = 1)
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Kartu & teks
private fun Modifier.slShadowXs(radius: Dp) = drawBehind {
    drawRoundRect(SlColor.chrome.copy(alpha = 0.05f), topLeft = Offset(0f, 1.dp.toPx()), size = size, cornerRadius = CornerRadius(radius.toPx()))
}

/** Kartu putih bergaris (.card): radius 12, garis #e0e7ee, bayangan xs. */
@Composable fun SlCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    enabled: Boolean = true,
    contentPadding: PaddingValues = PaddingValues(16.dp),
    color: Color = SlColor.surface,
    borderColor: Color = SlColor.border,
    radius: Dp = SlSize.radiusLg.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(radius)
    val outer = modifier.slShadowXs(radius)
    if (onClick != null) Surface(onClick = onClick, enabled = enabled, modifier = outer, shape = shape, color = color, contentColor = SlColor.text, border = BorderStroke(1.dp, borderColor)) {
        Column(Modifier.padding(contentPadding), content = content)
    } else Surface(outer, shape = shape, color = color, contentColor = SlColor.text, border = BorderStroke(1.dp, borderColor)) {
        Column(Modifier.padding(contentPadding), content = content)
    }
}

/** Baris daftar (.list li): ikon dalam kotak biru muda, judul, keterangan, panah. */
@Composable fun SlListRow(title: String, onClick: () -> Unit, modifier: Modifier = Modifier, icon: String? = null, subtitle: String? = null, enabled: Boolean = true) {
    SlCard(modifier.fillMaxWidth(), onClick = onClick, enabled = enabled, contentPadding = PaddingValues(horizontal = 14.dp, vertical = 12.dp), radius = 10.dp) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            if (icon != null) {
                Box(Modifier.size(36.dp).clip(RoundedCornerShape(SlSize.radius.dp)).background(SlColor.primarySoft), contentAlignment = Alignment.Center) {
                    SlIcon(icon, null, tint = SlColor.brand700, size = 20.dp)
                }
                Spacer(Modifier.width(12.dp))
            }
            Column(Modifier.weight(1f)) {
                Text(title, style = SlTypography.bodyMedium, fontWeight = FontWeight.W600, color = SlColor.text)
                if (!subtitle.isNullOrBlank()) Text(subtitle, style = SlTypography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 2.dp))
            }
            SlIcon("chevron_right", null, tint = SlColor.gray400, size = 18.dp)
        }
    }
}

/** Judul layar (h1/h2 web) dengan keterangan abu. */
@Composable fun SlScreenTitle(title: String, subtitle: String? = null) {
    Column {
        Text(title, style = SlTypography.headlineSmall, color = SlColor.gray950)
        if (!subtitle.isNullOrBlank()) Text(subtitle, style = SlTypography.bodyMedium, color = SlColor.textMuted, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Judul kelompok (tanpa huruf kapital semua, seperti judul kolom web). */
@Composable fun SlSectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, modifier.padding(top = 10.dp), fontFamily = SlFont, fontWeight = FontWeight.W700, fontSize = 13.sp, lineHeight = 18.sp, color = SlColor.textMuted)
}

/** Label kecil membulat (.pill). */
@Composable fun SlPill(text: String, background: Color = SlColor.gray100, foreground: Color = SlColor.text, border: Color? = null) {
    val shape = RoundedCornerShape(999.dp)
    Text(text, Modifier.clip(shape).background(background).then(if (border != null) Modifier.border(1.dp, border, shape) else Modifier).padding(horizontal = 9.dp, vertical = 3.dp),
        fontFamily = SlFont, fontWeight = FontWeight.W600, fontSize = 12.sp, lineHeight = 16.sp, color = foreground, maxLines = 1)
}

/** Kartu navy dengan pola persil (hero portal / ajakan investor). */
@Composable fun SlHero(title: String, subtitle: String?, chips: List<String> = emptyList(), modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().clip(RoundedCornerShape(SlSize.radiusLg.dp)).background(SlColor.chrome).slParcelsHero()) {
        Column(Modifier.padding(horizontal = 20.dp, vertical = 22.dp)) {
            Text(title, style = SlTypography.headlineSmall, color = SlColor.chromeFg)
            if (!subtitle.isNullOrBlank()) Text(subtitle, style = SlTypography.bodyMedium, color = SlColor.chromeMuted, modifier = Modifier.padding(top = 6.dp))
            if (chips.isNotEmpty()) FlowRow(Modifier.padding(top = 14.dp), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                chips.forEach { SlPill(it, SlColor.chromeRaised, SlColor.chromeFg, SlColor.chromeLine) }
            }
        }
    }
}

/** Baris label–nilai (tabel kv web). */
@Composable fun SlKeyValue(label: String, value: String) {
    Column(Modifier.fillMaxWidth()) {
        Text(label, style = SlTypography.labelMedium, color = SlColor.textMuted)
        Text(value, style = SlTypography.bodyMedium, color = SlColor.text, modifier = Modifier.padding(top = 2.dp))
    }
}

// ---------------------------------------------------------------- Tombol
enum class SlButtonKind { Primary, Outline, Accent, Danger, DangerFill, OnDark }

private val DangerBorder = Color(0xFFFCA5A5)

/** Tombol web (.btn): radius 6, tinggi min 44, huruf 15/600; nonaktif = opasitas .5. */
@Composable fun SlButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    kind: SlButtonKind = SlButtonKind.Primary,
    icon: String? = null,
    content: @Composable RowScope.() -> Unit,
) {
    val (container, foreground, line) = when (kind) {
        SlButtonKind.Primary -> Triple(SlColor.primaryFill, SlColor.primaryFg, SlColor.primaryFill)
        SlButtonKind.Outline -> Triple(SlColor.surface, SlColor.gray900, SlColor.borderStrong)
        SlButtonKind.Accent -> Triple(SlColor.accent500, SlColor.chrome, SlColor.accent500)
        SlButtonKind.Danger -> Triple(SlColor.surface, SlColor.danger600, DangerBorder)
        SlButtonKind.DangerFill -> Triple(SlColor.danger600, Color.White, SlColor.danger600)
        SlButtonKind.OnDark -> Triple(Color.Transparent, Color.White, Color.White.copy(alpha = .4f))
    }
    Button(
        onClick = onClick,
        modifier = modifier.heightIn(min = 44.dp),
        enabled = enabled,
        shape = RoundedCornerShape(SlSize.radiusSm.dp),
        colors = ButtonDefaults.buttonColors(containerColor = container, contentColor = foreground,
            disabledContainerColor = container.copy(alpha = container.alpha * .5f), disabledContentColor = foreground.copy(alpha = .5f)),
        elevation = null,
        border = BorderStroke(1.dp, if (enabled) line else line.copy(alpha = line.alpha * .5f)),
        contentPadding = PaddingValues(horizontal = 18.dp, vertical = 9.dp),
    ) {
        ProvideTextStyle(SlTypography.labelLarge.copy(fontWeight = if (kind == SlButtonKind.Accent) FontWeight.W700 else FontWeight.W600)) {
            if (icon != null) { SlIcon(icon, null, size = 18.dp); Spacer(Modifier.width(8.dp)) }
            content()
        }
    }
}

@Composable fun SlOutlineButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, icon: String? = null, content: @Composable RowScope.() -> Unit) =
    SlButton(onClick, modifier, enabled, SlButtonKind.Outline, icon, content)

/** Tombol ikon persegi bergaris (alat peta web: 44×44, radius 6). */
@Composable fun SlIconButton(onClick: () -> Unit, icon: String, contentDescription: String, modifier: Modifier = Modifier, enabled: Boolean = true) {
    val description = contentDescription
    Surface(onClick = onClick, enabled = enabled, modifier = modifier.size(44.dp).semantics { this.contentDescription = description; role = Role.Button },
        shape = RoundedCornerShape(SlSize.radiusSm.dp), color = SlColor.surface, contentColor = SlColor.gray900,
        border = BorderStroke(1.dp, SlColor.borderStrong)) {
        Box(contentAlignment = Alignment.Center) { SlIcon(icon, null, size = 20.dp, tint = if (enabled) SlColor.gray900 else SlColor.gray900.copy(alpha = .5f)) }
    }
}

/** Tautan aksi (biru #0b5fcc, tebal 600). */
@Composable fun SlTextButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, color: Color = SlColor.link, icon: String? = null, content: @Composable RowScope.() -> Unit) {
    TextButton(
        onClick = onClick, modifier = modifier, enabled = enabled, shape = RoundedCornerShape(SlSize.radiusSm.dp),
        colors = ButtonDefaults.textButtonColors(contentColor = color, disabledContentColor = color.copy(alpha = .5f)),
        contentPadding = PaddingValues(horizontal = 8.dp, vertical = 6.dp),
    ) {
        ProvideTextStyle(SlTypography.labelLarge) {
            if (icon != null) { SlIcon(icon, null, size = 18.dp); Spacer(Modifier.width(6.dp)) }
            content()
        }
    }
}

// ---------------------------------------------------------------- Isian
private fun labelText(label: String) = buildAnnotatedString {
    if (label.endsWith(" *")) {
        append(label.removeSuffix(" *"))
        withStyle(SpanStyle(color = SlColor.danger600)) { append(" *") }
    } else append(label)
}

@Composable private fun SlFieldLabel(label: String) {
    Text(labelText(label), Modifier.padding(bottom = 6.dp), fontFamily = SlFont, fontWeight = FontWeight.W600, fontSize = 14.sp, lineHeight = 19.sp, color = SlColor.gray800)
}

private fun Modifier.slFieldBox(focused: Boolean, error: Boolean, enabled: Boolean): Modifier {
    val shape = RoundedCornerShape(SlSize.radiusSm.dp)
    val line = when { error -> SlColor.danger600; focused -> SlColor.primary; else -> SlColor.borderStrong }
    return this
        .drawBehind {
            if (focused) {
                val ring = 3.dp.toPx()
                drawRoundRect(SlColor.primary.copy(alpha = .35f), topLeft = Offset(-ring, -ring), size = Size(size.width + ring * 2, size.height + ring * 2), cornerRadius = CornerRadius(SlSize.radiusSm.dp.toPx() + ring))
            }
        }
        .background(if (enabled) SlColor.surface else SlColor.gray50, shape)
        .border(1.dp, line, shape)
}

/** Isian teks web: label di atas (14/600), kotak putih garis #cbd5df radius 6, cincin fokus biru. */
@Composable fun SlTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String?,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    placeholder: String? = null,
    leadingIcon: String? = null,
    singleLine: Boolean = true,
    minLines: Int = 1,
    maxLines: Int = if (singleLine) 1 else Int.MAX_VALUE,
    isError: Boolean = false,
    visualTransformation: VisualTransformation = VisualTransformation.None,
    keyboardOptions: KeyboardOptions = KeyboardOptions.Default,
    trailing: (@Composable () -> Unit)? = null,
) {
    val interaction = remember { MutableInteractionSource() }
    val focused by interaction.collectIsFocusedAsState()
    BasicTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        enabled = enabled,
        textStyle = SlTypography.bodyLarge.copy(color = if (enabled) SlColor.text else SlColor.textMuted),
        keyboardOptions = keyboardOptions,
        singleLine = singleLine,
        minLines = minLines,
        maxLines = maxLines,
        visualTransformation = visualTransformation,
        interactionSource = interaction,
        cursorBrush = SolidColor(SlColor.primary),
        decorationBox = { inner ->
            Column {
                if (label != null) SlFieldLabel(label)
                Row(
                    Modifier.fillMaxWidth().heightIn(min = 44.dp).slFieldBox(focused, isError, enabled).padding(horizontal = 12.dp, vertical = 10.dp),
                    verticalAlignment = if (singleLine) Alignment.CenterVertically else Alignment.Top,
                ) {
                    if (leadingIcon != null) { SlIcon(leadingIcon, null, tint = SlColor.textMuted, size = 18.dp); Spacer(Modifier.width(10.dp)) }
                    Box(Modifier.weight(1f)) {
                        if (value.isEmpty() && placeholder != null) Text(placeholder, style = SlTypography.bodyLarge, color = SlColor.textSubtle, maxLines = 1)
                        inner()
                    }
                    if (trailing != null) trailing()
                }
            }
        },
    )
}

/** Kotak pilihan (select web): tampak seperti isian, diketuk untuk memilih. */
@Composable fun SlSelectBox(label: String?, value: String, placeholder: String, onClick: () -> Unit, enabled: Boolean = true, icon: String = "chevron_down", modifier: Modifier = Modifier) {
    Column(modifier.fillMaxWidth()) {
        if (label != null) SlFieldLabel(label)
        Row(
            Modifier.fillMaxWidth().heightIn(min = 44.dp).clip(RoundedCornerShape(SlSize.radiusSm.dp)).slFieldBox(false, false, enabled)
                .clickable(enabled = enabled, role = Role.Button, onClick = onClick).padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(value.ifBlank { placeholder }, Modifier.weight(1f), style = SlTypography.bodyLarge, color = if (value.isBlank()) SlColor.textSubtle else if (enabled) SlColor.text else SlColor.textMuted)
            SlIcon(icon, null, tint = SlColor.textMuted, size = 18.dp)
        }
    }
}

/** Keterangan isian dan galat isian. */
@Composable fun SlHelp(text: String) = Text(text, style = SlTypography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(top = 5.dp))
@Composable fun SlFieldError(text: String) = Text(text, style = SlTypography.bodySmall, fontWeight = FontWeight.W500, color = SlColor.danger700, modifier = Modifier.padding(top = 5.dp))

// ---------------------------------------------------------------- Pesan & dialog
/** Pesan (.galat / .info halaman masuk): kotak radius 6 bergaris tipis. */
@Composable fun SlMessage(text: String, failure: Boolean, modifier: Modifier = Modifier, dismiss: (() -> Unit)? = null) {
    val shape = RoundedCornerShape(SlSize.radiusSm.dp)
    val (background, line, ink) = if (failure) Triple(SlColor.danger50, SlColor.danger100, SlColor.danger700) else Triple(SlColor.primarySoft, SlColor.brand100, SlColor.brand800)
    Row(modifier.fillMaxWidth().background(background, shape).border(1.dp, line, shape).padding(start = 12.dp, top = 4.dp, bottom = 4.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(text, Modifier.weight(1f).padding(vertical = 6.dp), style = SlTypography.bodyMedium, fontSize = 14.sp, color = ink)
        if (dismiss != null) IconButton(onClick = dismiss) { SlIcon("close", "Tutup pesan", tint = ink, size = 18.dp) }
    }
}

/** Dialog putih radius 12 dengan judul 19/700. */
@Composable fun SlDialog(
    onDismissRequest: () -> Unit,
    title: String,
    modifier: Modifier = Modifier,
    icon: String? = null,
    text: @Composable () -> Unit,
    confirmButton: @Composable () -> Unit,
    dismissButton: (@Composable () -> Unit)? = null,
) {
    AlertDialog(
        onDismissRequest = onDismissRequest,
        confirmButton = confirmButton,
        modifier = modifier,
        dismissButton = dismissButton,
        icon = icon?.let { name -> { SlIcon(name, null, tint = SlColor.chrome, size = 26.dp) } },
        title = { Text(title, style = SlTypography.titleLarge, color = SlColor.gray950) },
        text = { ProvideTextStyle(SlTypography.bodyMedium.copy(color = SlColor.gray700)) { text() } },
        shape = RoundedCornerShape(SlSize.radiusLg.dp),
        containerColor = SlColor.surface,
        iconContentColor = SlColor.chrome,
        titleContentColor = SlColor.gray950,
        textContentColor = SlColor.gray700,
        tonalElevation = 0.dp,
    )
}

/** Indikator proses tipis biru di bawah bilah atas. */
@Composable fun SlProgress() {
    LinearProgressIndicator(Modifier.fillMaxWidth().height(3.dp), color = SlColor.primary, trackColor = SlColor.primarySoft)
}

/** Bingkai layar penuh (peta, tanda tangan, panorama): bilah atas navy + isi. */
@Composable fun SlFullScreen(title: String, subtitle: String? = null, close: () -> Unit, content: @Composable ColumnScope.() -> Unit) {
    Surface(Modifier.fillMaxSize(), color = SlColor.bg) {
        Column(Modifier.fillMaxSize()) {
            SlTopBar(title, subtitle, onBack = close)
            UnofficialStrip()
            Column(Modifier.weight(1f).fillMaxWidth().navigationBarsPadding().imePadding().padding(16.dp), content = content)
        }
    }
}
