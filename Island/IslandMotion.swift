// The pandas move (two frames, a slow rhythm) and the floating bits drift behind them.
//
// The drawing itself is Elle's FrameAnimation / FrameAnimation1 (Island/Animation/, unchanged, from
// https://github.com/Cheiineeey/ios-app-where-it-breaks chapter 06, PolyForm Noncommercial; see
// Island/Animation/NOTICE.md), which builds on Bryce Bostwick's WidgetAnimation
// (https://github.com/brycebostwick/WidgetAnimation, MIT). The fonts come from tools/anim/bake.py.
// Everything in this file only decides whether and where; whenever anything is off, the static picture
// is drawn instead.

import SwiftUI
import WidgetKit

/// The server's switches and nudges ("anim" on both reads). Missing = these defaults: the lock card's
/// and the open island's floating bits start off, because they cost the most inside a Live Activity;
/// turn them on from the server once you have seen the rest working on your phone.
struct IslandAnim: Equatable {
    struct Offset: Equatable {
        var dx: CGFloat = 0
        var dy: CGFloat = 0
        var scale: CGFloat = 1
    }

    var panda = true
    var fxWidget = true
    var fxLock = false
    var fxIsland = false
    var hearts = true
    var offsets: [String: Offset] = [:]

    init() {}

    /// From the JSON words the island and the widget feed keep; anything unreadable keeps its default.
    init(json: String?) {
        guard let json, let object = (try? JSONSerialization.jsonObject(with: Data(json.utf8))) as? [String: Any] else { return }
        if let value = object["panda"] as? Bool { panda = value }
        if let value = object["fx_widget"] as? Bool { fxWidget = value }
        if let value = object["fx_lock"] as? Bool { fxLock = value }
        if let value = object["fx_island"] as? Bool { fxIsland = value }
        if let value = object["hearts"] as? Bool { hearts = value }
        if let table = object["offsets"] as? [String: Any] {
            for (face, raw) in table {
                guard let values = raw as? [String: Any] else { continue }
                var offset = Offset()
                if let v = (values["dx"] as? NSNumber)?.doubleValue, v.isFinite { offset.dx = CGFloat(v) }
                if let v = (values["dy"] as? NSNumber)?.doubleValue, v.isFinite { offset.dy = CGFloat(v) }
                if let v = (values["scale"] as? NSNumber)?.doubleValue, v.isFinite, v > 0.2, v < 5 { offset.scale = CGFloat(v) }
                offsets[face] = offset
            }
        }
    }

    /// widget_panda, widget_fx, lock_panda, lock_fx, island_panda, island_fx, compact_panda, hearts.
    func offset(_ face: String) -> Offset { offsets[face] ?? Offset() }
}

/// The seven kinds of floating bits (font families Fx8<Kind>, FxLock4<Kind>, FxIsland4 Snow/Rain).
enum IslandFxKind: String, CaseIterable {
    case snow, petals, seeds, leaves, rain, stars, fireworks

    /// The server's "fx" when it is one of the seven; "none" = nothing; missing or unknown = by the scene.
    static func resolve(_ name: String?, scene: IslandScene) -> IslandFxKind? {
        let name = (name ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        if name == "none" { return nil }
        if let kind = IslandFxKind(rawValue: name) { return kind }
        switch scene {
        case .snow, .christmas: return .snow
        case .spring: return .petals
        case .summer: return .seeds
        case .autumn: return .leaves
        case .night: return .stars
        case .springFestival: return .fireworks
        case .winter: return nil
        }
    }

    /// The open island has only these two (a few bits around the panda).
    var onIsland: Bool { self == .snow || self == .rain }
}

enum IslandHearts {
    /// The server's "hearts"; without it, hearts for missing and anniversary.
    static func on(_ server: Bool?, state: PandaState) -> Bool {
        server ?? (state == .missing || state == .anniversary)
    }
}

/// Animation only in full colour (not on a tinted or clear home screen), not while the screen is dimmed
/// (always-on) and not on the watch's Smart Stack, which cannot use the App's fonts (Elle's wall 6).
struct MotionGate<Content: View>: View {
    @Environment(\.widgetRenderingMode) private var renderingMode
    @Environment(\.isLuminanceReduced) private var reduced
    @ViewBuilder let content: (Bool) -> Content

    var body: some View {
        let allowed = renderingMode == .fullColor && !reduced
        if #available(iOS 18.0, *) {
            WatchGate(allowed: allowed, content: content)
        } else {
            content(allowed)
        }
    }
}

@available(iOS 18.0, *)
private struct WatchGate<Content: View>: View {
    @Environment(\.activityFamily) private var family
    let allowed: Bool
    let content: (Bool) -> Content

    var body: some View { content(allowed && family != .small) }
}

// MARK: the panda

