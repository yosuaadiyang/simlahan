// Dibuat oleh mobile/tools/generate_design.py dari token dan ikon web. Jangan disunting tangan.
import SwiftUI

/// Palet web mentah (tokens.css). Warna layar memakai SlColor di SlTheme.swift.
enum SlWeb {
    static let brand50 = Color(red: 234/255, green: 243/255, blue: 254/255)
    static let brand100 = Color(red: 210/255, green: 229/255, blue: 253/255)
    static let brand200 = Color(red: 172/255, green: 208/255, blue: 251/255)
    static let brand600 = Color(red: 29/255, green: 130/255, blue: 245/255)
    static let brand700 = Color(red: 11/255, green: 95/255, blue: 204/255)
    static let brand800 = Color(red: 10/255, green: 78/255, blue: 168/255)
    static let brand900 = Color(red: 13/255, green: 60/255, blue: 117/255)
    static let accent100 = Color(red: 253/255, green: 240/255, blue: 194/255)
    static let accent400 = Color(red: 249/255, green: 201/255, blue: 51/255)
    static let accent500 = Color(red: 245/255, green: 183/255, blue: 0/255)
    static let accent600 = Color(red: 212/255, green: 156/255, blue: 0/255)
    static let gray0 = Color(red: 255/255, green: 255/255, blue: 255/255)
    static let gray25 = Color(red: 250/255, green: 251/255, blue: 252/255)
    static let gray50 = Color(red: 245/255, green: 247/255, blue: 250/255)
    static let gray100 = Color(red: 237/255, green: 241/255, blue: 245/255)
    static let gray200 = Color(red: 224/255, green: 231/255, blue: 238/255)
    static let gray300 = Color(red: 203/255, green: 213/255, blue: 223/255)
    static let gray400 = Color(red: 154/255, green: 168/255, blue: 183/255)
    static let gray500 = Color(red: 116/255, green: 132/255, blue: 151/255)
    static let gray600 = Color(red: 86/255, green: 103/255, blue: 123/255)
    static let gray700 = Color(red: 61/255, green: 78/255, blue: 98/255)
    static let gray800 = Color(red: 31/255, green: 48/255, blue: 68/255)
    static let gray900 = Color(red: 21/255, green: 36/255, blue: 54/255)
    static let gray950 = Color(red: 11/255, green: 23/255, blue: 38/255)
    static let success50 = Color(red: 238/255, green: 247/255, blue: 242/255)
    static let success100 = Color(red: 214/255, green: 237/255, blue: 224/255)
    static let success600 = Color(red: 30/255, green: 123/255, blue: 79/255)
    static let success700 = Color(red: 22/255, green: 92/255, blue: 59/255)
    static let warning50 = Color(red: 255/255, green: 249/255, blue: 230/255)
    static let warning100 = Color(red: 253/255, green: 240/255, blue: 194/255)
    static let warning600 = Color(red: 245/255, green: 183/255, blue: 0/255)
    static let warning700 = Color(red: 138/255, green: 90/255, blue: 0/255)
    static let danger50 = Color(red: 253/255, green: 241/255, blue: 240/255)
    static let danger100 = Color(red: 250/255, green: 220/255, blue: 217/255)
    static let danger600 = Color(red: 200/255, green: 38/255, blue: 29/255)
    static let danger700 = Color(red: 159/255, green: 29/255, blue: 22/255)
    static let info50 = Color(red: 234/255, green: 243/255, blue: 254/255)
    static let info100 = Color(red: 210/255, green: 229/255, blue: 253/255)
    static let info600 = Color(red: 29/255, green: 130/255, blue: 245/255)
    static let info700 = Color(red: 11/255, green: 95/255, blue: 204/255)
    static let bg = Color(red: 242/255, green: 245/255, blue: 248/255)
    static let surface = Color(red: 255/255, green: 255/255, blue: 255/255)
    static let surfaceMuted = Color(red: 245/255, green: 247/255, blue: 250/255)
    static let border = Color(red: 224/255, green: 231/255, blue: 238/255)
    static let borderStrong = Color(red: 203/255, green: 213/255, blue: 223/255)
    static let text = Color(red: 21/255, green: 36/255, blue: 54/255)
    static let textMuted = Color(red: 86/255, green: 103/255, blue: 123/255)
    static let textSubtle = Color(red: 95/255, green: 112/255, blue: 134/255)
    static let primary = Color(red: 29/255, green: 130/255, blue: 245/255)
    static let primaryFill = Color(red: 21/255, green: 112/255, blue: 220/255)
    static let primaryHover = Color(red: 11/255, green: 95/255, blue: 204/255)
    static let primaryStrong = Color(red: 10/255, green: 78/255, blue: 168/255)
    static let primarySoft = Color(red: 234/255, green: 243/255, blue: 254/255)
    static let primaryFg = Color(red: 255/255, green: 255/255, blue: 255/255)
    static let link = Color(red: 11/255, green: 95/255, blue: 204/255)
    static let chrome = Color(red: 15/255, green: 43/255, blue: 70/255)
    static let chromeRaised = Color(red: 23/255, green: 58/255, blue: 92/255)
    static let chromeFg = Color(red: 255/255, green: 255/255, blue: 255/255)
    static let chromeMuted = Color(red: 169/255, green: 191/255, blue: 212/255)
    static let chromeLine = Color(red: 255/255, green: 255/255, blue: 255/255, opacity: 0.14)
}

enum SlSize {
    static let radiusXs: CGFloat = 4.0
    static let radiusSm: CGFloat = 6.0
    static let radius: CGFloat = 8.0
    static let radiusLg: CGFloat = 12.0
    static let radiusXl: CGFloat = 18.0
    static let neatlineSegment: CGFloat = 28.0
}

let slNeatlineColors: [Color] = [Color(red: 245/255, green: 183/255, blue: 0/255), Color(red: 255/255, green: 255/255, blue: 255/255)]
let slNeatlineOnLightColors: [Color] = [Color(red: 245/255, green: 183/255, blue: 0/255), Color(red: 15/255, green: 43/255, blue: 70/255)]

/// Ikon garis 24x24, sama dengan web. Bagian `filled` diisi (titik pusat).
enum SlIconName: String, CaseIterable { case map = "map"; case clock = "clock"; case clipboard = "clipboard"; case users = "users"; case task = "task"; case trend = "trend"; case chat = "chat"; case menu = "menu"; case plus = "plus"; case minus = "minus"; case locate = "locate"; case layers = "layers"; case search = "search"; case mic = "mic"; case print = "print"; case command = "command"; case admin = "admin"; case globe = "globe"; case logout = "logout"; case chevronDown = "chevron_down"; case home = "home"; case grid = "grid"; case pin = "pin"; case user = "user"; case back = "back"; case chevronRight = "chevron_right"; case close = "close"; case folder = "folder"; case info = "info"; case external = "external"; case paperclip = "paperclip"; case camera = "camera"; case check = "check"; case save = "save"; case download = "download"; case trash = "trash"; case refresh = "refresh"; case calendar = "calendar"; case send = "send"; case pen = "pen"; case sos = "sos"; case image = "image"; case panorama = "panorama"; case lock = "lock"; case server = "server" }

