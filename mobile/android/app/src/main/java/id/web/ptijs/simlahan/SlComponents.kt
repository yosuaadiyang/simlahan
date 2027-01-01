@file:OptIn(androidx.compose.material3.ExperimentalMaterial3Api::class, androidx.compose.foundation.layout.ExperimentalLayoutApi::class)
package id.web.ptijs.simlahan

import androidx.compose.animation.core.animateFloat
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.Logout
import androidx.compose.material.icons.automirrored.outlined.OpenInNew
import androidx.compose.material.icons.automirrored.outlined.Send
import androidx.compose.material.icons.automirrored.outlined.ShowChart
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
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
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.input.nestedscroll.nestedScroll
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/*
 * Komponen native Android (Material 3): bilah aplikasi sistem, daftar bergrup tonal,
 * isian bergaris (OutlinedTextField), tombol Material, snackbar, dan dialog sistem.
 * Padanan iOS ada di SlComponents.swift; ubah keduanya bersamaan.
 */

// ---------------------------------------------------------------- Ikon & gambar
private val iconCache = HashMap<String, ImageVector>()
private val pathCache = HashMap<String, Path>()

/** Ikon Material Symbols untuk nama ikon bersama (sama dengan SF Symbol di iOS). */
fun slMaterialIcon(name: String): ImageVector? = when (name) {
    "map" -> Icons.Outlined.Map
    "clock" -> Icons.Outlined.Schedule
    "clipboard" -> Icons.Outlined.Assignment
    "users" -> Icons.Outlined.Group
    "task" -> Icons.Outlined.TaskAlt
    "trend" -> Icons.AutoMirrored.Outlined.ShowChart
    "chat" -> Icons.Outlined.Forum
    "menu" -> Icons.Outlined.Menu
    "plus" -> Icons.Outlined.Add
    "minus" -> Icons.Outlined.Remove
    "locate" -> Icons.Outlined.MyLocation
    "layers" -> Icons.Outlined.Layers
    "search" -> Icons.Outlined.Search
    "mic" -> Icons.Outlined.Mic
    "print" -> Icons.Outlined.Print
    "command" -> Icons.Outlined.GpsFixed
    "admin" -> Icons.Outlined.Tune
    "globe" -> Icons.Outlined.Public
    "logout" -> Icons.AutoMirrored.Outlined.Logout
    "chevron_down" -> Icons.Outlined.ExpandMore
    "home" -> Icons.Outlined.Home
    "grid" -> Icons.Outlined.GridView
    "pin" -> Icons.Outlined.Place
    "user" -> Icons.Outlined.AccountCircle
    "back" -> Icons.AutoMirrored.Outlined.ArrowBack
    "chevron_right" -> Icons.AutoMirrored.Outlined.KeyboardArrowRight
    "close" -> Icons.Outlined.Close
    "folder" -> Icons.Outlined.Folder
    "info" -> Icons.Outlined.Info
    "external" -> Icons.AutoMirrored.Outlined.OpenInNew
    "paperclip" -> Icons.Outlined.AttachFile
    "camera" -> Icons.Outlined.PhotoCamera
    "check" -> Icons.Outlined.Check
    "save" -> Icons.Outlined.Save
    "download" -> Icons.Outlined.Download
    "trash" -> Icons.Outlined.Delete
    "refresh" -> Icons.Outlined.Refresh
    "calendar" -> Icons.Outlined.CalendarMonth
    "send" -> Icons.AutoMirrored.Outlined.Send
    "mail" -> Icons.Outlined.MailOutline
    "pen" -> Icons.Outlined.Draw
    "sos" -> Icons.Outlined.Sos
    "image" -> Icons.Outlined.Image
    "panorama" -> Icons.Outlined.Panorama
    "lock" -> Icons.Outlined.Lock
    "shield" -> Icons.Outlined.Shield
    "server" -> Icons.Outlined.Dns
    else -> null
}

