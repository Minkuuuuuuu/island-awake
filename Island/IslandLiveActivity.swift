import ActivityKit
import SwiftUI
import WidgetKit

@main
struct IslandBundle: WidgetBundle {
    var body: some Widget {
        IslandLiveActivity()
        IslandHomeWidget()
    }
}

/// The Dynamic Island and the lock-screen card. Everything shown comes from the ContentState the App
/// sends; nothing is read from the App's files.
///
/// The island is always black, so it shows the pandas with a light rim (PandaRim-*). The lock-screen card
/// is a wide sky for the scene with a pixel floor, the panda on the right (rimmed on dark skies) and the
/// line on the left. The pandas move with one 1 fps font (the collapsed and the open island share it,
/// each with its own timer); the open island can add a few snowflakes or raindrops (one 4 fps set) and the
/// card the floating bits (one 4 fps set). Those two start off and are turned on by the server
/// (anim.fx_island, anim.fx_lock); the hearts ride on the same switches. More layered sets than these in
/// one Live Activity got the extension killed in Elle's tests (her chapter 06, "wall 1").
struct IslandLiveActivity: Widget {
    var body: some WidgetConfiguration {
        ActivityConfiguration(for: IslandAttributes.self) { context in
            LockScreenBanner(state: context.state, stale: context.isStale)
                .activityBackgroundTint(Season(name: context.state.season).sky[1])
                .activitySystemActionForegroundColor(LockScreenBanner.scene(context.state).ink)
        } dynamicIsland: { context in
            let state = context.state
            let stale = context.isStale
            let branch = PandaState(name: state.state)
            let anim = IslandAnim(json: state.anim)
            return DynamicIsland {
                DynamicIslandExpandedRegion(.bottom) {
                    // Long press: the panda on the left, the line on the right.
                    HStack(spacing: 14) {
                        IslandOpenPanda(state: state, branch: branch, anim: anim, stale: stale)
                        VStack(alignment: .leading, spacing: 4) {
                            if !IslandWords.speaker.isEmpty {
                                Text(IslandWords.speaker).font(.caption).foregroundStyle(.secondary)
                            }
                            Text(stale ? IslandWords.stale : state.line)
                                .font(.system(size: 19)).lineLimit(2)
                                .foregroundStyle(stale ? HierarchicalShapeStyle.secondary : HierarchicalShapeStyle.primary)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                        Spacer(minLength: 0)
                    }
                    .padding(.horizontal, 6).padding(.bottom, 4)
                }
            } compactLeading: {
                PandaFigure(state: branch, rim: true, gray: stale, moving: anim.panda, offset: anim.offset("compact_panda"))
                    .frame(width: 30, height: 30)
                    .padding(.leading, 1)
            } compactTrailing: {
                Circle()
                    .fill(stale ? Color.gray : PandaState.onlineGreen)
                    .frame(width: 6, height: 6)
                    .padding(.trailing, 4)
            } minimal: {
                PandaFigure(state: branch, rim: true, gray: stale, moving: anim.panda, offset: anim.offset("compact_panda"))
                    .frame(width: 24, height: 24)
            }
        }
    }
}

/// The open island's panda (76 pt) with, behind it, a few snowflakes or raindrops in a 120-pt square
/// and the hearts, both on the island's black (layers stacked over black, as Elle's chapter does on the island).
struct IslandOpenPanda: View {
    let state: IslandAttributes.ContentState
    let branch: PandaState
    let anim: IslandAnim
    let stale: Bool

    var body: some View {
        let scene = LockScreenBanner.scene(state)
        let fx = anim.fxIsland && !stale ? IslandFxKind.resolve(state.fx, scene: scene).flatMap { $0.onIsland ? $0 : nil } : nil
        let hearts = anim.fxIsland && anim.hearts && !stale && IslandHearts.on(state.hearts, state: branch)
        let head = PandaFigure.pandaTopLeft(branch, rim: true)
        PandaFigure(state: branch, rim: true, gray: stale, moving: anim.panda, offset: anim.offset("island_panda"))
            .frame(width: 76, height: 76)
            .background {
                ZStack(alignment: .topLeading) {
                    Color.clear
                    if let fx {
                        MotionGate { allowed in
                            if allowed { FxLayer(kind: fx, face: .island, offset: anim.offset("island_fx")) }
                        }
                    }
                    if hearts {
                        MotionGate { allowed in
                            if allowed {
                                HeartsLayer(anchor: CGPoint(x: 22 + head.x * 76, y: 22 + head.y * 76), island: true,
                                            offset: anim.offset("hearts"))
                            }
                        }
                    }
                }
                .frame(width: 120, height: 120)
            }
    }
}

struct LockScreenBanner: View {
    let state: IslandAttributes.ContentState
    let stale: Bool

