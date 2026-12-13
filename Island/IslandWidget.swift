import SwiftUI
import WidgetKit

/// The panda and the line on the home screen (small) and the lock screen (rectangular, circular,
/// inline). It changes with the island: the same states, read by IslandWidgetFeed.
///
/// The home widget is the scene's sky with its pixel floor along the bottom, the floating bits drifting
/// at 8 fps between the floor and the panda (Island/IslandMotion.swift), the panda bottom-right (moving
/// with its 1 fps font) and the line top-left, under the sky's branch. The lock-screen accessory widgets
/// are drawn by the system in one colour and stay still. Sky and floor are the container background, so iOS 26's clear and tinted home screens take them
/// away by themselves and leave the panda and the words on glass.
struct IslandHomeWidget: Widget {
    static let kind = "island-awake.widget"

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: IslandHomeWidget.kind, provider: IslandWidgetProvider()) { entry in
            IslandWidgetView(entry: entry)
        }
        .configurationDisplayName("小熊猫")
        .description("跟灵动岛一起变的熊猫和那句话。")
        .supportedFamilies([.systemSmall, .accessoryRectangular, .accessoryCircular, .accessoryInline])
        .contentMarginsDisabledWhenAvailable()
    }
}

struct IslandWidgetEntry: TimelineEntry {
    let date: Date
    let shown: IslandWidgetShown
    var branch: PandaState { PandaState(name: shown.state) }
    var season: Season { Season(name: shown.season, now: date) }
    /// The server's scene, else night by the clock, else the season.
    var scene: IslandScene { IslandScene(name: shown.scene, season: season, now: date) }
}

struct IslandWidgetProvider: TimelineProvider {
    static let sample = IslandWidgetShown(state: "calm", line: "在呢。", weather: "", km: "", stale: false)

    func placeholder(in context: Context) -> IslandWidgetEntry {
        IslandWidgetEntry(date: Date(), shown: IslandWidgetProvider.sample)
    }

    func getSnapshot(in context: Context, completion: @escaping (IslandWidgetEntry) -> Void) {
        let now = Date()
        if context.isPreview {
            // The widget gallery: what we last heard, or the calm panda saying 在呢。
            let shown = IslandWidgetFeed.load().map { IslandWidgetFeed.shown($0, at: now) } ?? IslandWidgetProvider.sample
            completion(IslandWidgetEntry(date: now, shown: shown))
            return
        }
        Task {
            let snapshot = await IslandWidgetFeed.refresh(now: now)
            completion(IslandWidgetEntry(date: now, shown: IslandWidgetFeed.shown(snapshot, at: now)))
        }
    }

    func getTimeline(in context: Context, completion: @escaping (Timeline<IslandWidgetEntry>) -> Void) {
        Task {
            let now = Date()
            let snapshot = await IslandWidgetFeed.refresh(now: now)
            let entries = IslandWidgetFeed.entries(snapshot, now: now).map {
                IslandWidgetEntry(date: $0.date, shown: $0.shown)
            }
            completion(Timeline(entries: entries, policy: .after(IslandWidgetFeed.nextRefresh(after: now))))
        }
    }
}

struct IslandWidgetView: View {
    let entry: IslandWidgetEntry
    @Environment(\.widgetFamily) private var family

    var body: some View {
        switch family {
        case .accessoryRectangular: LockRectangle(entry: entry)
        case .accessoryCircular: LockCircle(entry: entry)
        case .accessoryInline: LockInline(entry: entry)
        default: HomeSmall(entry: entry)
        }
    }
}

// MARK: home screen

private struct HomeSmall: View {
    let entry: IslandWidgetEntry
    @Environment(\.widgetRenderingMode) private var renderingMode

    var body: some View {
        let shown = entry.shown
        let scene = entry.scene
        let fullColor = renderingMode == .fullColor
        // The server's switches and nudges, the floating bits for this scene, the hearts.
        let anim = IslandAnim(json: shown.motion?.anim)
        let fx = anim.fxWidget && !shown.stale ? IslandFxKind.resolve(shown.motion?.fx, scene: scene) : nil
        let hearts = anim.hearts && !shown.stale && IslandHearts.on(shown.motion?.hearts, state: entry.branch)
        // Laid out as a 250-point widget; every place and size below is scaled from it.
        GeometryReader { geo in
            let k = min(geo.size.width, geo.size.height) / 250
            let side = 128 * k
            let origin = CGPoint(x: geo.size.width - 14 * k - side, y: geo.size.height - 12 * k - side)
            let head = PandaFigure.pandaTopLeft(entry.branch, rim: scene.isDark)
            // Bottom to top over the sky and floor (the container background): the floating bits, the
            // hearts, the panda; the line is the overlay above them all.
            ZStack(alignment: .topLeading) {
                Color.clear
                if let fx {
                    MotionGate { allowed in
                        if allowed { FxLayer(kind: fx, face: .widget, offset: anim.offset("widget_fx")) }
                    }
                }
                if hearts {
                    MotionGate { allowed in
                        if allowed {
                            HeartsLayer(anchor: CGPoint(x: origin.x + head.x * side, y: origin.y + head.y * side),
                                        k: k, offset: anim.offset("hearts"))
                        }
                    }
                }
                PandaFigure(state: entry.branch, rim: scene.isDark, gray: shown.stale, moving: anim.panda,
                            offset: anim.offset("widget_panda"), widget: true)
                    .frame(width: side, height: side)
                    .position(x: origin.x + side / 2, y: origin.y + side / 2)
            }
            .overlay(alignment: .topLeading) {
                if !shown.line.isEmpty {
                    Text(shown.line).font(.system(size: 17)).lineSpacing(3)
                        .lineLimit(3).minimumScaleFactor(0.8)
                        .foregroundStyle((fullColor ? scene.ink : Color.white).opacity(shown.stale ? 0.7 : 1))
                        .sceneGlow(scene, on: fullColor)
                        // Christmas's sky has a red bauble in the top-left corner.
                        .padding(.leading, (scene == .christmas ? 44 : 20) * k)
                        .padding(.trailing, (scene.floorOnTheLeft ? 30 : 92) * k)
                        .padding(.top, (scene.floorOnTheLeft ? 44 : 92) * k)
                }
            }
        }
        .widgetGround { HomeSmallGround(scene: scene, season: entry.season) }
    }
}

