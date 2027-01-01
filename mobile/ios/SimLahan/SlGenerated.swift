// Dibuat oleh mobile/tools/generate_design.py dari ikon dan logo web. Jangan disunting tangan.
import SwiftUI

struct SlVectorLayer { let path: Path; let fill: Color?; let stroke: Color?; let width: CGFloat }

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
