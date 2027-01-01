import SwiftUI
import UIKit

/*
 * Tema native iOS: warna sistem (ikut mode terang/gelap dan kontras tinggi), huruf sistem
 * San Francisco dengan Dynamic Type, dan SF Symbols. Biru dan kuning merek sama dengan web.
 * Padanan Android ada di SlTheme.kt.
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
    static let primarySoft = dynamic(hex(0xEAF3FE), hex(0x0E2A4A))
    static let link = primary
    /// Biru pekat untuk teks putih di atasnya (gelembung pesan, chip terpilih); sama di mode gelap supaya tetap terbaca.
    static let bubble = Color(uiColor: hex(0x1570DC))
    static let brand800 = dynamic(hex(0x0A4FA8), hex(0xA9CFFF))
    // Teks & permukaan sistem
    static let text = Color(.label)
    static let textMuted = Color(.secondaryLabel)
    static let textSubtle = Color(.tertiaryLabel)
    static let bg = Color(.systemGroupedBackground)
    static let surface = Color(.secondarySystemGroupedBackground)
    static let border = Color(.separator)
    static let gray200 = Color(.systemGray4)
    // Status
    static let success600 = Color(.systemGreen)
    static let success100 = dynamic(hex(0xD3F1DF), hex(0x0F4A2E))
    static let success700 = dynamic(hex(0x1E7A3C), hex(0x4ADE80))
    static let warning100 = dynamic(hex(0xFFE7B3), hex(0x4A3510))
    static let warning600 = Color(.systemOrange)
    static let warning700 = dynamic(hex(0x9A5B00), hex(0xFFB547))
    static let danger100 = dynamic(hex(0xFEE4E2), hex(0x5A1D19))
    static let danger600 = Color(.systemRed)
    static let danger700 = dynamic(hex(0xB42318), hex(0xFF6B60))
}

/// Sudut kartu dan sel seperti daftar bergrup iOS.
enum SlRadius {
    static let card: CGFloat = 12
    static let tile: CGFloat = 7
}