/** Ikon garis web (24x24) sebagai cadangan bila tidak ada padanan Material. */
fun slIcon(name: String, stroke: Float = 1.8f): ImageVector = slMaterialIcon(name) ?: iconCache.getOrPut("$name@$stroke") {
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

@Composable fun SlIcon(name: String, contentDescription: String? = null, modifier: Modifier = Modifier, tint: Color = LocalContentColor.current, size: Dp = 24.dp, stroke: Float = 1.8f) {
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

/** Pola persil samar pada kartu merek gelap. */
fun Modifier.slParcelsHero(alpha: Float = 0.35f): Modifier = drawBehind {
    val height = size.height * 1.2f
    val scale = height / SlParcelsHeight
    val width = SlParcelsWidth * scale
    translate((size.width - width) * 0.4f, size.height - height) {
        withTransform({ scale(scale, scale, pivot = Offset.Zero) }) { drawLayers(SlParcelLayers, alpha) }
    }
}

/** Ikon dalam lingkaran tonal (daftar Material). */
@Composable fun SlIconBadge(icon: String, container: Color = SlColor.primarySoft, content: Color = SlColor.brand800, size: Dp = 40.dp) {
    Box(Modifier.size(size).clip(CircleShape).background(container), contentAlignment = Alignment.Center) {
        SlIcon(icon, null, tint = content, size = size * 0.55f)
    }
}

/** Avatar inisial. */
@Composable fun SlAvatar(name: String, size: Dp = 48.dp) {
    val initials = name.split(' ').filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() }.ifBlank { "?" }
    Box(Modifier.size(size).clip(CircleShape).background(SlColor.primary), contentAlignment = Alignment.Center) {
        Text(initials, style = if (size >= 48.dp) MaterialTheme.typography.titleMedium else MaterialTheme.typography.labelLarge, color = SlColor.primaryFg)
    }
}

// ---------------------------------------------------------------- Bilah aplikasi & layar
/**
 * Kerangka layar native: bilah aplikasi Material (besar dan menyusut saat digulir untuk akar tab),
 * strip penyangkalan tepat di bawahnya, indikator proses, snackbar untuk pesan, dan FAB/bilah bawah opsional.
 */
@Composable fun SlScreen(
    model: AppModel,
    title: String,
    modifier: Modifier = Modifier,
    /** Judul besar: akar tab, atau nama panjang yang perlu dua baris dan menyusut saat digulir. */
    large: Boolean = false,
    onBack: (() -> Unit)? = null,
    closeIcon: Boolean = false,
    showTopBar: Boolean = true,
    actions: @Composable RowScope.() -> Unit = {},
    floatingActionButton: @Composable () -> Unit = {},
    bottomBar: @Composable () -> Unit = {},
    titleContent: (@Composable () -> Unit)? = null,
    loading: Boolean = false,
    content: @Composable (PaddingValues) -> Unit,
) {
    val snackbar = remember { SnackbarHostState() }
    // Saat dua layar tampil bersamaan (transisi), pesan hanya muncul di layar yang aktif.
    if (LocalSlActive.current) SlMessages(model, snackbar)
    val tall = large && onBack != null && title.length > 24
    val behavior = if (tall) TopAppBarDefaults.exitUntilCollapsedScrollBehavior(rememberTopAppBarState())
        else TopAppBarDefaults.pinnedScrollBehavior(rememberTopAppBarState())
    val colors = TopAppBarDefaults.topAppBarColors(containerColor = SlColor.bg, scrolledContainerColor = MaterialTheme.colorScheme.surfaceContainer)
    Scaffold(
        modifier = modifier.nestedScroll(behavior.nestedScrollConnection),
        containerColor = SlColor.bg,
        contentWindowInsets = WindowInsets.safeDrawing,
        topBar = {
            Column {
                if (showTopBar) {
                    val heading: @Composable () -> Unit = titleContent ?: {
                        val style = LocalTextStyle.current
                        // Bilah besar memberi gaya headline saat terbuka dan gaya judul biasa saat menyusut.
                        val open = tall && style.fontSize > MaterialTheme.typography.titleLarge.fontSize
                        Text(title, maxLines = if (open) 2 else 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.semantics { heading() },
                            style = if (open) MaterialTheme.typography.titleLarge else if (large && onBack == null) MaterialTheme.typography.headlineMedium else style)
                    }
                    val navigation: @Composable () -> Unit = {
                        if (onBack != null) IconButton(onClick = onBack) {
                            if (closeIcon) Icon(Icons.Outlined.Close, "Tutup") else Icon(Icons.AutoMirrored.Outlined.ArrowBack, "Kembali")
                        }
                    }
                    if (tall) LargeTopAppBar(title = heading, navigationIcon = navigation, actions = actions, colors = colors, scrollBehavior = behavior)
                    else TopAppBar(title = heading, navigationIcon = navigation, actions = actions, colors = colors, scrollBehavior = behavior)
                } else Spacer(Modifier.windowInsetsTopHeight(WindowInsets.statusBars))
                UnofficialBar { model.showUnofficialDialog = true }
                Box(Modifier.fillMaxWidth().height(3.dp)) { if (model.busy || loading) LinearProgressIndicator(Modifier.fillMaxSize()) }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
        floatingActionButton = floatingActionButton,
        bottomBar = bottomBar,
        content = content,
    )
}

/** Layar ini yang sedang dipakai pengguna, bukan layar yang sedang ditinggalkan. */
val LocalSlActive = staticCompositionLocalOf { true }

/** Menampilkan model.notice (singkat) dan model.error (tetap sampai ditutup) sebagai snackbar. */
@Composable fun SlMessages(model: AppModel, host: SnackbarHostState) {
    LaunchedEffect(model.error) {
        val shown = model.error
        if (shown.isNotBlank()) {
            host.showSnackbar(shown, withDismissAction = true, duration = SnackbarDuration.Indefinite)
            if (model.error == shown) model.error = ""
        }
    }
    LaunchedEffect(model.notice) {
        val shown = model.notice
        if (shown.isNotBlank()) {
            host.showSnackbar(shown, duration = SnackbarDuration.Short)
            if (model.notice == shown) model.notice = ""
        }
    }
}

/** Layar penuh (peta, tanda tangan, panorama, isian bertingkat): bilah aplikasi dengan tombol tutup + strip. */
@Composable fun SlFullScreen(
    title: String,
    subtitle: String? = null,
    close: () -> Unit,
    actions: @Composable RowScope.() -> Unit = {},
    padded: Boolean = true,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(Modifier.fillMaxSize(), color = SlColor.bg) {
        Column(Modifier.fillMaxSize()) {
            TopAppBar(
                title = {
                    Column {
                        Text(title, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.semantics { heading() })
                        if (!subtitle.isNullOrBlank()) Text(subtitle, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                },
                navigationIcon = { IconButton(onClick = close) { Icon(Icons.Outlined.Close, "Tutup") } },
                actions = actions,
                colors = TopAppBarDefaults.topAppBarColors(containerColor = SlColor.bg),
            )
            UnofficialStrip()
            Column(Modifier.weight(1f).fillMaxWidth().navigationBarsPadding().imePadding().then(if (padded) Modifier.padding(16.dp) else Modifier), content = content)
        }
    }
}

// ---------------------------------------------------------------- Daftar & kartu
/** Kelompok daftar Material: judul berwarna primer, wadah tonal membulat, keterangan opsional. */
@Composable fun SlGroup(modifier: Modifier = Modifier, title: String? = null, footer: String? = null, content: @Composable ColumnScope.() -> Unit) {
    Column(modifier.fillMaxWidth()) {
        if (!title.isNullOrBlank()) Text(title, Modifier.padding(start = 16.dp, end = 16.dp, bottom = 8.dp).semantics { heading() },
            style = MaterialTheme.typography.titleSmall, color = SlColor.primary)
        Surface(Modifier.fillMaxWidth(), shape = RoundedCornerShape(20.dp), color = SlColor.surface, contentColor = SlColor.text) {
            Column(Modifier.padding(vertical = 4.dp), content = content)
        }
        if (!footer.isNullOrBlank()) Text(footer, Modifier.padding(start = 16.dp, end = 16.dp, top = 8.dp), style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted)
    }
}

/** Baris daftar Material (ListItem) di dalam SlGroup. */
@Composable fun SlRow(
    headline: String,
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    supporting: String? = null,
    overline: String? = null,
    icon: String? = null,
    iconContainer: Color = SlColor.primarySoft,
    iconContent: Color = SlColor.brand800,
    headlineColor: Color = SlColor.text,
    enabled: Boolean = true,
    leading: (@Composable () -> Unit)? = null,
    trailing: (@Composable () -> Unit)? = null,
    /** Baris berupa sakelar: seluruh baris membalik nilainya dan pembaca layar menyebut nyala/mati. */
    toggled: Boolean? = null,
) {
    ListItem(
        headlineContent = { Text(headline, color = if (enabled) headlineColor else headlineColor.copy(alpha = .5f)) },
        modifier = modifier.fillMaxWidth().then(
            if (onClick == null) Modifier else if (toggled != null) Modifier.toggleable(toggled, enabled = enabled, role = Role.Switch) { onClick() } else Modifier.clickable(enabled = enabled, role = Role.Button, onClick = onClick)),
        overlineContent = overline?.let { { Text(it) } },
        supportingContent = supporting?.takeIf { it.isNotBlank() }?.let { { Text(it, maxLines = 3, overflow = TextOverflow.Ellipsis) } },
        leadingContent = leading ?: icon?.let { { SlIconBadge(it, iconContainer, iconContent) } },
        trailingContent = trailing ?: toggled?.let { { Switch(it, null, enabled = enabled) } },
        colors = ListItemDefaults.colors(containerColor = Color.Transparent, supportingColor = SlColor.textMuted, overlineColor = SlColor.textMuted),
    )
}

/** Bentuk baris daftar bersegmen (Material 3): sudut besar di ujung kelompok, sudut kecil di antaranya. */
fun slSegmentShape(index: Int, count: Int): RoundedCornerShape {
    val top = if (index == 0) 20.dp else 4.dp
    val bottom = if (index == count - 1) 20.dp else 4.dp
    return RoundedCornerShape(topStart = top, topEnd = top, bottomStart = bottom, bottomEnd = bottom)
}

/** Baris berdiri sendiri (kartu tonal) untuk daftar di luar SlGroup. */
@Composable fun SlListRow(title: String, onClick: () -> Unit, modifier: Modifier = Modifier, icon: String? = null, subtitle: String? = null, enabled: Boolean = true) {
    Surface(modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp), color = SlColor.surface, contentColor = SlColor.text) {
        SlRow(title, onClick = onClick, supporting = subtitle, icon = icon, enabled = enabled)
    }
}

/** Kartu tonal Material (tanpa garis tepi kecuali diminta). */
@Composable fun SlCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    enabled: Boolean = true,
    contentPadding: PaddingValues = PaddingValues(16.dp),
    color: Color = SlColor.surface,
    borderColor: Color? = null,
    radius: Dp = 20.dp,
    content: @Composable ColumnScope.() -> Unit,
) {
    val shape = RoundedCornerShape(radius)
    val border = borderColor?.let { BorderStroke(1.dp, it) }
    if (onClick != null) Surface(onClick = onClick, enabled = enabled, modifier = modifier, shape = shape, color = color, contentColor = SlColor.text, border = border) {
        Column(Modifier.padding(contentPadding), content = content)
    } else Surface(modifier, shape = shape, color = color, contentColor = SlColor.text, border = border) {
        Column(Modifier.padding(contentPadding), content = content)
    }
}

/** Judul di dalam isi layar. */
@Composable fun SlScreenTitle(title: String, subtitle: String? = null) {
    Column {
        Text(title, style = MaterialTheme.typography.headlineSmall, color = SlColor.text, modifier = Modifier.semantics { heading() })
        if (!subtitle.isNullOrBlank()) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted, modifier = Modifier.padding(top = 4.dp))
    }
}

/** Judul kelompok (subjudul daftar Material). */
@Composable fun SlSectionLabel(text: String, modifier: Modifier = Modifier) {
    Text(text, modifier.padding(start = 16.dp, top = 12.dp).semantics { heading() }, style = MaterialTheme.typography.titleSmall, color = SlColor.primary)
}

/** Label kecil membulat (peran, status). */
@Composable fun SlPill(text: String, background: Color = SlColor.primarySoft, foreground: Color = SlColor.brand800, border: Color? = null) {
    Surface(shape = RoundedCornerShape(8.dp), color = background, contentColor = foreground, border = border?.let { BorderStroke(1.dp, it) }) {
        Text(text, Modifier.padding(horizontal = 10.dp, vertical = 4.dp), style = MaterialTheme.typography.labelMedium, maxLines = 1)
    }
}

/** Kartu merek gelap dengan pola persil (kartu sambutan). */
@Composable fun SlHero(title: String, subtitle: String?, chips: List<String> = emptyList(), modifier: Modifier = Modifier) {
    Box(modifier.fillMaxWidth().clip(RoundedCornerShape(24.dp)).background(SlColor.chrome).slParcelsHero()) {
        Column(Modifier.padding(horizontal = 20.dp, vertical = 22.dp)) {
            Text(title, style = MaterialTheme.typography.headlineSmall, color = SlColor.chromeFg)
            if (!subtitle.isNullOrBlank()) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = SlColor.chromeMuted, modifier = Modifier.padding(top = 6.dp))
            if (chips.isNotEmpty()) FlowRow(Modifier.padding(top = 14.dp), horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                chips.forEach { SlPill(it, Color.White.copy(alpha = .16f), SlColor.chromeFg) }
            }
        }
    }
}

/** Baris label–nilai. */
@Composable fun SlKeyValue(label: String, value: String) {
    Column(Modifier.fillMaxWidth()) {
        Text(label, style = MaterialTheme.typography.labelMedium, color = SlColor.textMuted)
        Text(value.ifBlank { "–" }, style = MaterialTheme.typography.bodyLarge, color = SlColor.text, modifier = Modifier.padding(top = 2.dp))
    }
}

/** Keadaan kosong: ikon besar, judul, keterangan. */
@Composable fun SlEmptyState(icon: String, title: String, message: String, modifier: Modifier = Modifier, action: (@Composable () -> Unit)? = null) {
    Column(modifier.fillMaxWidth().padding(horizontal = 32.dp, vertical = 48.dp), horizontalAlignment = Alignment.CenterHorizontally) {
        SlIconBadge(icon, MaterialTheme.colorScheme.surfaceContainerHighest, SlColor.textMuted, 72.dp)
        Text(title, Modifier.padding(top = 16.dp), style = MaterialTheme.typography.titleMedium, color = SlColor.text)
        Text(message, Modifier.padding(top = 6.dp), style = MaterialTheme.typography.bodyMedium, color = SlColor.textMuted, textAlign = androidx.compose.ui.text.style.TextAlign.Center)
        if (action != null) Box(Modifier.padding(top = 16.dp)) { action() }
    }
}

/** Kerangka isi selama data pertama diambil: bentuk baris daftar yang berdenyut halus. */
@Composable fun SlSkeleton(modifier: Modifier = Modifier, rows: Int = 7) {
    val pulse = androidx.compose.animation.core.rememberInfiniteTransition(label = "kerangka")
    val alpha by pulse.animateFloat(.45f, 1f, androidx.compose.animation.core.infiniteRepeatable(androidx.compose.animation.core.tween(800), androidx.compose.animation.core.RepeatMode.Reverse), label = "denyut")
    Column(modifier.fillMaxWidth().padding(16.dp).semantics { contentDescription = "Sedang memuat" }, verticalArrangement = Arrangement.spacedBy(2.dp)) {
        repeat(rows) { index ->
            Surface(Modifier.fillMaxWidth(), shape = slSegmentShape(index, rows), color = SlColor.surface) {
                Column(Modifier.padding(16.dp).graphicsLayer { this.alpha = alpha }, verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    val color = MaterialTheme.colorScheme.surfaceContainerHighest
                    Box(Modifier.fillMaxWidth(if (index % 2 == 0) .7f else .55f).height(14.dp).clip(CircleShape).background(color))
                    Box(Modifier.fillMaxWidth(if (index % 3 == 0) .45f else .85f).height(10.dp).clip(CircleShape).background(color))
                }
            }
        }
    }
}

// ---------------------------------------------------------------- Tombol
enum class SlButtonKind { Primary, Outline, Accent, Danger, DangerFill, OnDark }

/** Tombol Material 3: isi (utama), tonal (aksen), garis (sekunder), merah untuk hapus. */
@Composable fun SlButton(
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    kind: SlButtonKind = SlButtonKind.Primary,
    icon: String? = null,
    content: @Composable RowScope.() -> Unit,
) {
    val padding = if (icon != null) ButtonDefaults.ButtonWithIconContentPadding else ButtonDefaults.ContentPadding
    val inner: @Composable RowScope.() -> Unit = {
        if (icon != null) { SlIcon(icon, null, size = ButtonDefaults.IconSize); Spacer(Modifier.width(ButtonDefaults.IconSpacing)) }
        content()
    }
    val sized = modifier.heightIn(min = 44.dp)
    when (kind) {
        SlButtonKind.Primary -> Button(onClick, sized, enabled, contentPadding = padding, content = inner)
        SlButtonKind.DangerFill -> Button(onClick, sized, enabled, contentPadding = padding, content = inner,
            colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.error, contentColor = MaterialTheme.colorScheme.onError))
        SlButtonKind.Accent -> FilledTonalButton(onClick, sized, enabled, contentPadding = padding, content = inner)
        SlButtonKind.Outline -> OutlinedButton(onClick, sized, enabled, contentPadding = padding, content = inner)
        SlButtonKind.Danger -> OutlinedButton(onClick, sized, enabled, contentPadding = padding, content = inner,
            colors = ButtonDefaults.outlinedButtonColors(contentColor = MaterialTheme.colorScheme.error),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.error.copy(alpha = if (enabled) .6f else .3f)))
        SlButtonKind.OnDark -> OutlinedButton(onClick, sized, enabled, contentPadding = padding, content = inner,
            colors = ButtonDefaults.outlinedButtonColors(contentColor = Color.White), border = BorderStroke(1.dp, Color.White.copy(alpha = .5f)))
    }
}