extension SlIconName {
    /// Bagian ikon dalam koordinat 24x24: (jalur, diisi).
    var parts: [(Path, Bool)] {
        switch self {
        case .map:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 9, y: 4))
                    p.addLine(to: CGPoint(x: 3, y: 6))
                    p.addLine(to: CGPoint(x: 3, y: 20))
                    p.addLine(to: CGPoint(x: 9, y: 18))
                    p.addLine(to: CGPoint(x: 15, y: 20))
                    p.addLine(to: CGPoint(x: 21, y: 18))
                    p.addLine(to: CGPoint(x: 21, y: 4))
                    p.addLine(to: CGPoint(x: 15, y: 6))
                    p.addLine(to: CGPoint(x: 9, y: 4))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 9, y: 4))
                    p.addLine(to: CGPoint(x: 9, y: 18))
                    p.move(to: CGPoint(x: 15, y: 6))
                    p.addLine(to: CGPoint(x: 15, y: 20))
                }, false),
            ]
        case .clock:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 20.5, y: 12))
                    p.addCurve(to: CGPoint(x: 19.361, y: 16.25), control1: CGPoint(x: 20.5, y: 13.492), control2: CGPoint(x: 20.107, y: 14.958))
                    p.addCurve(to: CGPoint(x: 16.25, y: 19.361), control1: CGPoint(x: 18.615, y: 17.542), control2: CGPoint(x: 17.542, y: 18.615))
                    p.addCurve(to: CGPoint(x: 12, y: 20.5), control1: CGPoint(x: 14.958, y: 20.107), control2: CGPoint(x: 13.492, y: 20.5))
                    p.addCurve(to: CGPoint(x: 7.75, y: 19.361), control1: CGPoint(x: 10.508, y: 20.5), control2: CGPoint(x: 9.042, y: 20.107))
                    p.addCurve(to: CGPoint(x: 4.639, y: 16.25), control1: CGPoint(x: 6.458, y: 18.615), control2: CGPoint(x: 5.385, y: 17.542))
                    p.addCurve(to: CGPoint(x: 3.5, y: 12), control1: CGPoint(x: 3.893, y: 14.958), control2: CGPoint(x: 3.5, y: 13.492))
                    p.addCurve(to: CGPoint(x: 4.639, y: 7.75), control1: CGPoint(x: 3.5, y: 10.508), control2: CGPoint(x: 3.893, y: 9.042))
                    p.addCurve(to: CGPoint(x: 7.75, y: 4.639), control1: CGPoint(x: 5.385, y: 6.458), control2: CGPoint(x: 6.458, y: 5.385))
                    p.addCurve(to: CGPoint(x: 12, y: 3.5), control1: CGPoint(x: 9.042, y: 3.893), control2: CGPoint(x: 10.508, y: 3.5))
                    p.addCurve(to: CGPoint(x: 16.25, y: 4.639), control1: CGPoint(x: 13.492, y: 3.5), control2: CGPoint(x: 14.958, y: 3.893))
                    p.addCurve(to: CGPoint(x: 19.361, y: 7.75), control1: CGPoint(x: 17.542, y: 5.385), control2: CGPoint(x: 18.615, y: 6.458))
                    p.addCurve(to: CGPoint(x: 20.5, y: 12), control1: CGPoint(x: 20.107, y: 9.042), control2: CGPoint(x: 20.5, y: 10.508))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 7.5))
                    p.addLine(to: CGPoint(x: 12, y: 12))
                    p.addLine(to: CGPoint(x: 15, y: 14))
                }, false),
            ]
        case .clipboard:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 9, y: 3.5))
                    p.addLine(to: CGPoint(x: 15, y: 3.5))
                    p.addLine(to: CGPoint(x: 15, y: 6.5))
                    p.addLine(to: CGPoint(x: 9, y: 6.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 15, y: 5))
                    p.addLine(to: CGPoint(x: 18, y: 5))
                    p.addLine(to: CGPoint(x: 18, y: 20.5))
                    p.addLine(to: CGPoint(x: 6, y: 20.5))
                    p.addLine(to: CGPoint(x: 6, y: 5))
                    p.addLine(to: CGPoint(x: 9, y: 5))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 9, y: 11.5))
                    p.addLine(to: CGPoint(x: 15, y: 11.5))
                    p.move(to: CGPoint(x: 9, y: 15.5))
                    p.addLine(to: CGPoint(x: 13, y: 15.5))
                }, false),
            ]
        case .users:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12.2, y: 8))
                    p.addCurve(to: CGPoint(x: 11.771, y: 9.6), control1: CGPoint(x: 12.2, y: 8.562), control2: CGPoint(x: 12.052, y: 9.114))
                    p.addCurve(to: CGPoint(x: 10.6, y: 10.771), control1: CGPoint(x: 11.49, y: 10.086), control2: CGPoint(x: 11.086, y: 10.49))
                    p.addCurve(to: CGPoint(x: 9, y: 11.2), control1: CGPoint(x: 10.114, y: 11.052), control2: CGPoint(x: 9.562, y: 11.2))
                    p.addCurve(to: CGPoint(x: 7.4, y: 10.771), control1: CGPoint(x: 8.438, y: 11.2), control2: CGPoint(x: 7.886, y: 11.052))
                    p.addCurve(to: CGPoint(x: 6.229, y: 9.6), control1: CGPoint(x: 6.914, y: 10.49), control2: CGPoint(x: 6.51, y: 10.086))
                    p.addCurve(to: CGPoint(x: 5.8, y: 8), control1: CGPoint(x: 5.948, y: 9.114), control2: CGPoint(x: 5.8, y: 8.562))
                    p.addCurve(to: CGPoint(x: 6.229, y: 6.4), control1: CGPoint(x: 5.8, y: 7.438), control2: CGPoint(x: 5.948, y: 6.886))
                    p.addCurve(to: CGPoint(x: 7.4, y: 5.229), control1: CGPoint(x: 6.51, y: 5.914), control2: CGPoint(x: 6.914, y: 5.51))
                    p.addCurve(to: CGPoint(x: 9, y: 4.8), control1: CGPoint(x: 7.886, y: 4.948), control2: CGPoint(x: 8.438, y: 4.8))
                    p.addCurve(to: CGPoint(x: 10.6, y: 5.229), control1: CGPoint(x: 9.562, y: 4.8), control2: CGPoint(x: 10.114, y: 4.948))
                    p.addCurve(to: CGPoint(x: 11.771, y: 6.4), control1: CGPoint(x: 11.086, y: 5.51), control2: CGPoint(x: 11.49, y: 5.914))
                    p.addCurve(to: CGPoint(x: 12.2, y: 8), control1: CGPoint(x: 12.052, y: 6.886), control2: CGPoint(x: 12.2, y: 7.438))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 3, y: 20))
                    p.addCurve(to: CGPoint(x: 9, y: 14), control1: CGPoint(x: 3, y: 16.7), control2: CGPoint(x: 5.7, y: 14))
                    p.addCurve(to: CGPoint(x: 15, y: 20), control1: CGPoint(x: 12.3, y: 14), control2: CGPoint(x: 15, y: 16.7))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 16, y: 5.2))
                    p.addCurve(to: CGPoint(x: 17.396, y: 6.302), control1: CGPoint(x: 16.566, y: 5.418), control2: CGPoint(x: 17.053, y: 5.802))
                    p.addCurve(to: CGPoint(x: 17.923, y: 8), control1: CGPoint(x: 17.739, y: 6.801), control2: CGPoint(x: 17.923, y: 7.394))
                    p.addCurve(to: CGPoint(x: 17.396, y: 9.698), control1: CGPoint(x: 17.923, y: 8.606), control2: CGPoint(x: 17.739, y: 9.199))
                    p.addCurve(to: CGPoint(x: 16, y: 10.8), control1: CGPoint(x: 17.053, y: 10.198), control2: CGPoint(x: 16.566, y: 10.582))
                    p.move(to: CGPoint(x: 18, y: 14.4))
                    p.addCurve(to: CGPoint(x: 21, y: 19), control1: CGPoint(x: 19.8, y: 15.2), control2: CGPoint(x: 21, y: 17))
                }, false),
            ]
        case .task:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 7, y: 4))
                    p.addLine(to: CGPoint(x: 17, y: 4))
                    p.addCurve(to: CGPoint(x: 18.5, y: 4.402), control1: CGPoint(x: 17.527, y: 4), control2: CGPoint(x: 18.044, y: 4.139))
                    p.addCurve(to: CGPoint(x: 19.598, y: 5.5), control1: CGPoint(x: 18.956, y: 4.665), control2: CGPoint(x: 19.335, y: 5.044))
                    p.addCurve(to: CGPoint(x: 20, y: 7), control1: CGPoint(x: 19.861, y: 5.956), control2: CGPoint(x: 20, y: 6.473))
                    p.addLine(to: CGPoint(x: 20, y: 17))
                    p.addCurve(to: CGPoint(x: 19.598, y: 18.5), control1: CGPoint(x: 20, y: 17.527), control2: CGPoint(x: 19.861, y: 18.044))
                    p.addCurve(to: CGPoint(x: 18.5, y: 19.598), control1: CGPoint(x: 19.335, y: 18.956), control2: CGPoint(x: 18.956, y: 19.335))
                    p.addCurve(to: CGPoint(x: 17, y: 20), control1: CGPoint(x: 18.044, y: 19.861), control2: CGPoint(x: 17.527, y: 20))
                    p.addLine(to: CGPoint(x: 7, y: 20))
                    p.addCurve(to: CGPoint(x: 5.5, y: 19.598), control1: CGPoint(x: 6.473, y: 20), control2: CGPoint(x: 5.956, y: 19.861))
                    p.addCurve(to: CGPoint(x: 4.402, y: 18.5), control1: CGPoint(x: 5.044, y: 19.335), control2: CGPoint(x: 4.665, y: 18.956))
                    p.addCurve(to: CGPoint(x: 4, y: 17), control1: CGPoint(x: 4.139, y: 18.044), control2: CGPoint(x: 4, y: 17.527))
                    p.addLine(to: CGPoint(x: 4, y: 7))
                    p.addCurve(to: CGPoint(x: 4.402, y: 5.5), control1: CGPoint(x: 4, y: 6.473), control2: CGPoint(x: 4.139, y: 5.956))
                    p.addCurve(to: CGPoint(x: 5.5, y: 4.402), control1: CGPoint(x: 4.665, y: 5.044), control2: CGPoint(x: 5.044, y: 4.665))
                    p.addCurve(to: CGPoint(x: 7, y: 4), control1: CGPoint(x: 5.956, y: 4.139), control2: CGPoint(x: 6.473, y: 4))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 8.5, y: 12))
                    p.addLine(to: CGPoint(x: 11, y: 14.5))
                    p.addLine(to: CGPoint(x: 16, y: 9.5))
                }, false),
            ]
        case .trend:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 19.5))
                    p.addLine(to: CGPoint(x: 20, y: 19.5))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 15))
                    p.addLine(to: CGPoint(x: 9.5, y: 10.5))
                    p.addLine(to: CGPoint(x: 13, y: 14))
                    p.addLine(to: CGPoint(x: 19, y: 7.5))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 15, y: 7.5))
                    p.addLine(to: CGPoint(x: 19, y: 7.5))
                    p.addLine(to: CGPoint(x: 19, y: 11.5))
                }, false),
            ]
        case .chat:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 5))
                    p.addLine(to: CGPoint(x: 19, y: 5))
                    p.addCurve(to: CGPoint(x: 19.5, y: 5.134), control1: CGPoint(x: 19.176, y: 5), control2: CGPoint(x: 19.348, y: 5.046))
                    p.addCurve(to: CGPoint(x: 19.866, y: 5.5), control1: CGPoint(x: 19.652, y: 5.222), control2: CGPoint(x: 19.778, y: 5.348))
                    p.addCurve(to: CGPoint(x: 20, y: 6), control1: CGPoint(x: 19.954, y: 5.652), control2: CGPoint(x: 20, y: 5.824))
                    p.addLine(to: CGPoint(x: 20, y: 16))
                    p.addCurve(to: CGPoint(x: 19.866, y: 16.5), control1: CGPoint(x: 20, y: 16.176), control2: CGPoint(x: 19.954, y: 16.348))
                    p.addCurve(to: CGPoint(x: 19.5, y: 16.866), control1: CGPoint(x: 19.778, y: 16.652), control2: CGPoint(x: 19.652, y: 16.778))
                    p.addCurve(to: CGPoint(x: 19, y: 17), control1: CGPoint(x: 19.348, y: 16.954), control2: CGPoint(x: 19.176, y: 17))
                    p.addLine(to: CGPoint(x: 11, y: 17))
                    p.addLine(to: CGPoint(x: 6, y: 21))
                    p.addLine(to: CGPoint(x: 6, y: 17))
                    p.addLine(to: CGPoint(x: 5, y: 17))
                    p.addCurve(to: CGPoint(x: 4.5, y: 16.866), control1: CGPoint(x: 4.824, y: 17), control2: CGPoint(x: 4.652, y: 16.954))
                    p.addCurve(to: CGPoint(x: 4.134, y: 16.5), control1: CGPoint(x: 4.348, y: 16.778), control2: CGPoint(x: 4.222, y: 16.652))
                    p.addCurve(to: CGPoint(x: 4, y: 16), control1: CGPoint(x: 4.046, y: 16.348), control2: CGPoint(x: 4, y: 16.176))
                    p.addLine(to: CGPoint(x: 4, y: 6))
                    p.addCurve(to: CGPoint(x: 4.134, y: 5.5), control1: CGPoint(x: 4, y: 5.824), control2: CGPoint(x: 4.046, y: 5.652))
                    p.addCurve(to: CGPoint(x: 4.5, y: 5.134), control1: CGPoint(x: 4.222, y: 5.348), control2: CGPoint(x: 4.348, y: 5.222))
                    p.addCurve(to: CGPoint(x: 5, y: 5), control1: CGPoint(x: 4.652, y: 5.046), control2: CGPoint(x: 4.824, y: 5))
                    p.closeSubpath()
                }, false),
            ]
        case .menu:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 7))
                    p.addLine(to: CGPoint(x: 20, y: 7))
                    p.move(to: CGPoint(x: 4, y: 12))
                    p.addLine(to: CGPoint(x: 20, y: 12))
                    p.move(to: CGPoint(x: 4, y: 17))
                    p.addLine(to: CGPoint(x: 20, y: 17))
                }, false),
            ]
        case .plus:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 5))
                    p.addLine(to: CGPoint(x: 12, y: 19))
                    p.move(to: CGPoint(x: 5, y: 12))
                    p.addLine(to: CGPoint(x: 19, y: 12))
                }, false),
            ]
        case .minus:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 12))
                    p.addLine(to: CGPoint(x: 19, y: 12))
                }, false),
            ]
        case .locate:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 18, y: 12))
                    p.addCurve(to: CGPoint(x: 17.196, y: 15), control1: CGPoint(x: 18, y: 13.053), control2: CGPoint(x: 17.723, y: 14.088))
                    p.addCurve(to: CGPoint(x: 15, y: 17.196), control1: CGPoint(x: 16.67, y: 15.912), control2: CGPoint(x: 15.912, y: 16.67))
                    p.addCurve(to: CGPoint(x: 12, y: 18), control1: CGPoint(x: 14.088, y: 17.723), control2: CGPoint(x: 13.053, y: 18))
                    p.addCurve(to: CGPoint(x: 9, y: 17.196), control1: CGPoint(x: 10.947, y: 18), control2: CGPoint(x: 9.912, y: 17.723))
                    p.addCurve(to: CGPoint(x: 6.804, y: 15), control1: CGPoint(x: 8.088, y: 16.67), control2: CGPoint(x: 7.33, y: 15.912))
                    p.addCurve(to: CGPoint(x: 6, y: 12), control1: CGPoint(x: 6.277, y: 14.088), control2: CGPoint(x: 6, y: 13.053))
                    p.addCurve(to: CGPoint(x: 6.804, y: 9), control1: CGPoint(x: 6, y: 10.947), control2: CGPoint(x: 6.277, y: 9.912))
                    p.addCurve(to: CGPoint(x: 9, y: 6.804), control1: CGPoint(x: 7.33, y: 8.088), control2: CGPoint(x: 8.088, y: 7.33))
                    p.addCurve(to: CGPoint(x: 12, y: 6), control1: CGPoint(x: 9.912, y: 6.277), control2: CGPoint(x: 10.947, y: 6))
                    p.addCurve(to: CGPoint(x: 15, y: 6.804), control1: CGPoint(x: 13.053, y: 6), control2: CGPoint(x: 14.088, y: 6.277))
                    p.addCurve(to: CGPoint(x: 17.196, y: 9), control1: CGPoint(x: 15.912, y: 7.33), control2: CGPoint(x: 16.67, y: 8.088))
                    p.addCurve(to: CGPoint(x: 18, y: 12), control1: CGPoint(x: 17.723, y: 9.912), control2: CGPoint(x: 18, y: 10.947))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 2.5))
                    p.addLine(to: CGPoint(x: 12, y: 6.5))
                    p.move(to: CGPoint(x: 12, y: 17.5))
                    p.addLine(to: CGPoint(x: 12, y: 21.5))
                    p.move(to: CGPoint(x: 2.5, y: 12))
                    p.addLine(to: CGPoint(x: 6.5, y: 12))
                    p.move(to: CGPoint(x: 17.5, y: 12))
                    p.addLine(to: CGPoint(x: 21.5, y: 12))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 13.6, y: 12))
                    p.addCurve(to: CGPoint(x: 13.386, y: 12.8), control1: CGPoint(x: 13.6, y: 12.281), control2: CGPoint(x: 13.526, y: 12.557))
                    p.addCurve(to: CGPoint(x: 12.8, y: 13.386), control1: CGPoint(x: 13.245, y: 13.043), control2: CGPoint(x: 13.043, y: 13.245))
                    p.addCurve(to: CGPoint(x: 12, y: 13.6), control1: CGPoint(x: 12.557, y: 13.526), control2: CGPoint(x: 12.281, y: 13.6))
                    p.addCurve(to: CGPoint(x: 11.2, y: 13.386), control1: CGPoint(x: 11.719, y: 13.6), control2: CGPoint(x: 11.443, y: 13.526))
                    p.addCurve(to: CGPoint(x: 10.614, y: 12.8), control1: CGPoint(x: 10.957, y: 13.245), control2: CGPoint(x: 10.755, y: 13.043))
                    p.addCurve(to: CGPoint(x: 10.4, y: 12), control1: CGPoint(x: 10.474, y: 12.557), control2: CGPoint(x: 10.4, y: 12.281))
                    p.addCurve(to: CGPoint(x: 10.614, y: 11.2), control1: CGPoint(x: 10.4, y: 11.719), control2: CGPoint(x: 10.474, y: 11.443))
                    p.addCurve(to: CGPoint(x: 11.2, y: 10.614), control1: CGPoint(x: 10.755, y: 10.957), control2: CGPoint(x: 10.957, y: 10.755))
                    p.addCurve(to: CGPoint(x: 12, y: 10.4), control1: CGPoint(x: 11.443, y: 10.474), control2: CGPoint(x: 11.719, y: 10.4))
                    p.addCurve(to: CGPoint(x: 12.8, y: 10.614), control1: CGPoint(x: 12.281, y: 10.4), control2: CGPoint(x: 12.557, y: 10.474))
                    p.addCurve(to: CGPoint(x: 13.386, y: 11.2), control1: CGPoint(x: 13.043, y: 10.755), control2: CGPoint(x: 13.245, y: 10.957))
                    p.addCurve(to: CGPoint(x: 13.6, y: 12), control1: CGPoint(x: 13.526, y: 11.443), control2: CGPoint(x: 13.6, y: 11.719))
                    p.closeSubpath()
                }, true),
            ]
        case .layers:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 4))
                    p.addLine(to: CGPoint(x: 21, y: 9))
                    p.addLine(to: CGPoint(x: 12, y: 14))
                    p.addLine(to: CGPoint(x: 3, y: 9))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 3, y: 14))
                    p.addLine(to: CGPoint(x: 12, y: 19))
                    p.addLine(to: CGPoint(x: 21, y: 14))
                }, false),
            ]
        case .search:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 17.5, y: 11))
                    p.addCurve(to: CGPoint(x: 16.629, y: 14.25), control1: CGPoint(x: 17.5, y: 12.141), control2: CGPoint(x: 17.2, y: 13.262))
                    p.addCurve(to: CGPoint(x: 14.25, y: 16.629), control1: CGPoint(x: 16.059, y: 15.238), control2: CGPoint(x: 15.238, y: 16.059))
                    p.addCurve(to: CGPoint(x: 11, y: 17.5), control1: CGPoint(x: 13.262, y: 17.2), control2: CGPoint(x: 12.141, y: 17.5))
                    p.addCurve(to: CGPoint(x: 7.75, y: 16.629), control1: CGPoint(x: 9.859, y: 17.5), control2: CGPoint(x: 8.738, y: 17.2))
                    p.addCurve(to: CGPoint(x: 5.371, y: 14.25), control1: CGPoint(x: 6.762, y: 16.059), control2: CGPoint(x: 5.941, y: 15.238))
                    p.addCurve(to: CGPoint(x: 4.5, y: 11), control1: CGPoint(x: 4.8, y: 13.262), control2: CGPoint(x: 4.5, y: 12.141))
                    p.addCurve(to: CGPoint(x: 5.371, y: 7.75), control1: CGPoint(x: 4.5, y: 9.859), control2: CGPoint(x: 4.8, y: 8.738))
                    p.addCurve(to: CGPoint(x: 7.75, y: 5.371), control1: CGPoint(x: 5.941, y: 6.762), control2: CGPoint(x: 6.762, y: 5.941))
                    p.addCurve(to: CGPoint(x: 11, y: 4.5), control1: CGPoint(x: 8.738, y: 4.8), control2: CGPoint(x: 9.859, y: 4.5))
                    p.addCurve(to: CGPoint(x: 14.25, y: 5.371), control1: CGPoint(x: 12.141, y: 4.5), control2: CGPoint(x: 13.262, y: 4.8))
                    p.addCurve(to: CGPoint(x: 16.629, y: 7.75), control1: CGPoint(x: 15.238, y: 5.941), control2: CGPoint(x: 16.059, y: 6.762))
                    p.addCurve(to: CGPoint(x: 17.5, y: 11), control1: CGPoint(x: 17.2, y: 8.738), control2: CGPoint(x: 17.5, y: 9.859))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 16, y: 16))
                    p.addLine(to: CGPoint(x: 20.5, y: 20.5))
                }, false),
            ]
        case .mic:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 3))
                    p.addLine(to: CGPoint(x: 12, y: 3))
                    p.addCurve(to: CGPoint(x: 13.5, y: 3.402), control1: CGPoint(x: 12.527, y: 3), control2: CGPoint(x: 13.044, y: 3.139))
                    p.addCurve(to: CGPoint(x: 14.598, y: 4.5), control1: CGPoint(x: 13.956, y: 3.665), control2: CGPoint(x: 14.335, y: 4.044))
                    p.addCurve(to: CGPoint(x: 15, y: 6), control1: CGPoint(x: 14.861, y: 4.956), control2: CGPoint(x: 15, y: 5.473))
                    p.addLine(to: CGPoint(x: 15, y: 11))
                    p.addCurve(to: CGPoint(x: 14.598, y: 12.5), control1: CGPoint(x: 15, y: 11.527), control2: CGPoint(x: 14.861, y: 12.044))
                    p.addCurve(to: CGPoint(x: 13.5, y: 13.598), control1: CGPoint(x: 14.335, y: 12.956), control2: CGPoint(x: 13.956, y: 13.335))
                    p.addCurve(to: CGPoint(x: 12, y: 14), control1: CGPoint(x: 13.044, y: 13.861), control2: CGPoint(x: 12.527, y: 14))
                    p.addLine(to: CGPoint(x: 12, y: 14))
                    p.addCurve(to: CGPoint(x: 10.5, y: 13.598), control1: CGPoint(x: 11.473, y: 14), control2: CGPoint(x: 10.956, y: 13.861))
                    p.addCurve(to: CGPoint(x: 9.402, y: 12.5), control1: CGPoint(x: 10.044, y: 13.335), control2: CGPoint(x: 9.665, y: 12.956))
                    p.addCurve(to: CGPoint(x: 9, y: 11), control1: CGPoint(x: 9.139, y: 12.044), control2: CGPoint(x: 9, y: 11.527))
                    p.addLine(to: CGPoint(x: 9, y: 6))
                    p.addCurve(to: CGPoint(x: 9.402, y: 4.5), control1: CGPoint(x: 9, y: 5.473), control2: CGPoint(x: 9.139, y: 4.956))
                    p.addCurve(to: CGPoint(x: 10.5, y: 3.402), control1: CGPoint(x: 9.665, y: 4.044), control2: CGPoint(x: 10.044, y: 3.665))
                    p.addCurve(to: CGPoint(x: 12, y: 3), control1: CGPoint(x: 10.956, y: 3.139), control2: CGPoint(x: 11.473, y: 3))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 11))
                    p.addCurve(to: CGPoint(x: 6.741, y: 14.821), control1: CGPoint(x: 5.5, y: 12.372), control2: CGPoint(x: 5.935, y: 13.71))
                    p.addCurve(to: CGPoint(x: 9.991, y: 17.182), control1: CGPoint(x: 7.548, y: 15.931), control2: CGPoint(x: 8.686, y: 16.758))
                    p.addCurve(to: CGPoint(x: 14.009, y: 17.182), control1: CGPoint(x: 11.297, y: 17.606), control2: CGPoint(x: 12.703, y: 17.606))
                    p.addCurve(to: CGPoint(x: 17.259, y: 14.821), control1: CGPoint(x: 15.314, y: 16.758), control2: CGPoint(x: 16.452, y: 15.931))
                    p.addCurve(to: CGPoint(x: 18.5, y: 11), control1: CGPoint(x: 18.065, y: 13.71), control2: CGPoint(x: 18.5, y: 12.372))
                    p.move(to: CGPoint(x: 12, y: 17.5))
                    p.addLine(to: CGPoint(x: 12, y: 21))
                }, false),
            ]
        case .print:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 7, y: 9))
                    p.addLine(to: CGPoint(x: 7, y: 4))
                    p.addLine(to: CGPoint(x: 17, y: 4))
                    p.addLine(to: CGPoint(x: 17, y: 9))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 9))
                    p.addLine(to: CGPoint(x: 18.5, y: 9))
                    p.addCurve(to: CGPoint(x: 19.25, y: 9.201), control1: CGPoint(x: 18.763, y: 9), control2: CGPoint(x: 19.022, y: 9.069))
                    p.addCurve(to: CGPoint(x: 19.799, y: 9.75), control1: CGPoint(x: 19.478, y: 9.333), control2: CGPoint(x: 19.667, y: 9.522))
                    p.addCurve(to: CGPoint(x: 20, y: 10.5), control1: CGPoint(x: 19.931, y: 9.978), control2: CGPoint(x: 20, y: 10.237))
                    p.addLine(to: CGPoint(x: 20, y: 14.5))
                    p.addCurve(to: CGPoint(x: 19.799, y: 15.25), control1: CGPoint(x: 20, y: 14.763), control2: CGPoint(x: 19.931, y: 15.022))
                    p.addCurve(to: CGPoint(x: 19.25, y: 15.799), control1: CGPoint(x: 19.667, y: 15.478), control2: CGPoint(x: 19.478, y: 15.667))
                    p.addCurve(to: CGPoint(x: 18.5, y: 16), control1: CGPoint(x: 19.022, y: 15.931), control2: CGPoint(x: 18.763, y: 16))
                    p.addLine(to: CGPoint(x: 5.5, y: 16))
                    p.addCurve(to: CGPoint(x: 4.75, y: 15.799), control1: CGPoint(x: 5.237, y: 16), control2: CGPoint(x: 4.978, y: 15.931))
                    p.addCurve(to: CGPoint(x: 4.201, y: 15.25), control1: CGPoint(x: 4.522, y: 15.667), control2: CGPoint(x: 4.333, y: 15.478))
                    p.addCurve(to: CGPoint(x: 4, y: 14.5), control1: CGPoint(x: 4.069, y: 15.022), control2: CGPoint(x: 4, y: 14.763))
                    p.addLine(to: CGPoint(x: 4, y: 10.5))
                    p.addCurve(to: CGPoint(x: 4.201, y: 9.75), control1: CGPoint(x: 4, y: 10.237), control2: CGPoint(x: 4.069, y: 9.978))
                    p.addCurve(to: CGPoint(x: 4.75, y: 9.201), control1: CGPoint(x: 4.333, y: 9.522), control2: CGPoint(x: 4.522, y: 9.333))
                    p.addCurve(to: CGPoint(x: 5.5, y: 9), control1: CGPoint(x: 4.978, y: 9.069), control2: CGPoint(x: 5.237, y: 9))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 7, y: 14))
                    p.addLine(to: CGPoint(x: 17, y: 14))
                    p.addLine(to: CGPoint(x: 17, y: 20))
                    p.addLine(to: CGPoint(x: 7, y: 20))
                    p.closeSubpath()
                }, false),
            ]
        case .command:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 20, y: 12))
                    p.addCurve(to: CGPoint(x: 18.928, y: 16), control1: CGPoint(x: 20, y: 13.404), control2: CGPoint(x: 19.63, y: 14.784))
                    p.addCurve(to: CGPoint(x: 16, y: 18.928), control1: CGPoint(x: 18.226, y: 17.216), control2: CGPoint(x: 17.216, y: 18.226))
                    p.addCurve(to: CGPoint(x: 12, y: 20), control1: CGPoint(x: 14.784, y: 19.63), control2: CGPoint(x: 13.404, y: 20))
                    p.addCurve(to: CGPoint(x: 8, y: 18.928), control1: CGPoint(x: 10.596, y: 20), control2: CGPoint(x: 9.216, y: 19.63))
                    p.addCurve(to: CGPoint(x: 5.072, y: 16), control1: CGPoint(x: 6.784, y: 18.226), control2: CGPoint(x: 5.774, y: 17.216))
                    p.addCurve(to: CGPoint(x: 4, y: 12), control1: CGPoint(x: 4.37, y: 14.784), control2: CGPoint(x: 4, y: 13.404))
                    p.addCurve(to: CGPoint(x: 5.072, y: 8), control1: CGPoint(x: 4, y: 10.596), control2: CGPoint(x: 4.37, y: 9.216))
                    p.addCurve(to: CGPoint(x: 8, y: 5.072), control1: CGPoint(x: 5.774, y: 6.784), control2: CGPoint(x: 6.784, y: 5.774))
                    p.addCurve(to: CGPoint(x: 12, y: 4), control1: CGPoint(x: 9.216, y: 4.37), control2: CGPoint(x: 10.596, y: 4))
                    p.addCurve(to: CGPoint(x: 16, y: 5.072), control1: CGPoint(x: 13.404, y: 4), control2: CGPoint(x: 14.784, y: 4.37))
                    p.addCurve(to: CGPoint(x: 18.928, y: 8), control1: CGPoint(x: 17.216, y: 5.774), control2: CGPoint(x: 18.226, y: 6.784))
                    p.addCurve(to: CGPoint(x: 20, y: 12), control1: CGPoint(x: 19.63, y: 9.216), control2: CGPoint(x: 20, y: 10.596))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 14.5, y: 12))
                    p.addCurve(to: CGPoint(x: 14.165, y: 13.25), control1: CGPoint(x: 14.5, y: 12.439), control2: CGPoint(x: 14.384, y: 12.87))
                    p.addCurve(to: CGPoint(x: 13.25, y: 14.165), control1: CGPoint(x: 13.946, y: 13.63), control2: CGPoint(x: 13.63, y: 13.946))
                    p.addCurve(to: CGPoint(x: 12, y: 14.5), control1: CGPoint(x: 12.87, y: 14.384), control2: CGPoint(x: 12.439, y: 14.5))
                    p.addCurve(to: CGPoint(x: 10.75, y: 14.165), control1: CGPoint(x: 11.561, y: 14.5), control2: CGPoint(x: 11.13, y: 14.384))
                    p.addCurve(to: CGPoint(x: 9.835, y: 13.25), control1: CGPoint(x: 10.37, y: 13.946), control2: CGPoint(x: 10.054, y: 13.63))
                    p.addCurve(to: CGPoint(x: 9.5, y: 12), control1: CGPoint(x: 9.616, y: 12.87), control2: CGPoint(x: 9.5, y: 12.439))
                    p.addCurve(to: CGPoint(x: 9.835, y: 10.75), control1: CGPoint(x: 9.5, y: 11.561), control2: CGPoint(x: 9.616, y: 11.13))
                    p.addCurve(to: CGPoint(x: 10.75, y: 9.835), control1: CGPoint(x: 10.054, y: 10.37), control2: CGPoint(x: 10.37, y: 10.054))
                    p.addCurve(to: CGPoint(x: 12, y: 9.5), control1: CGPoint(x: 11.13, y: 9.616), control2: CGPoint(x: 11.561, y: 9.5))
                    p.addCurve(to: CGPoint(x: 13.25, y: 9.835), control1: CGPoint(x: 12.439, y: 9.5), control2: CGPoint(x: 12.87, y: 9.616))
                    p.addCurve(to: CGPoint(x: 14.165, y: 10.75), control1: CGPoint(x: 13.63, y: 10.054), control2: CGPoint(x: 13.946, y: 10.37))
                    p.addCurve(to: CGPoint(x: 14.5, y: 12), control1: CGPoint(x: 14.384, y: 11.13), control2: CGPoint(x: 14.5, y: 11.561))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 1.5))
                    p.addLine(to: CGPoint(x: 12, y: 5.5))
                    p.move(to: CGPoint(x: 12, y: 18.5))
                    p.addLine(to: CGPoint(x: 12, y: 22.5))
                    p.move(to: CGPoint(x: 1.5, y: 12))
                    p.addLine(to: CGPoint(x: 5.5, y: 12))
                    p.move(to: CGPoint(x: 18.5, y: 12))
                    p.addLine(to: CGPoint(x: 22.5, y: 12))
                }, false),
            ]
        case .admin:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 6))
                    p.addLine(to: CGPoint(x: 14, y: 6))
                    p.move(to: CGPoint(x: 18, y: 6))
                    p.addLine(to: CGPoint(x: 20, y: 6))
                    p.move(to: CGPoint(x: 4, y: 12))
                    p.addLine(to: CGPoint(x: 8, y: 12))
                    p.move(to: CGPoint(x: 12, y: 12))
                    p.addLine(to: CGPoint(x: 20, y: 12))
                    p.move(to: CGPoint(x: 4, y: 18))
                    p.addLine(to: CGPoint(x: 16, y: 18))
                    p.move(to: CGPoint(x: 20, y: 18))
                    p.addLine(to: CGPoint(x: 20, y: 18))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 18, y: 6))
                    p.addCurve(to: CGPoint(x: 17.732, y: 7), control1: CGPoint(x: 18, y: 6.351), control2: CGPoint(x: 17.908, y: 6.696))
                    p.addCurve(to: CGPoint(x: 17, y: 7.732), control1: CGPoint(x: 17.557, y: 7.304), control2: CGPoint(x: 17.304, y: 7.557))
                    p.addCurve(to: CGPoint(x: 16, y: 8), control1: CGPoint(x: 16.696, y: 7.908), control2: CGPoint(x: 16.351, y: 8))
                    p.addCurve(to: CGPoint(x: 15, y: 7.732), control1: CGPoint(x: 15.649, y: 8), control2: CGPoint(x: 15.304, y: 7.908))
                    p.addCurve(to: CGPoint(x: 14.268, y: 7), control1: CGPoint(x: 14.696, y: 7.557), control2: CGPoint(x: 14.443, y: 7.304))
                    p.addCurve(to: CGPoint(x: 14, y: 6), control1: CGPoint(x: 14.092, y: 6.696), control2: CGPoint(x: 14, y: 6.351))
                    p.addCurve(to: CGPoint(x: 14.268, y: 5), control1: CGPoint(x: 14, y: 5.649), control2: CGPoint(x: 14.092, y: 5.304))
                    p.addCurve(to: CGPoint(x: 15, y: 4.268), control1: CGPoint(x: 14.443, y: 4.696), control2: CGPoint(x: 14.696, y: 4.443))
                    p.addCurve(to: CGPoint(x: 16, y: 4), control1: CGPoint(x: 15.304, y: 4.092), control2: CGPoint(x: 15.649, y: 4))
                    p.addCurve(to: CGPoint(x: 17, y: 4.268), control1: CGPoint(x: 16.351, y: 4), control2: CGPoint(x: 16.696, y: 4.092))
                    p.addCurve(to: CGPoint(x: 17.732, y: 5), control1: CGPoint(x: 17.304, y: 4.443), control2: CGPoint(x: 17.557, y: 4.696))
                    p.addCurve(to: CGPoint(x: 18, y: 6), control1: CGPoint(x: 17.908, y: 5.304), control2: CGPoint(x: 18, y: 5.649))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 12))
                    p.addCurve(to: CGPoint(x: 11.732, y: 13), control1: CGPoint(x: 12, y: 12.351), control2: CGPoint(x: 11.908, y: 12.696))
                    p.addCurve(to: CGPoint(x: 11, y: 13.732), control1: CGPoint(x: 11.557, y: 13.304), control2: CGPoint(x: 11.304, y: 13.557))
                    p.addCurve(to: CGPoint(x: 10, y: 14), control1: CGPoint(x: 10.696, y: 13.908), control2: CGPoint(x: 10.351, y: 14))
                    p.addCurve(to: CGPoint(x: 9, y: 13.732), control1: CGPoint(x: 9.649, y: 14), control2: CGPoint(x: 9.304, y: 13.908))
                    p.addCurve(to: CGPoint(x: 8.268, y: 13), control1: CGPoint(x: 8.696, y: 13.557), control2: CGPoint(x: 8.443, y: 13.304))
                    p.addCurve(to: CGPoint(x: 8, y: 12), control1: CGPoint(x: 8.092, y: 12.696), control2: CGPoint(x: 8, y: 12.351))
                    p.addCurve(to: CGPoint(x: 8.268, y: 11), control1: CGPoint(x: 8, y: 11.649), control2: CGPoint(x: 8.092, y: 11.304))
                    p.addCurve(to: CGPoint(x: 9, y: 10.268), control1: CGPoint(x: 8.443, y: 10.696), control2: CGPoint(x: 8.696, y: 10.443))
                    p.addCurve(to: CGPoint(x: 10, y: 10), control1: CGPoint(x: 9.304, y: 10.092), control2: CGPoint(x: 9.649, y: 10))
                    p.addCurve(to: CGPoint(x: 11, y: 10.268), control1: CGPoint(x: 10.351, y: 10), control2: CGPoint(x: 10.696, y: 10.092))
                    p.addCurve(to: CGPoint(x: 11.732, y: 11), control1: CGPoint(x: 11.304, y: 10.443), control2: CGPoint(x: 11.557, y: 10.696))
                    p.addCurve(to: CGPoint(x: 12, y: 12), control1: CGPoint(x: 11.908, y: 11.304), control2: CGPoint(x: 12, y: 11.649))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 20, y: 18))
                    p.addCurve(to: CGPoint(x: 19.732, y: 19), control1: CGPoint(x: 20, y: 18.351), control2: CGPoint(x: 19.908, y: 18.696))
                    p.addCurve(to: CGPoint(x: 19, y: 19.732), control1: CGPoint(x: 19.557, y: 19.304), control2: CGPoint(x: 19.304, y: 19.557))
                    p.addCurve(to: CGPoint(x: 18, y: 20), control1: CGPoint(x: 18.696, y: 19.908), control2: CGPoint(x: 18.351, y: 20))
                    p.addCurve(to: CGPoint(x: 17, y: 19.732), control1: CGPoint(x: 17.649, y: 20), control2: CGPoint(x: 17.304, y: 19.908))
                    p.addCurve(to: CGPoint(x: 16.268, y: 19), control1: CGPoint(x: 16.696, y: 19.557), control2: CGPoint(x: 16.443, y: 19.304))
                    p.addCurve(to: CGPoint(x: 16, y: 18), control1: CGPoint(x: 16.092, y: 18.696), control2: CGPoint(x: 16, y: 18.351))
                    p.addCurve(to: CGPoint(x: 16.268, y: 17), control1: CGPoint(x: 16, y: 17.649), control2: CGPoint(x: 16.092, y: 17.304))
                    p.addCurve(to: CGPoint(x: 17, y: 16.268), control1: CGPoint(x: 16.443, y: 16.696), control2: CGPoint(x: 16.696, y: 16.443))
                    p.addCurve(to: CGPoint(x: 18, y: 16), control1: CGPoint(x: 17.304, y: 16.092), control2: CGPoint(x: 17.649, y: 16))
                    p.addCurve(to: CGPoint(x: 19, y: 16.268), control1: CGPoint(x: 18.351, y: 16), control2: CGPoint(x: 18.696, y: 16.092))
                    p.addCurve(to: CGPoint(x: 19.732, y: 17), control1: CGPoint(x: 19.304, y: 16.443), control2: CGPoint(x: 19.557, y: 16.696))
                    p.addCurve(to: CGPoint(x: 20, y: 18), control1: CGPoint(x: 19.908, y: 17.304), control2: CGPoint(x: 20, y: 17.649))
                    p.closeSubpath()
                }, false),
            ]
        case .globe:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 21, y: 12))
                    p.addCurve(to: CGPoint(x: 19.794, y: 16.5), control1: CGPoint(x: 21, y: 13.58), control2: CGPoint(x: 20.584, y: 15.132))
                    p.addCurve(to: CGPoint(x: 16.5, y: 19.794), control1: CGPoint(x: 19.004, y: 17.868), control2: CGPoint(x: 17.868, y: 19.004))
                    p.addCurve(to: CGPoint(x: 12, y: 21), control1: CGPoint(x: 15.132, y: 20.584), control2: CGPoint(x: 13.58, y: 21))
                    p.addCurve(to: CGPoint(x: 7.5, y: 19.794), control1: CGPoint(x: 10.42, y: 21), control2: CGPoint(x: 8.868, y: 20.584))
                    p.addCurve(to: CGPoint(x: 4.206, y: 16.5), control1: CGPoint(x: 6.132, y: 19.004), control2: CGPoint(x: 4.996, y: 17.868))
                    p.addCurve(to: CGPoint(x: 3, y: 12), control1: CGPoint(x: 3.416, y: 15.132), control2: CGPoint(x: 3, y: 13.58))
                    p.addCurve(to: CGPoint(x: 4.206, y: 7.5), control1: CGPoint(x: 3, y: 10.42), control2: CGPoint(x: 3.416, y: 8.868))
                    p.addCurve(to: CGPoint(x: 7.5, y: 4.206), control1: CGPoint(x: 4.996, y: 6.132), control2: CGPoint(x: 6.132, y: 4.996))
                    p.addCurve(to: CGPoint(x: 12, y: 3), control1: CGPoint(x: 8.868, y: 3.416), control2: CGPoint(x: 10.42, y: 3))
                    p.addCurve(to: CGPoint(x: 16.5, y: 4.206), control1: CGPoint(x: 13.58, y: 3), control2: CGPoint(x: 15.132, y: 3.416))
                    p.addCurve(to: CGPoint(x: 19.794, y: 7.5), control1: CGPoint(x: 17.868, y: 4.996), control2: CGPoint(x: 19.004, y: 6.132))
                    p.addCurve(to: CGPoint(x: 21, y: 12), control1: CGPoint(x: 20.584, y: 8.868), control2: CGPoint(x: 21, y: 10.42))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 3, y: 12))
                    p.addLine(to: CGPoint(x: 21, y: 12))
                    p.move(to: CGPoint(x: 12, y: 3))
                    p.addCurve(to: CGPoint(x: 14.899, y: 8.771), control1: CGPoint(x: 13.403, y: 4.671), control2: CGPoint(x: 14.395, y: 6.648))
                    p.addCurve(to: CGPoint(x: 14.899, y: 15.229), control1: CGPoint(x: 15.402, y: 10.894), control2: CGPoint(x: 15.402, y: 13.106))
                    p.addCurve(to: CGPoint(x: 12, y: 21), control1: CGPoint(x: 14.395, y: 17.352), control2: CGPoint(x: 13.403, y: 19.329))
                    p.move(to: CGPoint(x: 12, y: 3))
                    p.addCurve(to: CGPoint(x: 9.101, y: 8.771), control1: CGPoint(x: 10.597, y: 4.671), control2: CGPoint(x: 9.605, y: 6.648))
                    p.addCurve(to: CGPoint(x: 9.101, y: 15.229), control1: CGPoint(x: 8.598, y: 10.894), control2: CGPoint(x: 8.598, y: 13.106))
                    p.addCurve(to: CGPoint(x: 12, y: 21), control1: CGPoint(x: 9.605, y: 17.352), control2: CGPoint(x: 10.597, y: 19.329))
                }, false),
            ]
        case .logout:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 15, y: 4))
                    p.addLine(to: CGPoint(x: 18, y: 4))
                    p.addCurve(to: CGPoint(x: 19, y: 4.268), control1: CGPoint(x: 18.351, y: 4), control2: CGPoint(x: 18.696, y: 4.092))
                    p.addCurve(to: CGPoint(x: 19.732, y: 5), control1: CGPoint(x: 19.304, y: 4.443), control2: CGPoint(x: 19.557, y: 4.696))
                    p.addCurve(to: CGPoint(x: 20, y: 6), control1: CGPoint(x: 19.908, y: 5.304), control2: CGPoint(x: 20, y: 5.649))
                    p.addLine(to: CGPoint(x: 20, y: 18))
                    p.addCurve(to: CGPoint(x: 19.732, y: 19), control1: CGPoint(x: 20, y: 18.351), control2: CGPoint(x: 19.908, y: 18.696))
                    p.addCurve(to: CGPoint(x: 19, y: 19.732), control1: CGPoint(x: 19.557, y: 19.304), control2: CGPoint(x: 19.304, y: 19.557))
                    p.addCurve(to: CGPoint(x: 18, y: 20), control1: CGPoint(x: 18.696, y: 19.908), control2: CGPoint(x: 18.351, y: 20))
                    p.addLine(to: CGPoint(x: 15, y: 20))
                    p.move(to: CGPoint(x: 10, y: 17))
                    p.addLine(to: CGPoint(x: 15, y: 12))
                    p.addLine(to: CGPoint(x: 10, y: 7))
                    p.move(to: CGPoint(x: 15, y: 12))
                    p.addLine(to: CGPoint(x: 3, y: 12))
                }, false),
            ]
        case .chevronDown:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 6, y: 9))
                    p.addLine(to: CGPoint(x: 12, y: 15))
                    p.addLine(to: CGPoint(x: 18, y: 9))
                }, false),
            ]
        case .home:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 10.5))
                    p.addLine(to: CGPoint(x: 12, y: 4))
                    p.addLine(to: CGPoint(x: 20, y: 10.5))
                    p.addLine(to: CGPoint(x: 20, y: 20))
                    p.addLine(to: CGPoint(x: 4, y: 20))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 9.5, y: 20))
                    p.addLine(to: CGPoint(x: 9.5, y: 14.5))
                    p.addLine(to: CGPoint(x: 14.5, y: 14.5))
                    p.addLine(to: CGPoint(x: 14.5, y: 20))
                }, false),
            ]
        case .grid:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 4))
                    p.addLine(to: CGPoint(x: 9, y: 4))
                    p.addCurve(to: CGPoint(x: 9.75, y: 4.201), control1: CGPoint(x: 9.263, y: 4), control2: CGPoint(x: 9.522, y: 4.069))
                    p.addCurve(to: CGPoint(x: 10.299, y: 4.75), control1: CGPoint(x: 9.978, y: 4.333), control2: CGPoint(x: 10.167, y: 4.522))
                    p.addCurve(to: CGPoint(x: 10.5, y: 5.5), control1: CGPoint(x: 10.431, y: 4.978), control2: CGPoint(x: 10.5, y: 5.237))
                    p.addLine(to: CGPoint(x: 10.5, y: 9))
                    p.addCurve(to: CGPoint(x: 10.299, y: 9.75), control1: CGPoint(x: 10.5, y: 9.263), control2: CGPoint(x: 10.431, y: 9.522))
                    p.addCurve(to: CGPoint(x: 9.75, y: 10.299), control1: CGPoint(x: 10.167, y: 9.978), control2: CGPoint(x: 9.978, y: 10.167))
                    p.addCurve(to: CGPoint(x: 9, y: 10.5), control1: CGPoint(x: 9.522, y: 10.431), control2: CGPoint(x: 9.263, y: 10.5))
                    p.addLine(to: CGPoint(x: 5.5, y: 10.5))
                    p.addCurve(to: CGPoint(x: 4.75, y: 10.299), control1: CGPoint(x: 5.237, y: 10.5), control2: CGPoint(x: 4.978, y: 10.431))
                    p.addCurve(to: CGPoint(x: 4.201, y: 9.75), control1: CGPoint(x: 4.522, y: 10.167), control2: CGPoint(x: 4.333, y: 9.978))
                    p.addCurve(to: CGPoint(x: 4, y: 9), control1: CGPoint(x: 4.069, y: 9.522), control2: CGPoint(x: 4, y: 9.263))
                    p.addLine(to: CGPoint(x: 4, y: 5.5))
                    p.addCurve(to: CGPoint(x: 4.201, y: 4.75), control1: CGPoint(x: 4, y: 5.237), control2: CGPoint(x: 4.069, y: 4.978))
                    p.addCurve(to: CGPoint(x: 4.75, y: 4.201), control1: CGPoint(x: 4.333, y: 4.522), control2: CGPoint(x: 4.522, y: 4.333))
                    p.addCurve(to: CGPoint(x: 5.5, y: 4), control1: CGPoint(x: 4.978, y: 4.069), control2: CGPoint(x: 5.237, y: 4))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 15, y: 4))
                    p.addLine(to: CGPoint(x: 18.5, y: 4))
                    p.addCurve(to: CGPoint(x: 19.25, y: 4.201), control1: CGPoint(x: 18.763, y: 4), control2: CGPoint(x: 19.022, y: 4.069))
                    p.addCurve(to: CGPoint(x: 19.799, y: 4.75), control1: CGPoint(x: 19.478, y: 4.333), control2: CGPoint(x: 19.667, y: 4.522))
                    p.addCurve(to: CGPoint(x: 20, y: 5.5), control1: CGPoint(x: 19.931, y: 4.978), control2: CGPoint(x: 20, y: 5.237))
                    p.addLine(to: CGPoint(x: 20, y: 9))
                    p.addCurve(to: CGPoint(x: 19.799, y: 9.75), control1: CGPoint(x: 20, y: 9.263), control2: CGPoint(x: 19.931, y: 9.522))
                    p.addCurve(to: CGPoint(x: 19.25, y: 10.299), control1: CGPoint(x: 19.667, y: 9.978), control2: CGPoint(x: 19.478, y: 10.167))
                    p.addCurve(to: CGPoint(x: 18.5, y: 10.5), control1: CGPoint(x: 19.022, y: 10.431), control2: CGPoint(x: 18.763, y: 10.5))
                    p.addLine(to: CGPoint(x: 15, y: 10.5))
                    p.addCurve(to: CGPoint(x: 14.25, y: 10.299), control1: CGPoint(x: 14.737, y: 10.5), control2: CGPoint(x: 14.478, y: 10.431))
                    p.addCurve(to: CGPoint(x: 13.701, y: 9.75), control1: CGPoint(x: 14.022, y: 10.167), control2: CGPoint(x: 13.833, y: 9.978))
                    p.addCurve(to: CGPoint(x: 13.5, y: 9), control1: CGPoint(x: 13.569, y: 9.522), control2: CGPoint(x: 13.5, y: 9.263))
                    p.addLine(to: CGPoint(x: 13.5, y: 5.5))
                    p.addCurve(to: CGPoint(x: 13.701, y: 4.75), control1: CGPoint(x: 13.5, y: 5.237), control2: CGPoint(x: 13.569, y: 4.978))
                    p.addCurve(to: CGPoint(x: 14.25, y: 4.201), control1: CGPoint(x: 13.833, y: 4.522), control2: CGPoint(x: 14.022, y: 4.333))
                    p.addCurve(to: CGPoint(x: 15, y: 4), control1: CGPoint(x: 14.478, y: 4.069), control2: CGPoint(x: 14.737, y: 4))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 13.5))
                    p.addLine(to: CGPoint(x: 9, y: 13.5))
                    p.addCurve(to: CGPoint(x: 9.75, y: 13.701), control1: CGPoint(x: 9.263, y: 13.5), control2: CGPoint(x: 9.522, y: 13.569))
                    p.addCurve(to: CGPoint(x: 10.299, y: 14.25), control1: CGPoint(x: 9.978, y: 13.833), control2: CGPoint(x: 10.167, y: 14.022))
                    p.addCurve(to: CGPoint(x: 10.5, y: 15), control1: CGPoint(x: 10.431, y: 14.478), control2: CGPoint(x: 10.5, y: 14.737))
                    p.addLine(to: CGPoint(x: 10.5, y: 18.5))
                    p.addCurve(to: CGPoint(x: 10.299, y: 19.25), control1: CGPoint(x: 10.5, y: 18.763), control2: CGPoint(x: 10.431, y: 19.022))
                    p.addCurve(to: CGPoint(x: 9.75, y: 19.799), control1: CGPoint(x: 10.167, y: 19.478), control2: CGPoint(x: 9.978, y: 19.667))
                    p.addCurve(to: CGPoint(x: 9, y: 20), control1: CGPoint(x: 9.522, y: 19.931), control2: CGPoint(x: 9.263, y: 20))
                    p.addLine(to: CGPoint(x: 5.5, y: 20))
                    p.addCurve(to: CGPoint(x: 4.75, y: 19.799), control1: CGPoint(x: 5.237, y: 20), control2: CGPoint(x: 4.978, y: 19.931))
                    p.addCurve(to: CGPoint(x: 4.201, y: 19.25), control1: CGPoint(x: 4.522, y: 19.667), control2: CGPoint(x: 4.333, y: 19.478))
                    p.addCurve(to: CGPoint(x: 4, y: 18.5), control1: CGPoint(x: 4.069, y: 19.022), control2: CGPoint(x: 4, y: 18.763))
                    p.addLine(to: CGPoint(x: 4, y: 15))
                    p.addCurve(to: CGPoint(x: 4.201, y: 14.25), control1: CGPoint(x: 4, y: 14.737), control2: CGPoint(x: 4.069, y: 14.478))
                    p.addCurve(to: CGPoint(x: 4.75, y: 13.701), control1: CGPoint(x: 4.333, y: 14.022), control2: CGPoint(x: 4.522, y: 13.833))
                    p.addCurve(to: CGPoint(x: 5.5, y: 13.5), control1: CGPoint(x: 4.978, y: 13.569), control2: CGPoint(x: 5.237, y: 13.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 15, y: 13.5))
                    p.addLine(to: CGPoint(x: 18.5, y: 13.5))
                    p.addCurve(to: CGPoint(x: 19.25, y: 13.701), control1: CGPoint(x: 18.763, y: 13.5), control2: CGPoint(x: 19.022, y: 13.569))
                    p.addCurve(to: CGPoint(x: 19.799, y: 14.25), control1: CGPoint(x: 19.478, y: 13.833), control2: CGPoint(x: 19.667, y: 14.022))
                    p.addCurve(to: CGPoint(x: 20, y: 15), control1: CGPoint(x: 19.931, y: 14.478), control2: CGPoint(x: 20, y: 14.737))
                    p.addLine(to: CGPoint(x: 20, y: 18.5))
                    p.addCurve(to: CGPoint(x: 19.799, y: 19.25), control1: CGPoint(x: 20, y: 18.763), control2: CGPoint(x: 19.931, y: 19.022))
                    p.addCurve(to: CGPoint(x: 19.25, y: 19.799), control1: CGPoint(x: 19.667, y: 19.478), control2: CGPoint(x: 19.478, y: 19.667))
                    p.addCurve(to: CGPoint(x: 18.5, y: 20), control1: CGPoint(x: 19.022, y: 19.931), control2: CGPoint(x: 18.763, y: 20))
                    p.addLine(to: CGPoint(x: 15, y: 20))
                    p.addCurve(to: CGPoint(x: 14.25, y: 19.799), control1: CGPoint(x: 14.737, y: 20), control2: CGPoint(x: 14.478, y: 19.931))
                    p.addCurve(to: CGPoint(x: 13.701, y: 19.25), control1: CGPoint(x: 14.022, y: 19.667), control2: CGPoint(x: 13.833, y: 19.478))
                    p.addCurve(to: CGPoint(x: 13.5, y: 18.5), control1: CGPoint(x: 13.569, y: 19.022), control2: CGPoint(x: 13.5, y: 18.763))
                    p.addLine(to: CGPoint(x: 13.5, y: 15))
                    p.addCurve(to: CGPoint(x: 13.701, y: 14.25), control1: CGPoint(x: 13.5, y: 14.737), control2: CGPoint(x: 13.569, y: 14.478))
                    p.addCurve(to: CGPoint(x: 14.25, y: 13.701), control1: CGPoint(x: 13.833, y: 14.022), control2: CGPoint(x: 14.022, y: 13.833))
                    p.addCurve(to: CGPoint(x: 15, y: 13.5), control1: CGPoint(x: 14.478, y: 13.569), control2: CGPoint(x: 14.737, y: 13.5))
                    p.closeSubpath()
                }, false),
            ]
        case .pin:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 21))
                    p.addCurve(to: CGPoint(x: 5.5, y: 10), control1: CGPoint(x: 12, y: 21), control2: CGPoint(x: 5.5, y: 15.2))
                    p.addCurve(to: CGPoint(x: 6.741, y: 6.179), control1: CGPoint(x: 5.5, y: 8.628), control2: CGPoint(x: 5.935, y: 7.29))
                    p.addCurve(to: CGPoint(x: 9.991, y: 3.818), control1: CGPoint(x: 7.548, y: 5.069), control2: CGPoint(x: 8.686, y: 4.242))
                    p.addCurve(to: CGPoint(x: 14.009, y: 3.818), control1: CGPoint(x: 11.297, y: 3.394), control2: CGPoint(x: 12.703, y: 3.394))
                    p.addCurve(to: CGPoint(x: 17.259, y: 6.179), control1: CGPoint(x: 15.314, y: 4.242), control2: CGPoint(x: 16.452, y: 5.069))
                    p.addCurve(to: CGPoint(x: 18.5, y: 10), control1: CGPoint(x: 18.065, y: 7.29), control2: CGPoint(x: 18.5, y: 8.628))
                    p.addCurve(to: CGPoint(x: 12, y: 21), control1: CGPoint(x: 18.5, y: 15.2), control2: CGPoint(x: 12, y: 21))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 14.4, y: 10))
                    p.addCurve(to: CGPoint(x: 14.078, y: 11.2), control1: CGPoint(x: 14.4, y: 10.421), control2: CGPoint(x: 14.289, y: 10.835))
                    p.addCurve(to: CGPoint(x: 13.2, y: 12.078), control1: CGPoint(x: 13.868, y: 11.565), control2: CGPoint(x: 13.565, y: 11.868))
                    p.addCurve(to: CGPoint(x: 12, y: 12.4), control1: CGPoint(x: 12.835, y: 12.289), control2: CGPoint(x: 12.421, y: 12.4))
                    p.addCurve(to: CGPoint(x: 10.8, y: 12.078), control1: CGPoint(x: 11.579, y: 12.4), control2: CGPoint(x: 11.165, y: 12.289))
                    p.addCurve(to: CGPoint(x: 9.922, y: 11.2), control1: CGPoint(x: 10.435, y: 11.868), control2: CGPoint(x: 10.132, y: 11.565))
                    p.addCurve(to: CGPoint(x: 9.6, y: 10), control1: CGPoint(x: 9.711, y: 10.835), control2: CGPoint(x: 9.6, y: 10.421))
                    p.addCurve(to: CGPoint(x: 9.922, y: 8.8), control1: CGPoint(x: 9.6, y: 9.579), control2: CGPoint(x: 9.711, y: 9.165))
                    p.addCurve(to: CGPoint(x: 10.8, y: 7.922), control1: CGPoint(x: 10.132, y: 8.435), control2: CGPoint(x: 10.435, y: 8.132))
                    p.addCurve(to: CGPoint(x: 12, y: 7.6), control1: CGPoint(x: 11.165, y: 7.711), control2: CGPoint(x: 11.579, y: 7.6))
                    p.addCurve(to: CGPoint(x: 13.2, y: 7.922), control1: CGPoint(x: 12.421, y: 7.6), control2: CGPoint(x: 12.835, y: 7.711))
                    p.addCurve(to: CGPoint(x: 14.078, y: 8.8), control1: CGPoint(x: 13.565, y: 8.132), control2: CGPoint(x: 13.868, y: 8.435))
                    p.addCurve(to: CGPoint(x: 14.4, y: 10), control1: CGPoint(x: 14.289, y: 9.165), control2: CGPoint(x: 14.4, y: 9.579))
                    p.closeSubpath()
                }, false),
            ]
        case .user:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 15.6, y: 8))
                    p.addCurve(to: CGPoint(x: 15.118, y: 9.8), control1: CGPoint(x: 15.6, y: 8.632), control2: CGPoint(x: 15.434, y: 9.253))
                    p.addCurve(to: CGPoint(x: 13.8, y: 11.118), control1: CGPoint(x: 14.802, y: 10.347), control2: CGPoint(x: 14.347, y: 10.802))
                    p.addCurve(to: CGPoint(x: 12, y: 11.6), control1: CGPoint(x: 13.253, y: 11.434), control2: CGPoint(x: 12.632, y: 11.6))
                    p.addCurve(to: CGPoint(x: 10.2, y: 11.118), control1: CGPoint(x: 11.368, y: 11.6), control2: CGPoint(x: 10.747, y: 11.434))
                    p.addCurve(to: CGPoint(x: 8.882, y: 9.8), control1: CGPoint(x: 9.653, y: 10.802), control2: CGPoint(x: 9.198, y: 10.347))
                    p.addCurve(to: CGPoint(x: 8.4, y: 8), control1: CGPoint(x: 8.566, y: 9.253), control2: CGPoint(x: 8.4, y: 8.632))
                    p.addCurve(to: CGPoint(x: 8.882, y: 6.2), control1: CGPoint(x: 8.4, y: 7.368), control2: CGPoint(x: 8.566, y: 6.747))
                    p.addCurve(to: CGPoint(x: 10.2, y: 4.882), control1: CGPoint(x: 9.198, y: 5.653), control2: CGPoint(x: 9.653, y: 5.198))
                    p.addCurve(to: CGPoint(x: 12, y: 4.4), control1: CGPoint(x: 10.747, y: 4.566), control2: CGPoint(x: 11.368, y: 4.4))
                    p.addCurve(to: CGPoint(x: 13.8, y: 4.882), control1: CGPoint(x: 12.632, y: 4.4), control2: CGPoint(x: 13.253, y: 4.566))
                    p.addCurve(to: CGPoint(x: 15.118, y: 6.2), control1: CGPoint(x: 14.347, y: 5.198), control2: CGPoint(x: 14.802, y: 5.653))
                    p.addCurve(to: CGPoint(x: 15.6, y: 8), control1: CGPoint(x: 15.434, y: 6.747), control2: CGPoint(x: 15.6, y: 7.368))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 20))
                    p.addCurve(to: CGPoint(x: 12, y: 13), control1: CGPoint(x: 5, y: 16.1), control2: CGPoint(x: 8.1, y: 13))
                    p.addCurve(to: CGPoint(x: 19, y: 20), control1: CGPoint(x: 15.9, y: 13), control2: CGPoint(x: 19, y: 16.1))
                }, false),
            ]
        case .back:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 19, y: 12))
                    p.addLine(to: CGPoint(x: 5, y: 12))
                    p.move(to: CGPoint(x: 11, y: 6))
                    p.addLine(to: CGPoint(x: 5, y: 12))
                    p.addLine(to: CGPoint(x: 11, y: 18))
                }, false),
            ]
        case .chevronRight:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 9, y: 6))
                    p.addLine(to: CGPoint(x: 15, y: 12))
                    p.addLine(to: CGPoint(x: 9, y: 18))
                }, false),
            ]
        case .close:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 6, y: 6))
                    p.addLine(to: CGPoint(x: 18, y: 18))
                    p.move(to: CGPoint(x: 18, y: 6))
                    p.addLine(to: CGPoint(x: 6, y: 18))
                }, false),
            ]
        case .folder:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 3.5, y: 7))
                    p.addCurve(to: CGPoint(x: 3.701, y: 6.25), control1: CGPoint(x: 3.5, y: 6.737), control2: CGPoint(x: 3.569, y: 6.478))
                    p.addCurve(to: CGPoint(x: 4.25, y: 5.701), control1: CGPoint(x: 3.833, y: 6.022), control2: CGPoint(x: 4.022, y: 5.833))
                    p.addCurve(to: CGPoint(x: 5, y: 5.5), control1: CGPoint(x: 4.478, y: 5.569), control2: CGPoint(x: 4.737, y: 5.5))
                    p.addLine(to: CGPoint(x: 9, y: 5.5))
                    p.addLine(to: CGPoint(x: 11, y: 7.5))
                    p.addLine(to: CGPoint(x: 19, y: 7.5))
                    p.addCurve(to: CGPoint(x: 19.75, y: 7.701), control1: CGPoint(x: 19.263, y: 7.5), control2: CGPoint(x: 19.522, y: 7.569))
                    p.addCurve(to: CGPoint(x: 20.299, y: 8.25), control1: CGPoint(x: 19.978, y: 7.833), control2: CGPoint(x: 20.167, y: 8.022))
                    p.addCurve(to: CGPoint(x: 20.5, y: 9), control1: CGPoint(x: 20.431, y: 8.478), control2: CGPoint(x: 20.5, y: 8.737))
                    p.addLine(to: CGPoint(x: 20.5, y: 17.5))
                    p.addCurve(to: CGPoint(x: 20.299, y: 18.25), control1: CGPoint(x: 20.5, y: 17.763), control2: CGPoint(x: 20.431, y: 18.022))
                    p.addCurve(to: CGPoint(x: 19.75, y: 18.799), control1: CGPoint(x: 20.167, y: 18.478), control2: CGPoint(x: 19.978, y: 18.667))
                    p.addCurve(to: CGPoint(x: 19, y: 19), control1: CGPoint(x: 19.522, y: 18.931), control2: CGPoint(x: 19.263, y: 19))
                    p.addLine(to: CGPoint(x: 5, y: 19))
                    p.addCurve(to: CGPoint(x: 4.25, y: 18.799), control1: CGPoint(x: 4.737, y: 19), control2: CGPoint(x: 4.478, y: 18.931))
                    p.addCurve(to: CGPoint(x: 3.701, y: 18.25), control1: CGPoint(x: 4.022, y: 18.667), control2: CGPoint(x: 3.833, y: 18.478))
                    p.addCurve(to: CGPoint(x: 3.5, y: 17.5), control1: CGPoint(x: 3.569, y: 18.022), control2: CGPoint(x: 3.5, y: 17.763))
                    p.closeSubpath()
                }, false),
            ]
        case .info:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 21, y: 12))
                    p.addCurve(to: CGPoint(x: 19.794, y: 16.5), control1: CGPoint(x: 21, y: 13.58), control2: CGPoint(x: 20.584, y: 15.132))
                    p.addCurve(to: CGPoint(x: 16.5, y: 19.794), control1: CGPoint(x: 19.004, y: 17.868), control2: CGPoint(x: 17.868, y: 19.004))
                    p.addCurve(to: CGPoint(x: 12, y: 21), control1: CGPoint(x: 15.132, y: 20.584), control2: CGPoint(x: 13.58, y: 21))
                    p.addCurve(to: CGPoint(x: 7.5, y: 19.794), control1: CGPoint(x: 10.42, y: 21), control2: CGPoint(x: 8.868, y: 20.584))
                    p.addCurve(to: CGPoint(x: 4.206, y: 16.5), control1: CGPoint(x: 6.132, y: 19.004), control2: CGPoint(x: 4.996, y: 17.868))
                    p.addCurve(to: CGPoint(x: 3, y: 12), control1: CGPoint(x: 3.416, y: 15.132), control2: CGPoint(x: 3, y: 13.58))
                    p.addCurve(to: CGPoint(x: 4.206, y: 7.5), control1: CGPoint(x: 3, y: 10.42), control2: CGPoint(x: 3.416, y: 8.868))
                    p.addCurve(to: CGPoint(x: 7.5, y: 4.206), control1: CGPoint(x: 4.996, y: 6.132), control2: CGPoint(x: 6.132, y: 4.996))
                    p.addCurve(to: CGPoint(x: 12, y: 3), control1: CGPoint(x: 8.868, y: 3.416), control2: CGPoint(x: 10.42, y: 3))
                    p.addCurve(to: CGPoint(x: 16.5, y: 4.206), control1: CGPoint(x: 13.58, y: 3), control2: CGPoint(x: 15.132, y: 3.416))
                    p.addCurve(to: CGPoint(x: 19.794, y: 7.5), control1: CGPoint(x: 17.868, y: 4.996), control2: CGPoint(x: 19.004, y: 6.132))
                    p.addCurve(to: CGPoint(x: 21, y: 12), control1: CGPoint(x: 20.584, y: 8.868), control2: CGPoint(x: 21, y: 10.42))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 11))
                    p.addLine(to: CGPoint(x: 12, y: 16.5))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 13.1, y: 7.8))
                    p.addCurve(to: CGPoint(x: 12.953, y: 8.35), control1: CGPoint(x: 13.1, y: 7.993), control2: CGPoint(x: 13.049, y: 8.183))
                    p.addCurve(to: CGPoint(x: 12.55, y: 8.753), control1: CGPoint(x: 12.856, y: 8.517), control2: CGPoint(x: 12.717, y: 8.656))
                    p.addCurve(to: CGPoint(x: 12, y: 8.9), control1: CGPoint(x: 12.383, y: 8.849), control2: CGPoint(x: 12.193, y: 8.9))
                    p.addCurve(to: CGPoint(x: 11.45, y: 8.753), control1: CGPoint(x: 11.807, y: 8.9), control2: CGPoint(x: 11.617, y: 8.849))
                    p.addCurve(to: CGPoint(x: 11.047, y: 8.35), control1: CGPoint(x: 11.283, y: 8.656), control2: CGPoint(x: 11.144, y: 8.517))
                    p.addCurve(to: CGPoint(x: 10.9, y: 7.8), control1: CGPoint(x: 10.951, y: 8.183), control2: CGPoint(x: 10.9, y: 7.993))
                    p.addCurve(to: CGPoint(x: 11.047, y: 7.25), control1: CGPoint(x: 10.9, y: 7.607), control2: CGPoint(x: 10.951, y: 7.417))
                    p.addCurve(to: CGPoint(x: 11.45, y: 6.847), control1: CGPoint(x: 11.144, y: 7.083), control2: CGPoint(x: 11.283, y: 6.944))
                    p.addCurve(to: CGPoint(x: 12, y: 6.7), control1: CGPoint(x: 11.617, y: 6.751), control2: CGPoint(x: 11.807, y: 6.7))
                    p.addCurve(to: CGPoint(x: 12.55, y: 6.847), control1: CGPoint(x: 12.193, y: 6.7), control2: CGPoint(x: 12.383, y: 6.751))
                    p.addCurve(to: CGPoint(x: 12.953, y: 7.25), control1: CGPoint(x: 12.717, y: 6.944), control2: CGPoint(x: 12.856, y: 7.083))
                    p.addCurve(to: CGPoint(x: 13.1, y: 7.8), control1: CGPoint(x: 13.049, y: 7.417), control2: CGPoint(x: 13.1, y: 7.607))
                    p.closeSubpath()
                }, true),
            ]
        case .external:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 14, y: 4))
                    p.addLine(to: CGPoint(x: 20, y: 4))
                    p.addLine(to: CGPoint(x: 20, y: 10))
                    p.move(to: CGPoint(x: 20, y: 4))
                    p.addLine(to: CGPoint(x: 11, y: 13))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 18, y: 14))
                    p.addLine(to: CGPoint(x: 18, y: 19))
                    p.addCurve(to: CGPoint(x: 17.866, y: 19.5), control1: CGPoint(x: 18, y: 19.176), control2: CGPoint(x: 17.954, y: 19.348))
                    p.addCurve(to: CGPoint(x: 17.5, y: 19.866), control1: CGPoint(x: 17.778, y: 19.652), control2: CGPoint(x: 17.652, y: 19.778))
                    p.addCurve(to: CGPoint(x: 17, y: 20), control1: CGPoint(x: 17.348, y: 19.954), control2: CGPoint(x: 17.176, y: 20))
                    p.addLine(to: CGPoint(x: 5, y: 20))
                    p.addCurve(to: CGPoint(x: 4.5, y: 19.866), control1: CGPoint(x: 4.824, y: 20), control2: CGPoint(x: 4.652, y: 19.954))
                    p.addCurve(to: CGPoint(x: 4.134, y: 19.5), control1: CGPoint(x: 4.348, y: 19.778), control2: CGPoint(x: 4.222, y: 19.652))
                    p.addCurve(to: CGPoint(x: 4, y: 19), control1: CGPoint(x: 4.046, y: 19.348), control2: CGPoint(x: 4, y: 19.176))
                    p.addLine(to: CGPoint(x: 4, y: 7))
                    p.addCurve(to: CGPoint(x: 4.134, y: 6.5), control1: CGPoint(x: 4, y: 6.824), control2: CGPoint(x: 4.046, y: 6.652))
                    p.addCurve(to: CGPoint(x: 4.5, y: 6.134), control1: CGPoint(x: 4.222, y: 6.348), control2: CGPoint(x: 4.348, y: 6.222))
                    p.addCurve(to: CGPoint(x: 5, y: 6), control1: CGPoint(x: 4.652, y: 6.046), control2: CGPoint(x: 4.824, y: 6))
                    p.addLine(to: CGPoint(x: 10, y: 6))
                }, false),
            ]
        case .paperclip:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 20, y: 11.5))
                    p.addLine(to: CGPoint(x: 11.8, y: 19.7))
                    p.addCurve(to: CGPoint(x: 9.035, y: 21.109), control1: CGPoint(x: 11.05, y: 20.45), control2: CGPoint(x: 10.082, y: 20.943))
                    p.addCurve(to: CGPoint(x: 5.971, y: 20.623), control1: CGPoint(x: 7.988, y: 21.274), control2: CGPoint(x: 6.915, y: 21.105))
                    p.addCurve(to: CGPoint(x: 3.777, y: 18.429), control1: CGPoint(x: 5.026, y: 20.142), control2: CGPoint(x: 4.258, y: 19.374))
                    p.addCurve(to: CGPoint(x: 3.291, y: 15.365), control1: CGPoint(x: 3.295, y: 17.485), control2: CGPoint(x: 3.126, y: 16.412))
                    p.addCurve(to: CGPoint(x: 4.7, y: 12.6), control1: CGPoint(x: 3.457, y: 14.318), control2: CGPoint(x: 3.95, y: 13.35))
                    p.addLine(to: CGPoint(x: 13.2, y: 4.1))
                    p.addCurve(to: CGPoint(x: 15.03, y: 3.168), control1: CGPoint(x: 13.696, y: 3.604), control2: CGPoint(x: 14.337, y: 3.277))
                    p.addCurve(to: CGPoint(x: 17.059, y: 3.489), control1: CGPoint(x: 15.723, y: 3.058), control2: CGPoint(x: 16.434, y: 3.17))
                    p.addCurve(to: CGPoint(x: 18.511, y: 4.941), control1: CGPoint(x: 17.684, y: 3.807), control2: CGPoint(x: 18.193, y: 4.316))
                    p.addCurve(to: CGPoint(x: 18.832, y: 6.97), control1: CGPoint(x: 18.83, y: 5.566), control2: CGPoint(x: 18.942, y: 6.277))
                    p.addCurve(to: CGPoint(x: 17.9, y: 8.8), control1: CGPoint(x: 18.723, y: 7.663), control2: CGPoint(x: 18.396, y: 8.304))
                    p.addLine(to: CGPoint(x: 9.4, y: 17.3))
                    p.addCurve(to: CGPoint(x: 8.477, y: 17.717), control1: CGPoint(x: 9.142, y: 17.529), control2: CGPoint(x: 8.82, y: 17.675))
                    p.addCurve(to: CGPoint(x: 7.481, y: 17.535), control1: CGPoint(x: 8.134, y: 17.759), control2: CGPoint(x: 7.787, y: 17.695))
                    p.addCurve(to: CGPoint(x: 6.765, y: 16.819), control1: CGPoint(x: 7.175, y: 17.374), control2: CGPoint(x: 6.926, y: 17.125))
                    p.addCurve(to: CGPoint(x: 6.583, y: 15.823), control1: CGPoint(x: 6.605, y: 16.513), control2: CGPoint(x: 6.541, y: 16.166))
                    p.addCurve(to: CGPoint(x: 7, y: 14.9), control1: CGPoint(x: 6.625, y: 15.48), control2: CGPoint(x: 6.771, y: 15.158))
                    p.addLine(to: CGPoint(x: 14.8, y: 7.1))
                }, false),
            ]
        case .camera:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 8))
                    p.addCurve(to: CGPoint(x: 4.201, y: 7.25), control1: CGPoint(x: 4, y: 7.737), control2: CGPoint(x: 4.069, y: 7.478))
                    p.addCurve(to: CGPoint(x: 4.75, y: 6.701), control1: CGPoint(x: 4.333, y: 7.022), control2: CGPoint(x: 4.522, y: 6.833))
                    p.addCurve(to: CGPoint(x: 5.5, y: 6.5), control1: CGPoint(x: 4.978, y: 6.569), control2: CGPoint(x: 5.237, y: 6.5))
                    p.addLine(to: CGPoint(x: 8.2, y: 6.5))
                    p.addLine(to: CGPoint(x: 9.8, y: 4.5))
                    p.addLine(to: CGPoint(x: 14.2, y: 4.5))
                    p.addLine(to: CGPoint(x: 15.8, y: 6.5))
                    p.addLine(to: CGPoint(x: 18.5, y: 6.5))
                    p.addCurve(to: CGPoint(x: 19.25, y: 6.701), control1: CGPoint(x: 18.763, y: 6.5), control2: CGPoint(x: 19.022, y: 6.569))
                    p.addCurve(to: CGPoint(x: 19.799, y: 7.25), control1: CGPoint(x: 19.478, y: 6.833), control2: CGPoint(x: 19.667, y: 7.022))
                    p.addCurve(to: CGPoint(x: 20, y: 8), control1: CGPoint(x: 19.931, y: 7.478), control2: CGPoint(x: 20, y: 7.737))
                    p.addLine(to: CGPoint(x: 20, y: 18))
                    p.addCurve(to: CGPoint(x: 19.799, y: 18.75), control1: CGPoint(x: 20, y: 18.263), control2: CGPoint(x: 19.931, y: 18.522))
                    p.addCurve(to: CGPoint(x: 19.25, y: 19.299), control1: CGPoint(x: 19.667, y: 18.978), control2: CGPoint(x: 19.478, y: 19.167))
                    p.addCurve(to: CGPoint(x: 18.5, y: 19.5), control1: CGPoint(x: 19.022, y: 19.431), control2: CGPoint(x: 18.763, y: 19.5))
                    p.addLine(to: CGPoint(x: 5.5, y: 19.5))
                    p.addCurve(to: CGPoint(x: 4.75, y: 19.299), control1: CGPoint(x: 5.237, y: 19.5), control2: CGPoint(x: 4.978, y: 19.431))
                    p.addCurve(to: CGPoint(x: 4.201, y: 18.75), control1: CGPoint(x: 4.522, y: 19.167), control2: CGPoint(x: 4.333, y: 18.978))
                    p.addCurve(to: CGPoint(x: 4, y: 18), control1: CGPoint(x: 4.069, y: 18.522), control2: CGPoint(x: 4, y: 18.263))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 15.6, y: 12.8))
                    p.addCurve(to: CGPoint(x: 15.118, y: 14.6), control1: CGPoint(x: 15.6, y: 13.432), control2: CGPoint(x: 15.434, y: 14.053))
                    p.addCurve(to: CGPoint(x: 13.8, y: 15.918), control1: CGPoint(x: 14.802, y: 15.147), control2: CGPoint(x: 14.347, y: 15.602))
                    p.addCurve(to: CGPoint(x: 12, y: 16.4), control1: CGPoint(x: 13.253, y: 16.234), control2: CGPoint(x: 12.632, y: 16.4))
                    p.addCurve(to: CGPoint(x: 10.2, y: 15.918), control1: CGPoint(x: 11.368, y: 16.4), control2: CGPoint(x: 10.747, y: 16.234))
                    p.addCurve(to: CGPoint(x: 8.882, y: 14.6), control1: CGPoint(x: 9.653, y: 15.602), control2: CGPoint(x: 9.198, y: 15.147))
                    p.addCurve(to: CGPoint(x: 8.4, y: 12.8), control1: CGPoint(x: 8.566, y: 14.053), control2: CGPoint(x: 8.4, y: 13.432))
                    p.addCurve(to: CGPoint(x: 8.882, y: 11), control1: CGPoint(x: 8.4, y: 12.168), control2: CGPoint(x: 8.566, y: 11.547))
                    p.addCurve(to: CGPoint(x: 10.2, y: 9.682), control1: CGPoint(x: 9.198, y: 10.453), control2: CGPoint(x: 9.653, y: 9.998))
                    p.addCurve(to: CGPoint(x: 12, y: 9.2), control1: CGPoint(x: 10.747, y: 9.366), control2: CGPoint(x: 11.368, y: 9.2))
                    p.addCurve(to: CGPoint(x: 13.8, y: 9.682), control1: CGPoint(x: 12.632, y: 9.2), control2: CGPoint(x: 13.253, y: 9.366))
                    p.addCurve(to: CGPoint(x: 15.118, y: 11), control1: CGPoint(x: 14.347, y: 9.998), control2: CGPoint(x: 14.802, y: 10.453))
                    p.addCurve(to: CGPoint(x: 15.6, y: 12.8), control1: CGPoint(x: 15.434, y: 11.547), control2: CGPoint(x: 15.6, y: 12.168))
                    p.closeSubpath()
                }, false),
            ]
        case .check:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 12.5))
                    p.addLine(to: CGPoint(x: 9.5, y: 17))
                    p.addLine(to: CGPoint(x: 19, y: 7.5))
                }, false),
            ]
        case .save:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5, y: 4))
                    p.addLine(to: CGPoint(x: 16, y: 4))
                    p.addLine(to: CGPoint(x: 19, y: 7))
                    p.addLine(to: CGPoint(x: 19, y: 19))
                    p.addCurve(to: CGPoint(x: 18.866, y: 19.5), control1: CGPoint(x: 19, y: 19.176), control2: CGPoint(x: 18.954, y: 19.348))
                    p.addCurve(to: CGPoint(x: 18.5, y: 19.866), control1: CGPoint(x: 18.778, y: 19.652), control2: CGPoint(x: 18.652, y: 19.778))
                    p.addCurve(to: CGPoint(x: 18, y: 20), control1: CGPoint(x: 18.348, y: 19.954), control2: CGPoint(x: 18.176, y: 20))
                    p.addLine(to: CGPoint(x: 6, y: 20))
                    p.addCurve(to: CGPoint(x: 5.5, y: 19.866), control1: CGPoint(x: 5.824, y: 20), control2: CGPoint(x: 5.652, y: 19.954))
                    p.addCurve(to: CGPoint(x: 5.134, y: 19.5), control1: CGPoint(x: 5.348, y: 19.778), control2: CGPoint(x: 5.222, y: 19.652))
                    p.addCurve(to: CGPoint(x: 5, y: 19), control1: CGPoint(x: 5.046, y: 19.348), control2: CGPoint(x: 5, y: 19.176))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 8, y: 4))
                    p.addLine(to: CGPoint(x: 8, y: 9))
                    p.addLine(to: CGPoint(x: 15, y: 9))
                    p.addLine(to: CGPoint(x: 15, y: 4))
                    p.move(to: CGPoint(x: 8, y: 20))
                    p.addLine(to: CGPoint(x: 8, y: 14))
                    p.addLine(to: CGPoint(x: 16, y: 14))
                    p.addLine(to: CGPoint(x: 16, y: 20))
                }, false),
            ]
        case .download:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 4))
                    p.addLine(to: CGPoint(x: 12, y: 15))
                    p.move(to: CGPoint(x: 7, y: 10.5))
                    p.addLine(to: CGPoint(x: 12, y: 15.5))
                    p.addLine(to: CGPoint(x: 17, y: 10.5))
                    p.move(to: CGPoint(x: 5, y: 20))
                    p.addLine(to: CGPoint(x: 19, y: 20))
                }, false),
            ]
        case .trash:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4.5, y: 7))
                    p.addLine(to: CGPoint(x: 19.5, y: 7))
                    p.move(to: CGPoint(x: 9.5, y: 7))
                    p.addLine(to: CGPoint(x: 9.5, y: 4.5))
                    p.addLine(to: CGPoint(x: 14.5, y: 4.5))
                    p.addLine(to: CGPoint(x: 14.5, y: 7))
                    p.move(to: CGPoint(x: 6.5, y: 7))
                    p.addLine(to: CGPoint(x: 7.5, y: 20))
                    p.addLine(to: CGPoint(x: 16.5, y: 20))
                    p.addLine(to: CGPoint(x: 17.5, y: 7))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 10, y: 11))
                    p.addLine(to: CGPoint(x: 10, y: 16.5))
                    p.move(to: CGPoint(x: 14, y: 11))
                    p.addLine(to: CGPoint(x: 14, y: 16.5))
                }, false),
            ]
        case .refresh:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 19.5, y: 12))
                    p.addCurve(to: CGPoint(x: 18.147, y: 16.303), control1: CGPoint(x: 19.501, y: 13.539), control2: CGPoint(x: 19.029, y: 15.042))
                    p.addCurve(to: CGPoint(x: 14.571, y: 19.052), control1: CGPoint(x: 17.266, y: 17.565), control2: CGPoint(x: 16.017, y: 18.525))
                    p.addCurve(to: CGPoint(x: 10.065, y: 19.253), control1: CGPoint(x: 13.125, y: 19.58), control2: CGPoint(x: 11.551, y: 19.65))
                    p.addCurve(to: CGPoint(x: 6.258, y: 16.832), control1: CGPoint(x: 8.578, y: 18.855), control2: CGPoint(x: 7.249, y: 18.01))
                    p.addCurve(to: CGPoint(x: 4.529, y: 12.666), control1: CGPoint(x: 5.268, y: 15.654), control2: CGPoint(x: 4.664, y: 14.199))
                    p.addCurve(to: CGPoint(x: 5.502, y: 8.261), control1: CGPoint(x: 4.394, y: 11.133), control2: CGPoint(x: 4.734, y: 9.595))
                    p.addCurve(to: CGPoint(x: 8.826, y: 5.211), control1: CGPoint(x: 6.271, y: 6.928), control2: CGPoint(x: 7.431, y: 5.863))
                    p.addCurve(to: CGPoint(x: 13.298, y: 4.62), control1: CGPoint(x: 10.22, y: 4.56), control2: CGPoint(x: 11.782, y: 4.353))
                    p.addCurve(to: CGPoint(x: 17.3, y: 6.7), control1: CGPoint(x: 14.813, y: 4.886), control2: CGPoint(x: 16.211, y: 5.612))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 19.5, y: 4.5))
                    p.addLine(to: CGPoint(x: 19.5, y: 9))
                    p.addLine(to: CGPoint(x: 15, y: 9))
                }, false),
            ]
        case .calendar:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 6, y: 5.5))
                    p.addLine(to: CGPoint(x: 18, y: 5.5))
                    p.addCurve(to: CGPoint(x: 19, y: 5.768), control1: CGPoint(x: 18.351, y: 5.5), control2: CGPoint(x: 18.696, y: 5.592))
                    p.addCurve(to: CGPoint(x: 19.732, y: 6.5), control1: CGPoint(x: 19.304, y: 5.943), control2: CGPoint(x: 19.557, y: 6.196))
                    p.addCurve(to: CGPoint(x: 20, y: 7.5), control1: CGPoint(x: 19.908, y: 6.804), control2: CGPoint(x: 20, y: 7.149))
                    p.addLine(to: CGPoint(x: 20, y: 18))
                    p.addCurve(to: CGPoint(x: 19.732, y: 19), control1: CGPoint(x: 20, y: 18.351), control2: CGPoint(x: 19.908, y: 18.696))
                    p.addCurve(to: CGPoint(x: 19, y: 19.732), control1: CGPoint(x: 19.557, y: 19.304), control2: CGPoint(x: 19.304, y: 19.557))
                    p.addCurve(to: CGPoint(x: 18, y: 20), control1: CGPoint(x: 18.696, y: 19.908), control2: CGPoint(x: 18.351, y: 20))
                    p.addLine(to: CGPoint(x: 6, y: 20))
                    p.addCurve(to: CGPoint(x: 5, y: 19.732), control1: CGPoint(x: 5.649, y: 20), control2: CGPoint(x: 5.304, y: 19.908))
                    p.addCurve(to: CGPoint(x: 4.268, y: 19), control1: CGPoint(x: 4.696, y: 19.557), control2: CGPoint(x: 4.443, y: 19.304))
                    p.addCurve(to: CGPoint(x: 4, y: 18), control1: CGPoint(x: 4.092, y: 18.696), control2: CGPoint(x: 4, y: 18.351))
                    p.addLine(to: CGPoint(x: 4, y: 7.5))
                    p.addCurve(to: CGPoint(x: 4.268, y: 6.5), control1: CGPoint(x: 4, y: 7.149), control2: CGPoint(x: 4.092, y: 6.804))
                    p.addCurve(to: CGPoint(x: 5, y: 5.768), control1: CGPoint(x: 4.443, y: 6.196), control2: CGPoint(x: 4.696, y: 5.943))
                    p.addCurve(to: CGPoint(x: 6, y: 5.5), control1: CGPoint(x: 5.304, y: 5.592), control2: CGPoint(x: 5.649, y: 5.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 10))
                    p.addLine(to: CGPoint(x: 20, y: 10))
                    p.move(to: CGPoint(x: 8.5, y: 3.5))
                    p.addLine(to: CGPoint(x: 8.5, y: 7.5))
                    p.move(to: CGPoint(x: 15.5, y: 3.5))
                    p.addLine(to: CGPoint(x: 15.5, y: 7.5))
                }, false),
            ]
        case .send:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 4, y: 12))
                    p.addLine(to: CGPoint(x: 20, y: 4))
                    p.addLine(to: CGPoint(x: 14, y: 20))
                    p.addLine(to: CGPoint(x: 11.5, y: 13.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 11.5, y: 13.5))
                    p.addLine(to: CGPoint(x: 20, y: 4))
                }, false),
            ]
        case .pen:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 15.5, y: 4.5))
                    p.addLine(to: CGPoint(x: 19.5, y: 8.5))
                    p.addLine(to: CGPoint(x: 9, y: 19))
                    p.addLine(to: CGPoint(x: 5, y: 19))
                    p.addLine(to: CGPoint(x: 5, y: 15))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 13, y: 7))
                    p.addLine(to: CGPoint(x: 17, y: 11))
                }, false),
            ]
        case .sos:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 3.5))
                    p.addLine(to: CGPoint(x: 21, y: 19.5))
                    p.addLine(to: CGPoint(x: 3, y: 19.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 12, y: 10))
                    p.addLine(to: CGPoint(x: 12, y: 14.5))
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 13, y: 17))
                    p.addCurve(to: CGPoint(x: 12.866, y: 17.5), control1: CGPoint(x: 13, y: 17.176), control2: CGPoint(x: 12.954, y: 17.348))
                    p.addCurve(to: CGPoint(x: 12.5, y: 17.866), control1: CGPoint(x: 12.778, y: 17.652), control2: CGPoint(x: 12.652, y: 17.778))
                    p.addCurve(to: CGPoint(x: 12, y: 18), control1: CGPoint(x: 12.348, y: 17.954), control2: CGPoint(x: 12.176, y: 18))
                    p.addCurve(to: CGPoint(x: 11.5, y: 17.866), control1: CGPoint(x: 11.824, y: 18), control2: CGPoint(x: 11.652, y: 17.954))
                    p.addCurve(to: CGPoint(x: 11.134, y: 17.5), control1: CGPoint(x: 11.348, y: 17.778), control2: CGPoint(x: 11.222, y: 17.652))
                    p.addCurve(to: CGPoint(x: 11, y: 17), control1: CGPoint(x: 11.046, y: 17.348), control2: CGPoint(x: 11, y: 17.176))
                    p.addCurve(to: CGPoint(x: 11.134, y: 16.5), control1: CGPoint(x: 11, y: 16.824), control2: CGPoint(x: 11.046, y: 16.652))
                    p.addCurve(to: CGPoint(x: 11.5, y: 16.134), control1: CGPoint(x: 11.222, y: 16.348), control2: CGPoint(x: 11.348, y: 16.222))
                    p.addCurve(to: CGPoint(x: 12, y: 16), control1: CGPoint(x: 11.652, y: 16.046), control2: CGPoint(x: 11.824, y: 16))
                    p.addCurve(to: CGPoint(x: 12.5, y: 16.134), control1: CGPoint(x: 12.176, y: 16), control2: CGPoint(x: 12.348, y: 16.046))
                    p.addCurve(to: CGPoint(x: 12.866, y: 16.5), control1: CGPoint(x: 12.652, y: 16.222), control2: CGPoint(x: 12.778, y: 16.348))
                    p.addCurve(to: CGPoint(x: 13, y: 17), control1: CGPoint(x: 12.954, y: 16.652), control2: CGPoint(x: 13, y: 16.824))
                    p.closeSubpath()
                }, true),
            ]
        case .image:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 6, y: 5))
                    p.addLine(to: CGPoint(x: 18, y: 5))
                    p.addCurve(to: CGPoint(x: 19, y: 5.268), control1: CGPoint(x: 18.351, y: 5), control2: CGPoint(x: 18.696, y: 5.092))
                    p.addCurve(to: CGPoint(x: 19.732, y: 6), control1: CGPoint(x: 19.304, y: 5.443), control2: CGPoint(x: 19.557, y: 5.696))
                    p.addCurve(to: CGPoint(x: 20, y: 7), control1: CGPoint(x: 19.908, y: 6.304), control2: CGPoint(x: 20, y: 6.649))
                    p.addLine(to: CGPoint(x: 20, y: 17))
                    p.addCurve(to: CGPoint(x: 19.732, y: 18), control1: CGPoint(x: 20, y: 17.351), control2: CGPoint(x: 19.908, y: 17.696))
                    p.addCurve(to: CGPoint(x: 19, y: 18.732), control1: CGPoint(x: 19.557, y: 18.304), control2: CGPoint(x: 19.304, y: 18.557))
                    p.addCurve(to: CGPoint(x: 18, y: 19), control1: CGPoint(x: 18.696, y: 18.908), control2: CGPoint(x: 18.351, y: 19))
                    p.addLine(to: CGPoint(x: 6, y: 19))
                    p.addCurve(to: CGPoint(x: 5, y: 18.732), control1: CGPoint(x: 5.649, y: 19), control2: CGPoint(x: 5.304, y: 18.908))
                    p.addCurve(to: CGPoint(x: 4.268, y: 18), control1: CGPoint(x: 4.696, y: 18.557), control2: CGPoint(x: 4.443, y: 18.304))
                    p.addCurve(to: CGPoint(x: 4, y: 17), control1: CGPoint(x: 4.092, y: 17.696), control2: CGPoint(x: 4, y: 17.351))
                    p.addLine(to: CGPoint(x: 4, y: 7))
                    p.addCurve(to: CGPoint(x: 4.268, y: 6), control1: CGPoint(x: 4, y: 6.649), control2: CGPoint(x: 4.092, y: 6.304))
                    p.addCurve(to: CGPoint(x: 5, y: 5.268), control1: CGPoint(x: 4.443, y: 5.696), control2: CGPoint(x: 4.696, y: 5.443))
                    p.addCurve(to: CGPoint(x: 6, y: 5), control1: CGPoint(x: 5.304, y: 5.092), control2: CGPoint(x: 5.649, y: 5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 10.8, y: 10))
                    p.addCurve(to: CGPoint(x: 10.559, y: 10.9), control1: CGPoint(x: 10.8, y: 10.316), control2: CGPoint(x: 10.717, y: 10.626))
                    p.addCurve(to: CGPoint(x: 9.9, y: 11.559), control1: CGPoint(x: 10.401, y: 11.174), control2: CGPoint(x: 10.174, y: 11.401))
                    p.addCurve(to: CGPoint(x: 9, y: 11.8), control1: CGPoint(x: 9.626, y: 11.717), control2: CGPoint(x: 9.316, y: 11.8))
                    p.addCurve(to: CGPoint(x: 8.1, y: 11.559), control1: CGPoint(x: 8.684, y: 11.8), control2: CGPoint(x: 8.374, y: 11.717))
                    p.addCurve(to: CGPoint(x: 7.441, y: 10.9), control1: CGPoint(x: 7.826, y: 11.401), control2: CGPoint(x: 7.599, y: 11.174))
                    p.addCurve(to: CGPoint(x: 7.2, y: 10), control1: CGPoint(x: 7.283, y: 10.626), control2: CGPoint(x: 7.2, y: 10.316))
                    p.addCurve(to: CGPoint(x: 7.441, y: 9.1), control1: CGPoint(x: 7.2, y: 9.684), control2: CGPoint(x: 7.283, y: 9.374))
                    p.addCurve(to: CGPoint(x: 8.1, y: 8.441), control1: CGPoint(x: 7.599, y: 8.826), control2: CGPoint(x: 7.826, y: 8.599))
                    p.addCurve(to: CGPoint(x: 9, y: 8.2), control1: CGPoint(x: 8.374, y: 8.283), control2: CGPoint(x: 8.684, y: 8.2))
                    p.addCurve(to: CGPoint(x: 9.9, y: 8.441), control1: CGPoint(x: 9.316, y: 8.2), control2: CGPoint(x: 9.626, y: 8.283))
                    p.addCurve(to: CGPoint(x: 10.559, y: 9.1), control1: CGPoint(x: 10.174, y: 8.599), control2: CGPoint(x: 10.401, y: 8.826))
                    p.addCurve(to: CGPoint(x: 10.8, y: 10), control1: CGPoint(x: 10.717, y: 9.374), control2: CGPoint(x: 10.8, y: 9.684))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 4.5, y: 17))
                    p.addLine(to: CGPoint(x: 9.5, y: 12.5))
                    p.addLine(to: CGPoint(x: 13, y: 15.5))
                    p.addLine(to: CGPoint(x: 15.5, y: 13.5))
                    p.addLine(to: CGPoint(x: 19.5, y: 17))
                }, false),
            ]
        case .panorama:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 3.5, y: 7.5))
                    p.addCurve(to: CGPoint(x: 20.5, y: 7.5), control1: CGPoint(x: 9, y: 9.1), control2: CGPoint(x: 15, y: 9.1))
                    p.addLine(to: CGPoint(x: 20.5, y: 16.5))
                    p.addCurve(to: CGPoint(x: 3.5, y: 16.5), control1: CGPoint(x: 15, y: 14.9), control2: CGPoint(x: 9, y: 14.9))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 8, y: 13.5))
                    p.addLine(to: CGPoint(x: 10.5, y: 11))
                    p.addLine(to: CGPoint(x: 12.5, y: 13))
                    p.addLine(to: CGPoint(x: 14, y: 11.5))
                    p.addLine(to: CGPoint(x: 16.5, y: 14))
                }, false),
            ]
        case .lock:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 7, y: 10.5))
                    p.addLine(to: CGPoint(x: 17, y: 10.5))
                    p.addCurve(to: CGPoint(x: 18, y: 10.768), control1: CGPoint(x: 17.351, y: 10.5), control2: CGPoint(x: 17.696, y: 10.592))
                    p.addCurve(to: CGPoint(x: 18.732, y: 11.5), control1: CGPoint(x: 18.304, y: 10.943), control2: CGPoint(x: 18.557, y: 11.196))
                    p.addCurve(to: CGPoint(x: 19, y: 12.5), control1: CGPoint(x: 18.908, y: 11.804), control2: CGPoint(x: 19, y: 12.149))
                    p.addLine(to: CGPoint(x: 19, y: 18))
                    p.addCurve(to: CGPoint(x: 18.732, y: 19), control1: CGPoint(x: 19, y: 18.351), control2: CGPoint(x: 18.908, y: 18.696))
                    p.addCurve(to: CGPoint(x: 18, y: 19.732), control1: CGPoint(x: 18.557, y: 19.304), control2: CGPoint(x: 18.304, y: 19.557))
                    p.addCurve(to: CGPoint(x: 17, y: 20), control1: CGPoint(x: 17.696, y: 19.908), control2: CGPoint(x: 17.351, y: 20))
                    p.addLine(to: CGPoint(x: 7, y: 20))
                    p.addCurve(to: CGPoint(x: 6, y: 19.732), control1: CGPoint(x: 6.649, y: 20), control2: CGPoint(x: 6.304, y: 19.908))
                    p.addCurve(to: CGPoint(x: 5.268, y: 19), control1: CGPoint(x: 5.696, y: 19.557), control2: CGPoint(x: 5.443, y: 19.304))
                    p.addCurve(to: CGPoint(x: 5, y: 18), control1: CGPoint(x: 5.092, y: 18.696), control2: CGPoint(x: 5, y: 18.351))
                    p.addLine(to: CGPoint(x: 5, y: 12.5))
                    p.addCurve(to: CGPoint(x: 5.268, y: 11.5), control1: CGPoint(x: 5, y: 12.149), control2: CGPoint(x: 5.092, y: 11.804))
                    p.addCurve(to: CGPoint(x: 6, y: 10.768), control1: CGPoint(x: 5.443, y: 11.196), control2: CGPoint(x: 5.696, y: 10.943))
                    p.addCurve(to: CGPoint(x: 7, y: 10.5), control1: CGPoint(x: 6.304, y: 10.592), control2: CGPoint(x: 6.649, y: 10.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 8, y: 10.5))
                    p.addLine(to: CGPoint(x: 8, y: 8))
                    p.addCurve(to: CGPoint(x: 8.764, y: 5.649), control1: CGPoint(x: 8, y: 7.155), control2: CGPoint(x: 8.267, y: 6.332))
                    p.addCurve(to: CGPoint(x: 10.764, y: 4.196), control1: CGPoint(x: 9.26, y: 4.966), control2: CGPoint(x: 9.961, y: 4.457))
                    p.addCurve(to: CGPoint(x: 13.236, y: 4.196), control1: CGPoint(x: 11.567, y: 3.935), control2: CGPoint(x: 12.433, y: 3.935))
                    p.addCurve(to: CGPoint(x: 15.236, y: 5.649), control1: CGPoint(x: 14.039, y: 4.457), control2: CGPoint(x: 14.74, y: 4.966))
                    p.addCurve(to: CGPoint(x: 16, y: 8), control1: CGPoint(x: 15.733, y: 6.332), control2: CGPoint(x: 16, y: 7.155))
                    p.addLine(to: CGPoint(x: 16, y: 10.5))
                }, false),
            ]
        case .server:
            return [
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 4.5))
                    p.addLine(to: CGPoint(x: 18.5, y: 4.5))
                    p.addCurve(to: CGPoint(x: 19.25, y: 4.701), control1: CGPoint(x: 18.763, y: 4.5), control2: CGPoint(x: 19.022, y: 4.569))
                    p.addCurve(to: CGPoint(x: 19.799, y: 5.25), control1: CGPoint(x: 19.478, y: 4.833), control2: CGPoint(x: 19.667, y: 5.022))
                    p.addCurve(to: CGPoint(x: 20, y: 6), control1: CGPoint(x: 19.931, y: 5.478), control2: CGPoint(x: 20, y: 5.737))
                    p.addLine(to: CGPoint(x: 20, y: 9))
                    p.addCurve(to: CGPoint(x: 19.799, y: 9.75), control1: CGPoint(x: 20, y: 9.263), control2: CGPoint(x: 19.931, y: 9.522))
                    p.addCurve(to: CGPoint(x: 19.25, y: 10.299), control1: CGPoint(x: 19.667, y: 9.978), control2: CGPoint(x: 19.478, y: 10.167))
                    p.addCurve(to: CGPoint(x: 18.5, y: 10.5), control1: CGPoint(x: 19.022, y: 10.431), control2: CGPoint(x: 18.763, y: 10.5))
                    p.addLine(to: CGPoint(x: 5.5, y: 10.5))
                    p.addCurve(to: CGPoint(x: 4.75, y: 10.299), control1: CGPoint(x: 5.237, y: 10.5), control2: CGPoint(x: 4.978, y: 10.431))
                    p.addCurve(to: CGPoint(x: 4.201, y: 9.75), control1: CGPoint(x: 4.522, y: 10.167), control2: CGPoint(x: 4.333, y: 9.978))
                    p.addCurve(to: CGPoint(x: 4, y: 9), control1: CGPoint(x: 4.069, y: 9.522), control2: CGPoint(x: 4, y: 9.263))
                    p.addLine(to: CGPoint(x: 4, y: 6))
                    p.addCurve(to: CGPoint(x: 4.201, y: 5.25), control1: CGPoint(x: 4, y: 5.737), control2: CGPoint(x: 4.069, y: 5.478))
                    p.addCurve(to: CGPoint(x: 4.75, y: 4.701), control1: CGPoint(x: 4.333, y: 5.022), control2: CGPoint(x: 4.522, y: 4.833))
                    p.addCurve(to: CGPoint(x: 5.5, y: 4.5), control1: CGPoint(x: 4.978, y: 4.569), control2: CGPoint(x: 5.237, y: 4.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 5.5, y: 13.5))
                    p.addLine(to: CGPoint(x: 18.5, y: 13.5))
                    p.addCurve(to: CGPoint(x: 19.25, y: 13.701), control1: CGPoint(x: 18.763, y: 13.5), control2: CGPoint(x: 19.022, y: 13.569))
                    p.addCurve(to: CGPoint(x: 19.799, y: 14.25), control1: CGPoint(x: 19.478, y: 13.833), control2: CGPoint(x: 19.667, y: 14.022))
                    p.addCurve(to: CGPoint(x: 20, y: 15), control1: CGPoint(x: 19.931, y: 14.478), control2: CGPoint(x: 20, y: 14.737))
                    p.addLine(to: CGPoint(x: 20, y: 18))
                    p.addCurve(to: CGPoint(x: 19.799, y: 18.75), control1: CGPoint(x: 20, y: 18.263), control2: CGPoint(x: 19.931, y: 18.522))
                    p.addCurve(to: CGPoint(x: 19.25, y: 19.299), control1: CGPoint(x: 19.667, y: 18.978), control2: CGPoint(x: 19.478, y: 19.167))
                    p.addCurve(to: CGPoint(x: 18.5, y: 19.5), control1: CGPoint(x: 19.022, y: 19.431), control2: CGPoint(x: 18.763, y: 19.5))
                    p.addLine(to: CGPoint(x: 5.5, y: 19.5))
                    p.addCurve(to: CGPoint(x: 4.75, y: 19.299), control1: CGPoint(x: 5.237, y: 19.5), control2: CGPoint(x: 4.978, y: 19.431))
                    p.addCurve(to: CGPoint(x: 4.201, y: 18.75), control1: CGPoint(x: 4.522, y: 19.167), control2: CGPoint(x: 4.333, y: 18.978))
                    p.addCurve(to: CGPoint(x: 4, y: 18), control1: CGPoint(x: 4.069, y: 18.522), control2: CGPoint(x: 4, y: 18.263))
                    p.addLine(to: CGPoint(x: 4, y: 15))
                    p.addCurve(to: CGPoint(x: 4.201, y: 14.25), control1: CGPoint(x: 4, y: 14.737), control2: CGPoint(x: 4.069, y: 14.478))
                    p.addCurve(to: CGPoint(x: 4.75, y: 13.701), control1: CGPoint(x: 4.333, y: 14.022), control2: CGPoint(x: 4.522, y: 13.833))
                    p.addCurve(to: CGPoint(x: 5.5, y: 13.5), control1: CGPoint(x: 4.978, y: 13.569), control2: CGPoint(x: 5.237, y: 13.5))
                    p.closeSubpath()
                }, false),
                (Path { p in
                    p.move(to: CGPoint(x: 7.5, y: 7.5))
                    p.addLine(to: CGPoint(x: 7.51, y: 7.5))
                    p.move(to: CGPoint(x: 7.5, y: 16.5))
                    p.addLine(to: CGPoint(x: 7.51, y: 16.5))
                }, false),
            ]
        }
    }
}

