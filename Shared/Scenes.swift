// The picture behind the panda on the lock-screen card and the home widget: a sky (sky-square /
// sky-wide, drawn smooth) under a pixel floor (the season's square floor, or a wide floor for night,
// Christmas and the Spring Festival, plus a snow layer). The server names the scene (server/demo_server.py,
// scene_for); without it the phone works one out. Places and sizes are given for a 250-pt widget and a
// 540 × 158 card and scaled from there.

import Foundation
import SwiftUI
import UIKit

enum IslandScene: String, CaseIterable {
    case spring, summer, autumn, winter, night, christmas
    case springFestival = "spring_festival"
    case snow

    /// The server's "scene" when it is one of the eight; else 18:30–06:00 on this phone's clock is night,
    /// and any other time the season.
    init(name: String?, season: Season, now: Date = Date()) {
        if let name, let known = IslandScene(rawValue: name.trimmingCharacters(in: .whitespacesAndNewlines)) {
            self = known
            return
        }
        self = IslandScene.isNight(now) ? .night : IslandScene(season)
    }

    init(_ season: Season) {
        switch season {
        case .spring: self = .spring
        case .summer: self = .summer
        case .autumn: self = .autumn
        case .winter: self = .winter
        }
    }

    static func isNight(_ now: Date) -> Bool {
        let parts = Calendar(identifier: .gregorian).dateComponents([.hour, .minute], from: now)
        let minutes = (parts.hour ?? 12) * 60 + (parts.minute ?? 0)
        return minutes >= 18 * 60 + 30 || minutes < 6 * 60
    }

    /// Dark skies: light words with a deep-blue glow, and the rimmed pandas.
    var isDark: Bool { self == .night || self == .christmas || self == .springFestival }

    /// The tree and the lanterns stand on the left of these floors; the words keep away from them.
    var floorOnTheLeft: Bool { self == .christmas || self == .springFestival }

    /// Where the lock card's two lines start, in a 540-wide card: right of the tree and the lanterns, of
    /// winter's plum branch (winter, snow), and of spring's blossom (spring, two lines at most).
    var lockTextLeft: CGFloat {
        switch self {
        case .christmas, .springFestival, .winter, .snow: return 150
        case .spring: return 235
        default: return 30
        }
    }

    var squareSky: String { "SkySquare-\(rawValue)" }
    var wideSky: String { "SkyWide-\(rawValue)" }

    /// The square pixel ground under this scene (the four seasons, and winter's under the snow).
    var ground: Season? {
        switch self {
        case .spring: return .spring
        case .summer: return .summer
        case .autumn: return .autumn
        case .winter, .snow: return .winter
        case .night, .christmas, .springFestival: return nil
        }
    }

    /// The wide pixel floor for night, Christmas and the Spring Festival.
    var wideFloor: String? {
        switch self {
        case .night, .christmas, .springFestival: return "Floor-\(rawValue)"
        default: return nil
        }
    }

    static let snowLayer = "Floor-snow"

    /// The words' colour and glow on this sky: #2f3b36 with a white glow, or #f8f6f0 with a deep blue one.
    var ink: Color { isDark ? Color(rgb: 0xF8F6F0) : Color(rgb: 0x2F3B36) }
    var glow: Color { isDark ? Color(red: 10 / 255, green: 25 / 255, blue: 40 / 255) : .white }
}

extension View {
    /// The soft glow around the words on a sky (three shadows).
    func sceneGlow(_ scene: IslandScene, on: Bool = true) -> some View {
        let glow = scene.glow
        return self
            .shadow(color: on ? glow.opacity(0.9) : .clear, radius: 3)
            .shadow(color: on ? glow.opacity(scene.isDark ? 0.7 : 0.8) : .clear, radius: 6)
            .shadow(color: on ? (scene.isDark ? Color.black.opacity(0.5) : glow) : .clear, radius: 1,
                    y: scene.isDark ? 1 : 0)
    }
}

/// A smooth picture covering its frame (CSS object-fit: cover), cut from `xAnchor` across (CSS
/// object-position 18% 50%) and centred down.
struct CoverImage: View {
    let name: String
    var xAnchor: CGFloat = 0.18

    var body: some View {
        GeometryReader { geo in
            let natural = UIImage(named: name)?.size ?? geo.size
            let scale = max(geo.size.width / max(natural.width, 1), geo.size.height / max(natural.height, 1))
            let width = natural.width * scale, height = natural.height * scale
            Image(name)
                .resizable()
                .interpolation(.medium)
                .frame(width: width, height: height)
                .offset(x: -(width - geo.size.width) * xAnchor, y: -(height - geo.size.height) / 2)
        }
        .clipped()
        .accessibilityHidden(true)
    }
}

/// One of the pixel layers at a given width (its height follows the picture), never smoothed.
struct PixelLayer: View {
    let name: String
    let width: CGFloat

    /// The width that makes the picture `height` tall.
    static func width(_ name: String, forHeight height: CGFloat) -> CGFloat {
        let natural = UIImage(named: name)?.size ?? CGSize(width: 1, height: 1)
        return height * natural.width / max(natural.height, 1)
    }

    var body: some View {
        let natural = UIImage(named: name)?.size ?? CGSize(width: 1, height: 1)
        Image(name)
            .resizable()
            .interpolation(.none)
            .antialiased(false)
            .frame(width: width, height: width * natural.height / max(natural.width, 1))
            .accessibilityHidden(true)
    }
}