@Composable fun SlOutlineButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, icon: String? = null, content: @Composable RowScope.() -> Unit) =
    SlButton(onClick, modifier, enabled, SlButtonKind.Outline, icon, content)

/** Tombol ikon tonal bundar (alat peta, panorama). */
@Composable fun SlIconButton(onClick: () -> Unit, icon: String, contentDescription: String, modifier: Modifier = Modifier, enabled: Boolean = true) {
    FilledTonalIconButton(onClick = onClick, modifier = modifier.size(48.dp), enabled = enabled) { SlIcon(icon, contentDescription) }
}

/** Tombol teks Material. */
@Composable fun SlTextButton(onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, color: Color = SlColor.primary, icon: String? = null, content: @Composable RowScope.() -> Unit) {
    TextButton(onClick = onClick, modifier = modifier, enabled = enabled,
        colors = ButtonDefaults.textButtonColors(contentColor = color),
        contentPadding = if (icon != null) ButtonDefaults.TextButtonWithIconContentPadding else ButtonDefaults.TextButtonContentPadding) {
        if (icon != null) { SlIcon(icon, null, size = ButtonDefaults.IconSize); Spacer(Modifier.width(ButtonDefaults.IconSpacing)) }
        content()
    }
}

// ---------------------------------------------------------------- Isian
/** Label isian; tanda bintang wajib merah. */
fun slLabelText(label: String) = buildAnnotatedString {
    if (label.endsWith(" *")) {
        append(label.removeSuffix(" *"))
        withStyle(SpanStyle(color = SlColor.danger600)) { append(" *") }
    } else append(label)
}