struct SlVectorLayer { let path: Path; let fill: Color?; let stroke: Color?; let width: CGFloat; var opacity: Double = 1; var dash: [CGFloat] = [] }

/// Logo (32x32) dari logo-mark.svg.
let slLogoLayers: [SlVectorLayer] = [
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 8, y: 0))
        p.addLine(to: CGPoint(x: 24, y: 0))
        p.addCurve(to: CGPoint(x: 28, y: 1.072), control1: CGPoint(x: 25.404, y: 0), control2: CGPoint(x: 26.784, y: 0.37))
        p.addCurve(to: CGPoint(x: 30.928, y: 4), control1: CGPoint(x: 29.216, y: 1.774), control2: CGPoint(x: 30.226, y: 2.784))
        p.addCurve(to: CGPoint(x: 32, y: 8), control1: CGPoint(x: 31.63, y: 5.216), control2: CGPoint(x: 32, y: 6.596))
        p.addLine(to: CGPoint(x: 32, y: 24))
        p.addCurve(to: CGPoint(x: 30.928, y: 28), control1: CGPoint(x: 32, y: 25.404), control2: CGPoint(x: 31.63, y: 26.784))
        p.addCurve(to: CGPoint(x: 28, y: 30.928), control1: CGPoint(x: 30.226, y: 29.216), control2: CGPoint(x: 29.216, y: 30.226))
        p.addCurve(to: CGPoint(x: 24, y: 32), control1: CGPoint(x: 26.784, y: 31.63), control2: CGPoint(x: 25.404, y: 32))
        p.addLine(to: CGPoint(x: 8, y: 32))
        p.addCurve(to: CGPoint(x: 4, y: 30.928), control1: CGPoint(x: 6.596, y: 32), control2: CGPoint(x: 5.216, y: 31.63))
        p.addCurve(to: CGPoint(x: 1.072, y: 28), control1: CGPoint(x: 2.784, y: 30.226), control2: CGPoint(x: 1.774, y: 29.216))
        p.addCurve(to: CGPoint(x: 0, y: 24), control1: CGPoint(x: 0.37, y: 26.784), control2: CGPoint(x: 0, y: 25.404))
        p.addLine(to: CGPoint(x: 0, y: 8))
        p.addCurve(to: CGPoint(x: 1.072, y: 4), control1: CGPoint(x: 0, y: 6.596), control2: CGPoint(x: 0.37, y: 5.216))
        p.addCurve(to: CGPoint(x: 4, y: 1.072), control1: CGPoint(x: 1.774, y: 2.784), control2: CGPoint(x: 2.784, y: 1.774))
        p.addCurve(to: CGPoint(x: 8, y: 0), control1: CGPoint(x: 5.216, y: 0.37), control2: CGPoint(x: 6.596, y: 0))
        p.closeSubpath()
    }, fill: Color(red: 29/255, green: 130/255, blue: 245/255), stroke: nil, width: 0.0),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 6.5, y: 21.5))
        p.addLine(to: CGPoint(x: 14.5, y: 7.5))
        p.addLine(to: CGPoint(x: 25, y: 10.5))
        p.addLine(to: CGPoint(x: 26.5, y: 23.5))
        p.addLine(to: CGPoint(x: 13.5, y: 26))
        p.closeSubpath()
    }, fill: Color(red: 255/255, green: 255/255, blue: 255/255), stroke: nil, width: 0.0),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 14.5, y: 7.5))
        p.addLine(to: CGPoint(x: 16.5, y: 19.5))
        p.addLine(to: CGPoint(x: 26.5, y: 23.5))
        p.move(to: CGPoint(x: 16.5, y: 19.5))
        p.addLine(to: CGPoint(x: 6.5, y: 21.5))
    }, fill: nil, stroke: Color(red: 29/255, green: 130/255, blue: 245/255), width: 1.6),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 18.9, y: 19.5))
        p.addCurve(to: CGPoint(x: 18.578, y: 20.7), control1: CGPoint(x: 18.9, y: 19.921), control2: CGPoint(x: 18.789, y: 20.335))
        p.addCurve(to: CGPoint(x: 17.7, y: 21.578), control1: CGPoint(x: 18.368, y: 21.065), control2: CGPoint(x: 18.065, y: 21.368))
        p.addCurve(to: CGPoint(x: 16.5, y: 21.9), control1: CGPoint(x: 17.335, y: 21.789), control2: CGPoint(x: 16.921, y: 21.9))
        p.addCurve(to: CGPoint(x: 15.3, y: 21.578), control1: CGPoint(x: 16.079, y: 21.9), control2: CGPoint(x: 15.665, y: 21.789))
        p.addCurve(to: CGPoint(x: 14.422, y: 20.7), control1: CGPoint(x: 14.935, y: 21.368), control2: CGPoint(x: 14.632, y: 21.065))
        p.addCurve(to: CGPoint(x: 14.1, y: 19.5), control1: CGPoint(x: 14.211, y: 20.335), control2: CGPoint(x: 14.1, y: 19.921))
        p.addCurve(to: CGPoint(x: 14.422, y: 18.3), control1: CGPoint(x: 14.1, y: 19.079), control2: CGPoint(x: 14.211, y: 18.665))
        p.addCurve(to: CGPoint(x: 15.3, y: 17.422), control1: CGPoint(x: 14.632, y: 17.935), control2: CGPoint(x: 14.935, y: 17.632))
        p.addCurve(to: CGPoint(x: 16.5, y: 17.1), control1: CGPoint(x: 15.665, y: 17.211), control2: CGPoint(x: 16.079, y: 17.1))
        p.addCurve(to: CGPoint(x: 17.7, y: 17.422), control1: CGPoint(x: 16.921, y: 17.1), control2: CGPoint(x: 17.335, y: 17.211))
        p.addCurve(to: CGPoint(x: 18.578, y: 18.3), control1: CGPoint(x: 18.065, y: 17.632), control2: CGPoint(x: 18.368, y: 17.935))
        p.addCurve(to: CGPoint(x: 18.9, y: 19.5), control1: CGPoint(x: 18.789, y: 18.665), control2: CGPoint(x: 18.9, y: 19.079))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.0),
]

