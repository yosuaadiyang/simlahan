import SwiftUI
import UIKit

/*
 * Tema native iOS: warna sistem (ikut mode terang/gelap dan kontras tinggi), huruf sistem
 * San Francisco dengan Dynamic Type, dan SF Symbols. Biru dan kuning merek diambil dari
 * palet web (SlWeb di SlGenerated.swift). Padanan Android ada di SlTheme.kt.
 */

private func dynamic(_ light: UIColor, _ dark: UIColor) -> Color {
    Color(UIColor { $0.userInterfaceStyle == .dark ? dark : light })
}

private func hex(_ value: UInt32, alpha: CGFloat = 1) -> UIColor {
    UIColor(red: CGFloat((value >> 16) & 0xFF) / 255, green: CGFloat((value >> 8) & 0xFF) / 255, blue: CGFloat(value & 0xFF) / 255, alpha: alpha)
}

/// Warna layar. Nama token sama dengan web agar padanan Android/web mudah dicari.
enum SlColor {
    // Merek
    static let primary = dynamic(hex(0x1570DC), hex(0x4C9BFF))
    static let primaryFill = primary
    static let primaryHover = dynamic(hex(0x0B5FCC), hex(0x7AB6FF))
    static let primaryStrong = primaryHover
    static let primaryFg = Color.white
    static let primarySoft = dynamic(hex(0xEAF3FE), hex(0x0E2A4A))
    static let link = primary
    static let brand100 = dynamic(hex(0xD2E5FD), hex(0x173B66))
    static let brand200 = dynamic(hex(0xACD0FB), hex(0x1F4D85))
    static let brand700 = primaryHover
    static let brand800 = dynamic(hex(0x0A4FA8), hex(0xA9CFFF))
    static let accent100 = dynamic(hex(0xFFF4CC), hex(0x3D2F00))
    static let accent500 = Color(uiColor: hex(0xF5B700))
    static let accent600 = Color(uiColor: hex(0xD99F00))
    // Bilah navy merek (kartu sambutan); di mode gelap sedikit lebih terang agar tetap terpisah dari latar hitam.
    static let chrome = dynamic(hex(0x0F2B46), hex(0x15334F))
    static let chromeRaised = dynamic(hex(0x1A3A5C), hex(0x1E4466))
    static let chromeFg = Color.white
    static let chromeMuted = Color(uiColor: hex(0xC3D1E0))
    static let chromeLine = Color.white.opacity(0.22)
    // Teks & permukaan sistem
    static let text = Color(.label)
    static let textMuted = Color(.secondaryLabel)
    static let textSubtle = Color(.tertiaryLabel)
    static let bg = Color(.systemGroupedBackground)
    static let surface = Color(.secondarySystemGroupedBackground)
    static let surfaceMuted = Color(.tertiarySystemGroupedBackground)
    static let border = Color(.separator)
    static let borderStrong = Color(.opaqueSeparator)
    static let gray50 = Color(.systemGray6)
    static let gray100 = Color(.systemGray5)
    static let gray200 = Color(.systemGray4)
    static let gray400 = Color(.tertiaryLabel)
    static let gray500 = Color(.secondaryLabel)
    static let gray700 = Color(.secondaryLabel)
    static let gray800 = Color(.label)
    static let gray900 = Color(.label)
    static let gray950 = Color(.label)
    // Status
    static let success600 = Color(.systemGreen)
    static let success700 = dynamic(hex(0x1E7A3C), hex(0x4ADE80))
    static let warning50 = dynamic(hex(0xFFF7E6), hex(0x2E2208))
    static let warning100 = dynamic(hex(0xFFE7B3), hex(0x4A3510))
    static let warning600 = Color(.systemOrange)
    static let warning700 = dynamic(hex(0x9A5B00), hex(0xFFB547))
    static let danger50 = dynamic(hex(0xFEF3F2), hex(0x3A1412))
    static let danger100 = dynamic(hex(0xFEE4E2), hex(0x5A1D19))
    static let danger600 = Color(.systemRed)
    static let danger700 = dynamic(hex(0xB42318), hex(0xFF6B60))
}