/** Isian teks Material bergaris dengan label mengambang. */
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
    keyboardActions: KeyboardActions = KeyboardActions.Default,
    supporting: String? = null,
    trailing: (@Composable () -> Unit)? = null,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        enabled = enabled,
        label = label?.let { { Text(slLabelText(it)) } },
        placeholder = placeholder?.let { { Text(it) } },
        leadingIcon = leadingIcon?.let { { SlIcon(it, null) } },
        trailingIcon = trailing,
        supportingText = supporting?.takeIf { it.isNotBlank() }?.let { { Text(it) } },
        isError = isError,
        visualTransformation = visualTransformation,
        keyboardOptions = keyboardOptions,
        keyboardActions = keyboardActions,
        singleLine = singleLine,
        minLines = minLines,
        maxLines = maxLines,
        shape = RoundedCornerShape(12.dp),
    )
}

/** Kolom cari berbentuk pil (seperti aplikasi Google). */
@Composable fun SlSearchField(value: String, onValueChange: (String) -> Unit, placeholder: String, modifier: Modifier = Modifier, enabled: Boolean = true, onSearch: (() -> Unit)? = null) {
    val focus = androidx.compose.ui.platform.LocalFocusManager.current
    TextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        enabled = enabled,
        placeholder = { Text(placeholder) },
        leadingIcon = { Icon(Icons.Outlined.Search, null) },
        trailingIcon = if (value.isNotEmpty()) ({ IconButton(onClick = { onValueChange("") }) { Icon(Icons.Outlined.Close, "Hapus pencarian") } }) else null,
        singleLine = true,
        keyboardOptions = KeyboardOptions(imeAction = androidx.compose.ui.text.input.ImeAction.Search),
        keyboardActions = KeyboardActions(onSearch = { focus.clearFocus(); onSearch?.invoke() }),
        shape = CircleShape,
        colors = TextFieldDefaults.colors(
            focusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh, unfocusedContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
            disabledContainerColor = MaterialTheme.colorScheme.surfaceContainerHigh,
            focusedIndicatorColor = Color.Transparent, unfocusedIndicatorColor = Color.Transparent, disabledIndicatorColor = Color.Transparent,
        ),
    )
}