/// Pola persil dan kontur dari --sl-parcels (viewBox 640x360).
let slParcelsSize = CGSize(width: 640, height: 360)
let slParcelLayers: [SlVectorLayer] = [
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 118, y: 352))
        p.addCurve(to: CGPoint(x: 88, y: 214), control1: CGPoint(x: 96, y: 300), control2: CGPoint(x: 70, y: 262))
        p.addCurve(to: CGPoint(x: 180, y: 110), control1: CGPoint(x: 106, y: 166), control2: CGPoint(x: 158, y: 156))
        p.addCurve(to: CGPoint(x: 250, y: 12), control1: CGPoint(x: 202, y: 64), control2: CGPoint(x: 202, y: 24))
        p.addCurve(to: CGPoint(x: 390, y: 30), control1: CGPoint(x: 298, y: 0), control2: CGPoint(x: 342, y: 34))
        p.addCurve(to: CGPoint(x: 516, y: 36), control1: CGPoint(x: 438, y: 26), control2: CGPoint(x: 480, y: 4))
        p.addCurve(to: CGPoint(x: 570, y: 160), control1: CGPoint(x: 552, y: 68), control2: CGPoint(x: 546, y: 122))
        p.addCurve(to: CGPoint(x: 630, y: 266), control1: CGPoint(x: 594, y: 198), control2: CGPoint(x: 646, y: 212))
        p.addCurve(to: CGPoint(x: 556, y: 358), control1: CGPoint(x: 614, y: 320), control2: CGPoint(x: 568, y: 332))
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.0, opacity: 0.16, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 150, y: 352))
        p.addCurve(to: CGPoint(x: 126, y: 242), control1: CGPoint(x: 134, y: 312), control2: CGPoint(x: 112, y: 282))
        p.addCurve(to: CGPoint(x: 206, y: 150), control1: CGPoint(x: 140, y: 202), control2: CGPoint(x: 186, y: 190))
        p.addCurve(to: CGPoint(x: 266, y: 66), control1: CGPoint(x: 226, y: 110), control2: CGPoint(x: 228, y: 76))
        p.addCurve(to: CGPoint(x: 384, y: 84), control1: CGPoint(x: 304, y: 56), control2: CGPoint(x: 346, y: 88))
        p.addCurve(to: CGPoint(x: 486, y: 90), control1: CGPoint(x: 422, y: 80), control2: CGPoint(x: 458, y: 64))
        p.addCurve(to: CGPoint(x: 530, y: 194), control1: CGPoint(x: 514, y: 116), control2: CGPoint(x: 508, y: 162))
        p.addCurve(to: CGPoint(x: 576, y: 284), control1: CGPoint(x: 552, y: 226), control2: CGPoint(x: 590, y: 238))
        p.addCurve(to: CGPoint(x: 518, y: 352), control1: CGPoint(x: 562, y: 330), control2: CGPoint(x: 528, y: 338))
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.0, opacity: 0.12, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 184, y: 352))
        p.addCurve(to: CGPoint(x: 172, y: 270), control1: CGPoint(x: 174, y: 322), control2: CGPoint(x: 160, y: 300))
        p.addCurve(to: CGPoint(x: 236, y: 196), control1: CGPoint(x: 184, y: 240), control2: CGPoint(x: 218, y: 228))
        p.addCurve(to: CGPoint(x: 286, y: 128), control1: CGPoint(x: 254, y: 164), control2: CGPoint(x: 258, y: 136))
        p.addCurve(to: CGPoint(x: 384, y: 144), control1: CGPoint(x: 314, y: 120), control2: CGPoint(x: 352, y: 148))
        p.addCurve(to: CGPoint(x: 464, y: 152), control1: CGPoint(x: 416, y: 140), control2: CGPoint(x: 442, y: 130))
        p.addCurve(to: CGPoint(x: 498, y: 234), control1: CGPoint(x: 486, y: 174), control2: CGPoint(x: 480, y: 208))
        p.addCurve(to: CGPoint(x: 530, y: 304), control1: CGPoint(x: 516, y: 260), control2: CGPoint(x: 542, y: 268))
        p.addCurve(to: CGPoint(x: 488, y: 352), control1: CGPoint(x: 518, y: 340), control2: CGPoint(x: 494, y: 344))
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.0, opacity: 0.09, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 262, y: 120))
        p.addLine(to: CGPoint(x: 346, y: 98))
        p.addLine(to: CGPoint(x: 376, y: 174))
        p.addLine(to: CGPoint(x: 284, y: 200))
        p.closeSubpath()
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 346, y: 98))
        p.addLine(to: CGPoint(x: 416, y: 104))
        p.addLine(to: CGPoint(x: 420, y: 184))
        p.addLine(to: CGPoint(x: 376, y: 174))
        p.closeSubpath()
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 284, y: 200))
        p.addLine(to: CGPoint(x: 376, y: 174))
        p.addLine(to: CGPoint(x: 420, y: 184))
        p.addLine(to: CGPoint(x: 430, y: 256))
        p.addLine(to: CGPoint(x: 310, y: 280))
        p.closeSubpath()
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 420, y: 184))
        p.addLine(to: CGPoint(x: 490, y: 170))
        p.addLine(to: CGPoint(x: 510, y: 254))
        p.addLine(to: CGPoint(x: 430, y: 266))
        p.closeSubpath()
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 250, y: 296))
        p.addLine(to: CGPoint(x: 310, y: 290))
        p.addLine(to: CGPoint(x: 350, y: 340))
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 210, y: 210))
        p.addLine(to: CGPoint(x: 284, y: 200))
        p.addLine(to: CGPoint(x: 310, y: 296))
        p.addLine(to: CGPoint(x: 250, y: 302))
        p.closeSubpath()
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.2, opacity: 0.22, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 0, y: 300))
        p.addCurve(to: CGPoint(x: 330, y: 320), control1: CGPoint(x: 120, y: 280), control2: CGPoint(x: 200, y: 330))
        p.addCurve(to: CGPoint(x: 640, y: 280), control1: CGPoint(x: 460, y: 310), control2: CGPoint(x: 550, y: 260))
    }, fill: nil, stroke: Color(red: 255/255, green: 255/255, blue: 255/255), width: 1.0, opacity: 0.18, dash: [4, 5]),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 265, y: 120))
        p.addCurve(to: CGPoint(x: 264.598, y: 121.5), control1: CGPoint(x: 265, y: 120.527), control2: CGPoint(x: 264.861, y: 121.044))
        p.addCurve(to: CGPoint(x: 263.5, y: 122.598), control1: CGPoint(x: 264.335, y: 121.956), control2: CGPoint(x: 263.956, y: 122.335))
        p.addCurve(to: CGPoint(x: 262, y: 123), control1: CGPoint(x: 263.044, y: 122.861), control2: CGPoint(x: 262.527, y: 123))
        p.addCurve(to: CGPoint(x: 260.5, y: 122.598), control1: CGPoint(x: 261.473, y: 123), control2: CGPoint(x: 260.956, y: 122.861))
        p.addCurve(to: CGPoint(x: 259.402, y: 121.5), control1: CGPoint(x: 260.044, y: 122.335), control2: CGPoint(x: 259.665, y: 121.956))
        p.addCurve(to: CGPoint(x: 259, y: 120), control1: CGPoint(x: 259.139, y: 121.044), control2: CGPoint(x: 259, y: 120.527))
        p.addCurve(to: CGPoint(x: 259.402, y: 118.5), control1: CGPoint(x: 259, y: 119.473), control2: CGPoint(x: 259.139, y: 118.956))
        p.addCurve(to: CGPoint(x: 260.5, y: 117.402), control1: CGPoint(x: 259.665, y: 118.044), control2: CGPoint(x: 260.044, y: 117.665))
        p.addCurve(to: CGPoint(x: 262, y: 117), control1: CGPoint(x: 260.956, y: 117.139), control2: CGPoint(x: 261.473, y: 117))
        p.addCurve(to: CGPoint(x: 263.5, y: 117.402), control1: CGPoint(x: 262.527, y: 117), control2: CGPoint(x: 263.044, y: 117.139))
        p.addCurve(to: CGPoint(x: 264.598, y: 118.5), control1: CGPoint(x: 263.956, y: 117.665), control2: CGPoint(x: 264.335, y: 118.044))
        p.addCurve(to: CGPoint(x: 265, y: 120), control1: CGPoint(x: 264.861, y: 118.956), control2: CGPoint(x: 265, y: 119.473))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: nil, width: 1.0, opacity: 1.0, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 349, y: 98))
        p.addCurve(to: CGPoint(x: 348.598, y: 99.5), control1: CGPoint(x: 349, y: 98.527), control2: CGPoint(x: 348.861, y: 99.044))
        p.addCurve(to: CGPoint(x: 347.5, y: 100.598), control1: CGPoint(x: 348.335, y: 99.956), control2: CGPoint(x: 347.956, y: 100.335))
        p.addCurve(to: CGPoint(x: 346, y: 101), control1: CGPoint(x: 347.044, y: 100.861), control2: CGPoint(x: 346.527, y: 101))
        p.addCurve(to: CGPoint(x: 344.5, y: 100.598), control1: CGPoint(x: 345.473, y: 101), control2: CGPoint(x: 344.956, y: 100.861))
        p.addCurve(to: CGPoint(x: 343.402, y: 99.5), control1: CGPoint(x: 344.044, y: 100.335), control2: CGPoint(x: 343.665, y: 99.956))
        p.addCurve(to: CGPoint(x: 343, y: 98), control1: CGPoint(x: 343.139, y: 99.044), control2: CGPoint(x: 343, y: 98.527))
        p.addCurve(to: CGPoint(x: 343.402, y: 96.5), control1: CGPoint(x: 343, y: 97.473), control2: CGPoint(x: 343.139, y: 96.956))
        p.addCurve(to: CGPoint(x: 344.5, y: 95.402), control1: CGPoint(x: 343.665, y: 96.044), control2: CGPoint(x: 344.044, y: 95.665))
        p.addCurve(to: CGPoint(x: 346, y: 95), control1: CGPoint(x: 344.956, y: 95.139), control2: CGPoint(x: 345.473, y: 95))
        p.addCurve(to: CGPoint(x: 347.5, y: 95.402), control1: CGPoint(x: 346.527, y: 95), control2: CGPoint(x: 347.044, y: 95.139))
        p.addCurve(to: CGPoint(x: 348.598, y: 96.5), control1: CGPoint(x: 347.956, y: 95.665), control2: CGPoint(x: 348.335, y: 96.044))
        p.addCurve(to: CGPoint(x: 349, y: 98), control1: CGPoint(x: 348.861, y: 96.956), control2: CGPoint(x: 349, y: 97.473))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: nil, width: 1.0, opacity: 1.0, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 379, y: 174))
        p.addCurve(to: CGPoint(x: 378.598, y: 175.5), control1: CGPoint(x: 379, y: 174.527), control2: CGPoint(x: 378.861, y: 175.044))
        p.addCurve(to: CGPoint(x: 377.5, y: 176.598), control1: CGPoint(x: 378.335, y: 175.956), control2: CGPoint(x: 377.956, y: 176.335))
        p.addCurve(to: CGPoint(x: 376, y: 177), control1: CGPoint(x: 377.044, y: 176.861), control2: CGPoint(x: 376.527, y: 177))
        p.addCurve(to: CGPoint(x: 374.5, y: 176.598), control1: CGPoint(x: 375.473, y: 177), control2: CGPoint(x: 374.956, y: 176.861))
        p.addCurve(to: CGPoint(x: 373.402, y: 175.5), control1: CGPoint(x: 374.044, y: 176.335), control2: CGPoint(x: 373.665, y: 175.956))
        p.addCurve(to: CGPoint(x: 373, y: 174), control1: CGPoint(x: 373.139, y: 175.044), control2: CGPoint(x: 373, y: 174.527))
        p.addCurve(to: CGPoint(x: 373.402, y: 172.5), control1: CGPoint(x: 373, y: 173.473), control2: CGPoint(x: 373.139, y: 172.956))
        p.addCurve(to: CGPoint(x: 374.5, y: 171.402), control1: CGPoint(x: 373.665, y: 172.044), control2: CGPoint(x: 374.044, y: 171.665))
        p.addCurve(to: CGPoint(x: 376, y: 171), control1: CGPoint(x: 374.956, y: 171.139), control2: CGPoint(x: 375.473, y: 171))
        p.addCurve(to: CGPoint(x: 377.5, y: 171.402), control1: CGPoint(x: 376.527, y: 171), control2: CGPoint(x: 377.044, y: 171.139))
        p.addCurve(to: CGPoint(x: 378.598, y: 172.5), control1: CGPoint(x: 377.956, y: 171.665), control2: CGPoint(x: 378.335, y: 172.044))
        p.addCurve(to: CGPoint(x: 379, y: 174), control1: CGPoint(x: 378.861, y: 172.956), control2: CGPoint(x: 379, y: 173.473))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: nil, width: 1.0, opacity: 1.0, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 433, y: 256))
        p.addCurve(to: CGPoint(x: 432.598, y: 257.5), control1: CGPoint(x: 433, y: 256.527), control2: CGPoint(x: 432.861, y: 257.044))
        p.addCurve(to: CGPoint(x: 431.5, y: 258.598), control1: CGPoint(x: 432.335, y: 257.956), control2: CGPoint(x: 431.956, y: 258.335))
        p.addCurve(to: CGPoint(x: 430, y: 259), control1: CGPoint(x: 431.044, y: 258.861), control2: CGPoint(x: 430.527, y: 259))
        p.addCurve(to: CGPoint(x: 428.5, y: 258.598), control1: CGPoint(x: 429.473, y: 259), control2: CGPoint(x: 428.956, y: 258.861))
        p.addCurve(to: CGPoint(x: 427.402, y: 257.5), control1: CGPoint(x: 428.044, y: 258.335), control2: CGPoint(x: 427.665, y: 257.956))
        p.addCurve(to: CGPoint(x: 427, y: 256), control1: CGPoint(x: 427.139, y: 257.044), control2: CGPoint(x: 427, y: 256.527))
        p.addCurve(to: CGPoint(x: 427.402, y: 254.5), control1: CGPoint(x: 427, y: 255.473), control2: CGPoint(x: 427.139, y: 254.956))
        p.addCurve(to: CGPoint(x: 428.5, y: 253.402), control1: CGPoint(x: 427.665, y: 254.044), control2: CGPoint(x: 428.044, y: 253.665))
        p.addCurve(to: CGPoint(x: 430, y: 253), control1: CGPoint(x: 428.956, y: 253.139), control2: CGPoint(x: 429.473, y: 253))
        p.addCurve(to: CGPoint(x: 431.5, y: 253.402), control1: CGPoint(x: 430.527, y: 253), control2: CGPoint(x: 431.044, y: 253.139))
        p.addCurve(to: CGPoint(x: 432.598, y: 254.5), control1: CGPoint(x: 431.956, y: 253.665), control2: CGPoint(x: 432.335, y: 254.044))
        p.addCurve(to: CGPoint(x: 433, y: 256), control1: CGPoint(x: 432.861, y: 254.956), control2: CGPoint(x: 433, y: 255.473))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: nil, width: 1.0, opacity: 1.0, dash: []),
    SlVectorLayer(path: Path { p in
        p.move(to: CGPoint(x: 213, y: 210))
        p.addCurve(to: CGPoint(x: 212.598, y: 211.5), control1: CGPoint(x: 213, y: 210.527), control2: CGPoint(x: 212.861, y: 211.044))
        p.addCurve(to: CGPoint(x: 211.5, y: 212.598), control1: CGPoint(x: 212.335, y: 211.956), control2: CGPoint(x: 211.956, y: 212.335))
        p.addCurve(to: CGPoint(x: 210, y: 213), control1: CGPoint(x: 211.044, y: 212.861), control2: CGPoint(x: 210.527, y: 213))
        p.addCurve(to: CGPoint(x: 208.5, y: 212.598), control1: CGPoint(x: 209.473, y: 213), control2: CGPoint(x: 208.956, y: 212.861))
        p.addCurve(to: CGPoint(x: 207.402, y: 211.5), control1: CGPoint(x: 208.044, y: 212.335), control2: CGPoint(x: 207.665, y: 211.956))
        p.addCurve(to: CGPoint(x: 207, y: 210), control1: CGPoint(x: 207.139, y: 211.044), control2: CGPoint(x: 207, y: 210.527))
        p.addCurve(to: CGPoint(x: 207.402, y: 208.5), control1: CGPoint(x: 207, y: 209.473), control2: CGPoint(x: 207.139, y: 208.956))
        p.addCurve(to: CGPoint(x: 208.5, y: 207.402), control1: CGPoint(x: 207.665, y: 208.044), control2: CGPoint(x: 208.044, y: 207.665))
        p.addCurve(to: CGPoint(x: 210, y: 207), control1: CGPoint(x: 208.956, y: 207.139), control2: CGPoint(x: 209.473, y: 207))
        p.addCurve(to: CGPoint(x: 211.5, y: 207.402), control1: CGPoint(x: 210.527, y: 207), control2: CGPoint(x: 211.044, y: 207.139))
        p.addCurve(to: CGPoint(x: 212.598, y: 208.5), control1: CGPoint(x: 211.956, y: 207.665), control2: CGPoint(x: 212.335, y: 208.044))
        p.addCurve(to: CGPoint(x: 213, y: 210), control1: CGPoint(x: 212.861, y: 208.956), control2: CGPoint(x: 213, y: 209.473))
        p.closeSubpath()
    }, fill: Color(red: 245/255, green: 183/255, blue: 0/255), stroke: nil, width: 1.0, opacity: 1.0, dash: []),
]