/// The widget's sky and floor, bottom to top: the season's pale gradient (only seen if a picture is
/// missing), the scene's square sky cut from 18% across, then the floor on the bottom edge: the season's
/// square ground at the widget's width, or the wide floor at 245% (night) / 205% (Christmas, the Spring
/// Festival) from the left edge; snow is winter's ground with the snow layer at 245% from the top left.
private struct HomeSmallGround: View {
    let scene: IslandScene
    let season: Season

    var body: some View {
        GeometryReader { geo in
            let w = geo.size.width, h = geo.size.height
            // Every layer gets the widget's own frame; a wider floor hangs out to the right (or up)
            // from its anchor and is cut off at the widget's edge.
            ZStack(alignment: .topLeading) {
                season.skyGradient.frame(width: w, height: h)
                CoverImage(name: scene.squareSky).frame(width: w, height: h)
                if let ground = scene.ground {
                    PixelLayer(name: ground.groundAsset, width: w)
                        .frame(width: w, height: h, alignment: .bottomLeading)
                }
                if let floor = scene.wideFloor {
                    PixelLayer(name: floor, width: w * (scene == .night ? 2.45 : 2.05))
                        .frame(width: w, height: h, alignment: .bottomLeading)
                }
                if scene == .snow {
                    PixelLayer(name: IslandScene.snowLayer, width: w * 2.45)
                        .frame(width: w, height: h, alignment: .topLeading)
                }
            }
            .frame(width: w, height: h)
            .clipped()
        }
    }
}

// MARK: lock screen (the system draws these in one colour)

/// The rimmed pandas: in one colour the drawing's black ears and paws drop out, the light rim keeps the
/// whole outline.
private struct LockRectangle: View {
    let entry: IslandWidgetEntry

    var body: some View {
        HStack(spacing: 8) {
            WidgetPanda(state: entry.branch, rim: true, gray: entry.shown.stale)
                .frame(width: 46, height: 46)
            VStack(alignment: .leading, spacing: 1) {
                if !IslandWords.speaker.isEmpty {
                    Text(IslandWords.speaker).font(.system(size: 12)).opacity(0.7)
                }
                if !entry.shown.line.isEmpty {
                    Text(entry.shown.line).font(.system(size: 14)).lineLimit(2)
                }
            }
            Spacer(minLength: 0)
        }
        .widgetGround { Color.clear }
    }
}

private struct LockCircle: View {
    let entry: IslandWidgetEntry

    var body: some View {
        ZStack {
            AccessoryWidgetBackground()
            WidgetPanda(state: entry.branch, rim: true, gray: entry.shown.stale)
                .padding(6)
        }
        .widgetGround { Color.clear }
    }
}

/// The line above the clock: the server's "weather" if it sends one, else its "km", else the line.
private struct LockInline: View {
    let entry: IslandWidgetEntry

    var body: some View {
        let shown = entry.shown
        let words = [shown.weather, shown.km, shown.line].first { !$0.isEmpty } ?? "在呢"
        Text(words).widgetGround { Color.clear }
    }
}

// MARK: pieces

/// PandaImage for widgets: never smoothed, and on iOS 18+ kept in full colour when the home screen is
/// tinted or clear, so the panda is not flattened into one tint.
struct WidgetPanda: View {
    let state: PandaState
    var rim = false
    var gray = false

    var body: some View {
        WidgetPanda.keepColour(Image((rim ? "PandaRim-" : "Panda-") + state.drawing)
            .resizable().interpolation(.none).antialiased(false))
            .aspectRatio(1, contentMode: .fit)   // the panda pictures are square canvases
            .grayscale(gray ? 1 : 0)
            .opacity(gray ? 0.6 : 1)
            .accessibilityHidden(true)
    }

    /// widgetAccentedRenderingMode returns some View, not Image, so this does too (CI 48457153890).
    @ViewBuilder static func keepColour(_ image: Image) -> some View {
        if #available(iOS 18.0, *) { image.widgetAccentedRenderingMode(.fullColor) } else { image }
    }
}

extension View {
    /// containerBackground on iOS 17+ (removed by the system on clear/tinted home screens and on the
    /// lock screen), a plain background before that.
    @ViewBuilder func widgetGround<Ground: View>(@ViewBuilder _ ground: () -> Ground) -> some View {
        if #available(iOS 17.0, *) {
            containerBackground(for: .widget) { ground() }
        } else {
            background(ground())
        }
    }
}

extension WidgetConfiguration {
    /// The sky and ground run to the widget's edges (iOS 17 added default margins).
    func contentMarginsDisabledWhenAvailable() -> some WidgetConfiguration {
        if #available(iOS 17.0, *) {
            return contentMarginsDisabled()
        } else {
            return self
        }
    }
}