/** Kotak pilihan: isian bergaris hanya-baca yang membuka pemilih saat diketuk. */
@Composable fun SlSelectBox(label: String?, value: String, placeholder: String, onClick: () -> Unit, enabled: Boolean = true, icon: String = "chevron_down", modifier: Modifier = Modifier, isError: Boolean = false) {
    val description = listOfNotNull(label?.removeSuffix(" *"), value.ifBlank { placeholder }).joinToString(", ")
    Box(modifier.fillMaxWidth()) {
        OutlinedTextField(
            value = value,
            onValueChange = {},
            modifier = Modifier.fillMaxWidth(),
            readOnly = true,
            enabled = enabled,
            label = label?.let { { Text(slLabelText(it)) } },
            placeholder = { Text(placeholder) },
            trailingIcon = { SlIcon(icon, null) },
            isError = isError,
            singleLine = false, // pilihan panjang tampil utuh
            shape = RoundedCornerShape(12.dp),
        )
        Box(Modifier.matchParentSize().padding(top = 8.dp).clip(RoundedCornerShape(12.dp))
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .semantics { contentDescription = description })
    }
}

/** Keterangan isian dan galat isian (teks pendukung Material). */
@Composable fun SlHelp(text: String) = Text(text, style = MaterialTheme.typography.bodySmall, color = SlColor.textMuted, modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 4.dp))
@Composable fun SlFieldError(text: String) = Text(text, style = MaterialTheme.typography.bodySmall, color = SlColor.danger600, modifier = Modifier.padding(start = 16.dp, end = 16.dp, top = 4.dp))