    var body: some View {
        LockScreenScene(state: state, stale: stale)
    }
}

extension LockScreenBanner {
    static func scene(_ state: IslandAttributes.ContentState, now: Date = Date()) -> IslandScene {
        IslandScene(name: state.scene, season: Season(name: state.season, now: now), now: now)
    }
}

/// The lock-screen card. It is laid out as 540 × 158 and drawn `height` points high; every place and
/// size is scaled from the 158. Bottom to top: the scene's wide sky cut from 18% across; the floor: the
/// season's square floor tiled along the bottom (one tile = height × 250/158), or the wide floor across
/// the full width sunk by 58/158 (night) or 34/158 (Christmas, the Spring Festival); snow adds the snow
/// layer across the width from the top left; the floating bits and the hearts; the panda on the right;
/// the line on the left, moved right of the tree, the lanterns and the branches on some skies.
struct LockScreenScene: View {
    static let height: CGFloat = 150
    let state: IslandAttributes.ContentState
    let stale: Bool

    var body: some View {
        let scene = LockScreenBanner.scene(state)
        let season = Season(name: state.season)
        let h = LockScreenScene.height
        let k = h / 158
        let branch = PandaState(name: state.state)
        let anim = IslandAnim(json: state.anim)
        let fx = anim.fxLock && !stale ? IslandFxKind.resolve(state.fx, scene: scene) : nil
        let hearts = anim.fxLock && anim.hearts && !stale && IslandHearts.on(state.hearts, state: branch)
        let head = PandaFigure.pandaTopLeft(branch, rim: scene.isDark)
        GeometryReader { geo in
            let w = geo.size.width
            ZStack(alignment: .topLeading) {
                season.skyGradient.frame(width: w, height: h)
                CoverImage(name: scene.wideSky).frame(width: w, height: h)
                if let ground = scene.ground {
                    // One strip of four tiles, every other one mirrored and the soft edge columns cut off
                    // (tools/panda_assets.py), so there is no line at the joins.
                    let strip = "GroundStrip-\(ground.rawValue)"
                    PixelLayer(name: strip, width: PixelLayer.width(strip, forHeight: h * 250 / 158))
                        .frame(width: w, height: h, alignment: .bottomLeading)
                }
                if let floor = scene.wideFloor {
                    PixelLayer(name: floor, width: w)
                        .offset(y: (scene == .night ? 58 : 34) * k)
                        .frame(width: w, height: h, alignment: .bottomLeading)
                }
                if scene == .snow {
                    PixelLayer(name: IslandScene.snowLayer, width: w)
                        .frame(width: w, height: h, alignment: .topLeading)
                }
                // The floating bits and the hearts between the floor and the panda (both off until the
                // server's anim.fx_lock), then the panda, moving unless anim.panda is off.
                if let fx {
                    MotionGate { allowed in
                        if allowed { FxLayer(kind: fx, face: .lock, offset: anim.offset("lock_fx")) }
                    }
                    .frame(width: w, height: h)
                }
                if hearts {
                    MotionGate { allowed in
                        if allowed {
                            HeartsLayer(anchor: CGPoint(x: w - (26 + 120) * k + head.x * 120 * k,
                                                        y: h - (8 + 120) * k + head.y * 120 * k),
                                        k: k, offset: anim.offset("hearts"))
                        }
                    }
                    .frame(width: w, height: h)
                }
                PandaFigure(state: branch, rim: scene.isDark, gray: stale, moving: anim.panda,
                            offset: anim.offset("lock_panda"))
                    .frame(width: 120 * k, height: 120 * k)
                    .padding(.trailing, 26 * k).padding(.bottom, 8 * k)
                    .frame(width: w, height: h, alignment: .bottomTrailing)
                VStack(alignment: .leading, spacing: 4 * k) {
                    Text(stale ? IslandWords.stale : state.line)
                        .font(.system(size: 27 * k)).lineLimit(2).minimumScaleFactor(0.5)
                        .foregroundStyle(scene.ink.opacity(stale ? 0.7 : 1))
                        .sceneGlow(scene)
                    if !IslandWords.speaker.isEmpty {
                        Text(IslandWords.speaker).font(.system(size: 16 * k))
                            .foregroundStyle(scene.ink.opacity(0.75))
                            .sceneGlow(scene)
                    }
                }
                // Across, the card is laid out 540 wide; the sky and the floors stretch with the card's
                // width, so the place the words start does too (the panda and the sizes go by the height).
                .padding(.leading, scene.lockTextLeft * w / 540)
                .padding(.top, 34 * k)
                .padding(.trailing, (26 + 120 + 8) * k)
                .frame(width: w, height: h, alignment: .topLeading)
            }
            .frame(width: w, height: h)
            .clipped()
        }
        .frame(height: h)
        .frame(maxWidth: .infinity)
    }
}