/// One of the pandas in the square frame the static picture fills. When it may move (one of the 11, its
/// font registered, anim.panda on, full colour, not stale), the 1 fps font is drawn so that its first
/// frame sits where the static picture's panda is (Island/PandaGlyphs.swift), nudged by `offset`;
/// otherwise the static picture, unchanged. The static one is never drawn underneath (Elle's step 4).
struct PandaFigure: View {
    let state: PandaState
    var rim = false
    var gray = false
    var moving = true
    var offset = IslandAnim.Offset()
    /// The home screen keeps the panda in full colour on tinted / clear screens (WidgetPanda.keepColour).
    var widget = false

    var body: some View {
        MotionGate { allowed in
            if allowed && moving && !gray, let glyph = PandaFigure.glyph(state, rim: rim) {
                GeometryReader { geo in
                    let side = min(geo.size.width, geo.size.height)
                    let size = glyph.box.side * side * offset.scale
                    FrameAnimation1(family: rim ? "PandaRim" : "Panda", action: state.rawValue, size: size)
                        .position(x: (glyph.box.x + glyph.box.side / 2) * side + offset.dx,
                                  y: (glyph.box.y + glyph.box.side / 2) * side + offset.dy)
                }
                .accessibilityHidden(true)
            } else if widget {
                WidgetPanda(state: state, rim: rim, gray: gray)
            } else {
                PandaImage(state: state, rim: rim, gray: gray)
            }
        }
    }

    /// The glyph for a moving state whose font this process can use.
    static func glyph(_ state: PandaState, rim: Bool) -> PandaGlyph? {
        guard PandaGlyphs.moving.contains(state.rawValue),
              let glyph = (rim ? PandaGlyphs.rim : PandaGlyphs.plain)[state.rawValue] else { return nil }
        let action = state.rawValue.prefix(1).uppercased() + state.rawValue.dropFirst()
        return FrameFonts.ready("\(rim ? "PandaRim" : "Panda")1\(action)-Regular") ? glyph : nil
    }

    /// The drawn panda's top-left corner in a static frame of side 1 (for the hearts); a still state
    /// has no measured box, so a little in from the corner.
    static func pandaTopLeft(_ state: PandaState, rim: Bool) -> CGPoint {
        guard let glyph = (rim ? PandaGlyphs.rim : PandaGlyphs.plain)[state.rawValue] else {
            return CGPoint(x: 0.08, y: 0.06)
        }
        return CGPoint(x: glyph.panda.x0, y: glyph.panda.y0)
    }
}

// MARK: the floating bits and the hearts

/// Where a set of floating bits is drawn. Each font's canvas is 430/500 of its em wide (or tall), centred
/// across, with its bottom 35/500 above the baseline; the timer's baseline is taken at the box's bottom.
enum FxFace {
    /// The 250-pt square of the home widget, filling the widget.
    case widget
    /// The 540 × 158 band along the bottom of the lock-screen card, as wide as the card.
    case lock
    /// The 120-pt square around the panda on the open island (black ground underneath).
    case island
}

struct FxLayer: View {
    let kind: IslandFxKind
    let face: FxFace
    var offset = IslandAnim.Offset()

    var body: some View {
        GeometryReader { geo in
            let w = geo.size.width, h = geo.size.height
            switch face {
            case .widget:
                let size = min(w, h) * 500 / 430 * offset.scale
                FrameAnimation(family: "Fx", action: kind.rawValue, fps: 8, size: size, exclusive: true, loose: true)
                    .position(x: w / 2 + offset.dx, y: h / 2 + offset.dy)
            case .lock:
                let size = w * 500 / 430 * offset.scale
                FrameAnimation(family: "FxLock", action: kind.rawValue, fps: 4, size: size, exclusive: true, loose: true)
                    .position(x: w / 2 + offset.dx, y: h + size * 35 / 500 - size / 2 + offset.dy)
            case .island:
                let size = min(w, h) * 500 / 430 * offset.scale
                FrameAnimation(family: "FxIsland", action: kind.rawValue, fps: 4, size: size,
                               exclusive: false, loose: false, bg: .black)
                    .position(x: w / 2 + offset.dx, y: h / 2 + offset.dy)
            }
        }
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}

/// Three small hearts rising from the top-left of the panda's head: a 60-pt square (times `k`) whose
/// top-left is (-37, -14) pt (times `k`) from the drawn panda's top-left corner `anchor`.
struct HeartsLayer: View {
    let anchor: CGPoint
    var k: CGFloat = 1
    /// The island: black ground, layers stacked (Elle's island mode); elsewhere one layer at a time.
    var island = false
    var offset = IslandAnim.Offset()

    var body: some View {
        let square = 60 * k
        let size = square * 500 / 430 * offset.scale
        let centre = CGPoint(x: anchor.x - 37 * k + square / 2 + offset.dx, y: anchor.y - 14 * k + square / 2 + offset.dy)
        Group {
            if island {
                FrameAnimation(family: "Fx", action: "hearts", fps: 4, size: size, exclusive: false, loose: false, bg: .black)
            } else {
                FrameAnimation(family: "Fx", action: "hearts", fps: 4, size: size, exclusive: true, loose: true)
            }
        }
        .position(centre)
        .allowsHitTesting(false)
        .accessibilityHidden(true)
    }
}