// ---------------------------------------------------------------- Pesan & dialog
/** Pesan di dalam isi layar: wadah tonal merah (galat) atau biru (info). */
@Composable fun SlMessage(text: String, failure: Boolean, modifier: Modifier = Modifier, dismiss: (() -> Unit)? = null) {
    val container = if (failure) MaterialTheme.colorScheme.errorContainer else MaterialTheme.colorScheme.secondaryContainer
    val ink = if (failure) MaterialTheme.colorScheme.onErrorContainer else MaterialTheme.colorScheme.onSecondaryContainer
    Surface(modifier.fillMaxWidth(), shape = RoundedCornerShape(16.dp), color = container, contentColor = ink) {
        Row(Modifier.padding(start = 16.dp, top = 4.dp, bottom = 4.dp, end = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(if (failure) Icons.Outlined.ErrorOutline else Icons.Outlined.Info, null, Modifier.size(20.dp))
            Text(text, Modifier.weight(1f).padding(horizontal = 12.dp, vertical = 10.dp), style = MaterialTheme.typography.bodyMedium)
            if (dismiss != null) IconButton(onClick = dismiss) { Icon(Icons.Outlined.Close, "Tutup pesan") }
        }
    }
}

/** Dialog sistem Material 3. */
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
        icon = icon?.let { name -> { SlIcon(name, null) } },
        title = { Text(title) },
        text = text,
    )
}

/** Tombol dialog: utama = teks tebal, hapus = merah. */
@Composable fun SlDialogButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, enabled: Boolean = true, destructive: Boolean = false) {
    TextButton(onClick = onClick, modifier = modifier, enabled = enabled,
        colors = ButtonDefaults.textButtonColors(contentColor = if (destructive) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary)) {
        Text(text, fontWeight = FontWeight.SemiBold)
    }
}

/** Indikator proses tipis. */
@Composable fun SlProgress() { LinearProgressIndicator(Modifier.fillMaxWidth().height(3.dp)) }