/// Ringkasan Pusat komando: kunci yang tidak ditampilkan dan label Indonesia (summary-labels.json).
let slSummaryHidden: Set<String> = ["attachment", "attachments", "center", "choices", "client_id", "color", "colour", "coordinates", "coordinator_id", "disabled", "download", "errors", "fields", "file", "geometry", "help", "icon", "id", "key", "kind", "korwil_id", "labels", "lat", "layers", "lng", "method", "native_actions", "native_details", "offline_safe", "path", "photo", "photos", "required", "resident_id", "trend", "truncated", "type", "url", "user_id", "voice", "voice_note"]
let slSummaryLabels: [String: String] = [
    "access": "Akses",
    "activities": "Kegiatan",
    "activities_week": "Kegiatan 7 hari",
    "activity_count": "Jumlah kegiatan",
    "activity_pct": "Capaian kegiatan (%)",
    "activity_target": "Target kegiatan",
    "address": "Alamat",
    "age": "Umur",
    "ai": "Analisis",
    "anomalies": "Anomali",
    "answer": "Jawaban",
    "approval": "Persetujuan",
    "area": "Luas",
    "areas": "Wilayah",
    "assessed": "Sudah dinilai",
    "attendance_pct": "Kehadiran (%)",
    "author": "Penulis",
    "author_position": "Jabatan penulis",
    "average": "Rata-rata",
    "avg_progress": "Rata-rata progres (%)",
    "badges": "Lencana",
    "batch": "Kelompok",
    "batches": "Kelompok",
    "beda": "Berbeda",
    "belum": "Belum",
    "belum_dinilai": "Belum dinilai",
    "captured_on": "Diambil pada",
    "category": "Kategori",
    "category_label": "Kategori",
    "check_in_at": "Absen masuk",
    "check_in_in_area": "Masuk di wilayah kerja",
    "check_out_at": "Absen pulang",
    "check_out_in_area": "Pulang di wilayah kerja",
    "checked_at": "Diperiksa pada",
    "child_count": "Jumlah anak",
    "children_detail": "Rincian anak",
    "code": "Kode",
    "conform": "Sesuai RTRW",
    "conform_pct": "Sesuai RTRW (%)",
    "contra": "Menolak",
    "contra_pct": "Menolak (%)",
    "coordinator": "Koordinator",
    "count": "Jumlah",
    "counts": "Jumlah warga",
    "created_at": "Dibuat",
    "cultivation": "Penggarapan",
    "days": "Hari",
    "decreased": "Menurun",
    "delta": "Perubahan",
    "detail": "Rincian",
    "detected": "Terdeteksi",
    "di_luar": "Di luar wilayah",
    "direction": "Arah",
    "done": "Selesai",
    "done_pct": "Selesai (%)",
    "end": "Selesai",
    "events": "Riwayat",
    "excerpt": "Ringkasan laporan",
    "excused_days": "Hari izin",
    "finished_on": "Selesai pada",
    "gender": "Jenis kelamin",
    "grade": "Nilai",
    "grades": "Sebaran nilai",
    "hadir": "Hadir",
    "handler": "Penanggung jawab",
    "history": "Riwayat",
    "hours": "Jam",
    "inbox": "Kotak masuk",
    "increased": "Meningkat",
    "items": "Daftar",
    "kind_label": "Jenis",
    "known": "Sikap diketahui",
    "komsos": "Komsos",
    "korwils": "Korwil",
    "label": "Jenis",
    "lainnya": "Lainnya",
    "land": "Status lahan",
    "land_area_m2": "Luas lahan (m²)",
    "land_condition": "Kondisi lahan",
    "landowner": "Pemilik lahan",
    "laporan": "Laporan",
    "last_visited": "Terakhir dikunjungi",
    "late_days": "Hari terlambat",
    "leaderboard": "Peringkat",
    "level": "Tingkat",
    "me": "Saya",
    "melesat": "Melesat",
    "membaik": "Membaik",
    "members": "Anggota",
    "memburuk": "Memburuk",
    "mendukung": "Mendukung",
    "mendukung_pct": "Mendukung (%)",
    "menolak": "Menolak",
    "menolak_pct": "Menolak (%)",
    "method_label": "Metode",
    "mine": "Milik saya",
    "missing_checkout": "Tanpa absen pulang",
    "modified_at": "Diubah",
    "my_points": "Poin saya",
    "name": "Nama",
    "net": "Bersih",
    "net_m2": "Luas bersih (m²)",
    "netral": "Netral",
    "netral_pct": "Netral (%)",
    "neutral": "Netral",
    "neutral_pct": "Netral (%)",
    "new": "Baru",
    "new_label": "Baru",
    "new_residents": "Warga baru",
    "no_location": "Tanpa lokasi",
    "obstacle": "Kendala",
    "occupation": "Pekerjaan",
    "old": "Lama",
    "old_label": "Lama",
    "on_time_pct": "Tepat waktu (%)",
    "origin": "Asal",
    "pendata": "Pendata",
    "pending": "Belum dilepas",
    "per_korwil": "Per Korwil",
    "persetujuan": "Persetujuan",
    "phone": "Telepon",
    "points": "Poin",
    "position": "Jabatan",
    "present_days": "Hari hadir",
    "priority": "Prioritas",
    "pro": "Mendukung",
    "pro_pct": "Dukungan (%)",
    "progress": "Progres (%)",
    "protected": "Dilindungi",
    "rank": "Peringkat",
    "recommendation": "Rekomendasi",
    "recorded": "Tercatat",
    "released": "Sudah dilepas",
    "released_pct": "Sudah dilepas (%)",
    "relocation": "Pilihan relokasi",
    "repeat": "Berulang",
    "residency": "Status tinggal",
    "resident": "Warga",
    "residents": "Warga",
    "residents_visited": "Warga dikunjungi",
    "resolved_at": "Diselesaikan",
    "results": "Hasil",
    "return_note": "Catatan pengembalian",
    "returned_by": "Dikembalikan oleh",
    "reviewed": "Sudah ditinjau",
    "revisions": "Revisi",
    "risks": "Risiko",
    "rtrw": "RTRW",
    "rtrw_pct": "Sesuai RTRW (%)",
    "score": "Skor",
    "scoring": "Penilaian",
    "segment": "Segmen",
    "segment_label": "Segmen",
    "segments": "Segmen",
    "sent": "Terkirim",
    "sent_at": "Dikirim",
    "sesuai": "Sesuai",
    "social": "Sosial",
    "social_issue": "Isu sosial",
    "social_label": "Isu sosial",
    "soil": "Uji tanah",
    "soil_test": "Uji tanah",
    "sources": "Sumber",
    "spouse_name": "Nama pasangan",
    "spouse_occupation": "Pekerjaan pasangan",
    "stance": "Sikap",
    "stances": "Sikap warga",
    "start": "Mulai",
    "started_on": "Mulai pada",
    "state": "Keadaan",
    "status": "Status",
    "steps": "Langkah",
    "sub": "Keterangan",
    "subordinates": "Bawahan",
    "summary": "Ringkasan",
    "supervisor": "Atasan",
    "survey": "Survei",
    "survey_label": "Survei",
    "survey_note": "Catatan survei",
    "surveyed": "Sudah disurvei",
    "system": "Sistem",
    "tak_dikenali": "Tak dikenali",
    "tanpa_lokasi": "Tanpa lokasi",
    "target": "Target",
    "target_pct": "Capaian target (%)",
    "task_pct": "Capaian tugas (%)",
    "task_points": "Poin tugas",
    "tasks_completed": "Tugas selesai",
    "tasks_due": "Tugas jatuh tempo",
    "tasks_on_time": "Tugas tepat waktu",
    "tasks_overdue": "Tugas terlambat",
    "team": "Tim",
    "tepat": "Tepat",
    "teridentifikasi": "Teridentifikasi",
    "text": "Hasil",
    "tier": "Tingkat",
    "tier_label": "Tingkat",
    "tiers": "Tingkat",
    "today": "Hari ini",
    "total": "Total",
    "totals": "Total",
    "tugas": "Tugas",
    "tuntas": "Tuntas",
    "unknown": "Belum diketahui",
    "updated_at": "Diperbarui",
    "uploaded_by": "Diunggah oleh",
    "value": "Nilai",
    "village": "Kampung",
    "villages": "Kampung",
    "warnings": "Catatan",
    "work_note": "Catatan kerja",
    "workday": "Hari kerja",
    "workdays": "Hari kerja",
    "worked_minutes": "Menit kerja",
    "years_living": "Lama tinggal (tahun)",
    "zone": "Zona",
]
