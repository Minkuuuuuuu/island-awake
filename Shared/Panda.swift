// The pandas on the island, the lock-screen card and the widgets. Shared by the App and the island
// extension; the pictures are in Shared/Panda.xcassets (made by tools/panda_assets.py from art/), so both
// targets carry them.

import Foundation
import SwiftUI

/// The panda's state, as the server names it. The App and the widgets only draw it; the server decides
/// it. Unknown names are drawn as calm.
enum PandaState: String, CaseIterable, Codable {
    case calm, happy, upset, missing, worried, naughty, night, morning, rain, cozy
    case missedCall = "missed_call"
    case garden, birthday, anniversary
    case springFestival = "spring_festival"
    case christmas

    /// States without a picture of their own borrow another state's. When you add one (a png in both
    /// art/pandas and art/pandas-rim, then tools/panda_assets.py), remove its line here.
    static let borrowed: [PandaState: PandaState] = [
        .calm: .missing,
    ]

    /// Unknown names from the server fall back to calm rather than to nothing.
    init(name: String?) {
        let name = (name ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        self = PandaState(rawValue: name) ?? .calm
    }

    /// The asset name of the picture for this state.
    var drawing: String { (PandaState.borrowed[self] ?? self).rawValue }
}

/// The season of the widget's floor and the card's sky.
enum Season: String, CaseIterable {
    case spring, summer, autumn, winter

    /// The server's "season" when it sends one, else the month on this phone (northern hemisphere):
    /// 12–2 winter, 3–5 spring, 6–8 summer, 9–11 autumn.
    init(name: String?, now: Date = Date()) {
        if let name, let known = Season(rawValue: name.trimmingCharacters(in: .whitespacesAndNewlines)) {
            self = known
            return
        }
        switch Calendar(identifier: .gregorian).component(.month, from: now) {
        case 3...5: self = .spring
        case 6...8: self = .summer
        case 9...11: self = .autumn
        default: self = .winter
        }
    }

    /// A pale sky, top to bottom: drawn under the sky picture, seen only if a picture is missing.
    var sky: [Color] {
        switch self {
        case .spring: return [Color(rgb: 0xF4F1EA), Color(rgb: 0xF6E9EA), Color(rgb: 0xEAF2DC)]
        case .summer: return [Color(rgb: 0xE6F0EE), Color(rgb: 0xEEF3E2), Color(rgb: 0xD9EAD2)]
        case .autumn: return [Color(rgb: 0xF3EDE2), Color(rgb: 0xF6E6CF), Color(rgb: 0xF0DCB6)]
        case .winter: return [Color(rgb: 0xE3E8EE), Color(rgb: 0xEEF0F3), Color(rgb: 0xF6F2F2)]
        }
    }

    var skyGradient: LinearGradient {
        LinearGradient(colors: sky, startPoint: .top, endPoint: .bottom)
    }

    /// The square pixel floor (art/grounds/<season>.png, transparent above).
    var groundAsset: String { "Ground-\(rawValue)" }

    /// The dark words on a pale sky.
    static let ink = Color(rgb: 0x2F3B36)
}

/// One of the pandas. `rim`: the picture with a light rim, for black grounds (the island). Pixel art:
/// never smoothed. `gray`: a stale island or widget.
struct PandaImage: View {
    let state: PandaState
    var rim = false
    var gray = false

    var body: some View {
        Image((rim ? "PandaRim-" : "Panda-") + state.drawing)
            .resizable()
            .interpolation(.none)
            .antialiased(false)
            .aspectRatio(contentMode: .fit)
            .grayscale(gray ? 1 : 0)
            .opacity(gray ? 0.6 : 1)
            .accessibilityHidden(true)
    }
}

extension PandaState {
    /// The compact island's small online dot.
    static let onlineGreen = Color(red: 0x6F / 255.0, green: 0xB3 / 255.0, blue: 0x6B / 255.0)
}

extension Color {
    init(rgb: UInt32) {
        self.init(red: Double((rgb >> 16) & 0xFF) / 255, green: Double((rgb >> 8) & 0xFF) / 255,
                  blue: Double(rgb & 0xFF) / 255)
    }
}