/// Sudut kartu dan sel seperti daftar bergrup iOS.
enum SlRadius {
    static let card: CGFloat = 12
    static let field: CGFloat = 10
    static let tile: CGFloat = 7
}

// MARK: - Huruf sistem

extension Font {
    /// Huruf sistem yang mengikuti ukuran teks pilihan pengguna (Dynamic Type).
    /// Ukuran desain lama dipetakan ke gaya teks iOS terdekat.
    static func sl(_ size: CGFloat, _ weight: Int = 400, relativeTo _: Font.TextStyle = .body) -> Font {
        let style: Font.TextStyle
        switch size {
        case 28...: style = .title
        case 22..<28: style = .title2
        case 19..<22: style = .title3
        case 17..<19: style = .body
        case 16..<17: style = .callout
        case 15..<16: style = .subheadline
        case 13..<15: style = .footnote
        case 12..<13: style = .caption
        default: style = .caption2
        }
        return .system(style, design: .default, weight: Font.Weight.sl(weight))
    }
}

extension Font.Weight {
    static func sl(_ weight: Int) -> Font.Weight {
        switch weight {
        case ..<450: .regular
        case 450..<550: .medium
        case 550..<680: .semibold
        case 680..<780: .bold
        default: .heavy
        }
    }
}

/// Gaya teks bersama (nama sama dengan SlTypography Android).
enum SlType {
    static let headline = Font.title2.weight(.bold)
    static let titleLarge = Font.title3.weight(.semibold)
    static let titleMedium = Font.headline
    static let titleSmall = Font.subheadline.weight(.semibold)
    static let bodyLarge = Font.body
    static let body = Font.body
    static let bodySmall = Font.footnote
    static let label = Font.body
    static let labelMedium = Font.footnote.weight(.semibold)
    static let labelSmall = Font.caption
}

// MARK: - SF Symbols

extension SlIconName {
    /// Nama SF Symbol untuk ikon desain (nama ikon sama dengan web/Android).
    var symbol: String {
        switch self {
        case .map: "map"
        case .clock: "clock"
        case .clipboard: "list.clipboard"
        case .users: "person.2"
        case .task: "checkmark.square"
        case .trend: "chart.line.uptrend.xyaxis"
        case .chat: "bubble.left.and.bubble.right"
        case .menu: "line.3.horizontal"
        case .plus: "plus"
        case .minus: "minus"
        case .locate: "location"
        case .layers: "square.3.layers.3d"
        case .search: "magnifyingglass"
        case .mic: "mic"
        case .print: "printer"
        case .command: "scope"
        case .admin: "slider.horizontal.3"
        case .globe: "globe"
        case .logout: "rectangle.portrait.and.arrow.right"
        case .chevronDown: "chevron.down"
        case .home: "house"
        case .grid: "square.grid.2x2"
        case .pin: "mappin.and.ellipse"
        case .user: "person.crop.circle"
        case .back: "chevron.backward"
        case .chevronRight: "chevron.right"
        case .close: "xmark"
        case .folder: "folder"
        case .info: "info.circle"
        case .external: "arrow.up.right.square"
        case .paperclip: "paperclip"
        case .camera: "camera"
        case .check: "checkmark"
        case .save: "square.and.arrow.down"
        case .download: "arrow.down.circle"
        case .trash: "trash"
        case .refresh: "arrow.clockwise"
        case .calendar: "calendar"
        case .send: "paperplane"
        case .pen: "pencil"
        case .sos: "sos"
        case .image: "photo"
        case .panorama: "pano"
        case .lock: "lock"
        case .server: "server.rack"
        }
    }
    /// Warna ubin ikon pada daftar (seperti aplikasi Pengaturan).
    var tileColor: Color {
        switch self {
        case .command, .sos: Color(.systemRed)
        case .map, .pin, .locate, .layers: Color(.systemGreen)
        case .task, .clipboard, .check: Color(.systemOrange)
        case .chat, .users: Color(.systemIndigo)
        case .lock, .server, .admin: Color(.systemGray)
        case .globe, .external, .info: Color(.systemTeal)
        default: SlColor.primary
        }
    }
}
