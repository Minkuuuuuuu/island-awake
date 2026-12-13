import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// The home-screen and lock-screen widgets read the island on their own.
///
/// Without App Groups (a free Apple ID has none) the widget extension cannot read the App's files or its
/// server address, so it asks one read-only address written into its own Info.plist (IslandWidgetURL in
/// project.yml; the demo server answers GET /widget), keeps the last answer in its own UserDefaults, and
/// shows that. It does not use the App's long poll, so it never changes what the server thinks about the
/// phone. Foundation only, so the decisions below are checked by Tests/IslandWidgetFeedTests.swift on CI.
struct IslandWidgetSnapshot: Codable, Equatable {
    /// One of PandaState's names as the server gave it (unknown names are drawn as calm).
    var state: String
    /// The line of the moment (≤ 30 characters); empty while the island is hidden with nothing before it.
    var line: String
    /// Optional words for the inline lock-screen widget (the weather, a step count …); empty when the
    /// server sends none.
    var weather: String
    var km: String
    /// When the server last answered. A hidden island still counts as an answer.
    var heardAt: Date
    /// spring | summer | autumn | winter as the server gave it; nil = the widget works it out from the month.
    var season: String? = nil
    /// One of the eight scenes as the server named it; nil = the widget works it out.
    var scene: String? = nil
    /// The floating bits, the hearts and the animation switches, as the server sent them.
    var motion: IslandMotionWords? = nil
}

/// {"fx": "snow" | … | "none", "hearts": Bool, "anim": {…}} on the island's answer, kept as
/// words: the extension reads `anim` (IslandAnim) when it draws, so this file stays Foundation only.
struct IslandMotionWords: Codable, Equatable {
    /// One of the seven kinds or "none"; nil = the widget picks by the scene.
    var fx: String? = nil
    /// nil = hearts for missing and anniversary.
    var hearts: Bool? = nil
    /// The "anim" object re-encoded as JSON (switches and offsets); nil = the defaults.
    var anim: String? = nil

    var isEmpty: Bool { fx == nil && hearts == nil && anim == nil }
}

/// What the widget draws at one moment.
struct IslandWidgetShown: Equatable {
    var state: String
    var line: String
    var weather: String
    var km: String
    /// No answer for two hours (or never): the grey panda and the stale line.
    var stale: Bool
    var season: String? = nil
    var scene: String? = nil
    var motion: IslandMotionWords? = nil
}

enum IslandWidgetAnswer: Equatable {
    case island(state: String, line: String, weather: String, km: String, season: String? = nil,
                scene: String? = nil, motion: IslandMotionWords? = nil)
    /// The server hid the island: keep showing the last one.
    case hidden
    /// No address, no network, an error status, or a body that is not the island: keep the cache untouched.
    case unusable
}

enum IslandWidgetFeed {
    static let refreshEvery: TimeInterval = 30 * 60
    static let staleAfter: TimeInterval = 2 * 3600
    static let lineLimit = 30
    static let staleLine = "有一阵没收到服务器的回音了"
    static let cacheKey = "island-awake.widget.last.v1"

    // MARK: asking

    /// The request from the extension's Info.plist: IslandWidgetURL (http or https) and, if your server
    /// wants one, a header table IslandWidgetHeaders (name → value, e.g. a token of your own). Empty or
    /// unexpanded "$(…)" values are left out. Without an address there is nothing to ask, and the widget
    /// only shows its cache.
    static func request(info: [String: Any]) -> URLRequest? {
        guard let raw = (info["IslandWidgetURL"] as? String).flatMap({ usable($0) ? $0 : nil }),
              let url = URL(string: raw), url.scheme == "https" || url.scheme == "http", url.host != nil else { return nil }
        var request = URLRequest(url: url, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 12)
        request.httpMethod = "GET"
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let table = info["IslandWidgetHeaders"] as? [String: Any] {
            for (name, value) in table.sorted(by: { $0.key < $1.key }) {
                if let value = value as? String, usable(value), !name.isEmpty { request.setValue(value, forHTTPHeaderField: name) }
            }
        }
        return request
    }

    static func usable(_ value: String) -> Bool {
        let trimmed = value.trimmingCharacters(in: .whitespacesAndNewlines)
        return !trimmed.isEmpty && !trimmed.contains("$(")
    }

    // MARK: reading the answer

    /// {"state","line","updated_at"[,"season"][,"scene"][,"hide"][,"weather"][,"km"]}. Only a 200 with a state and a non-empty
    /// line (or hide: true) is used; everything else leaves the cache alone. Fields of an unexpected type
    /// are skipped one by one rather than failing the whole answer.
    static func parse(status: Int, body: Data) -> IslandWidgetAnswer {
        guard status == 200, let answer = try? JSONDecoder().decode(Body.self, from: body) else { return .unusable }
        if answer.hide == true { return .hidden }
        let line = (answer.line ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        guard let state = answer.state, !state.isEmpty, !line.isEmpty else { return .unusable }
        let weather = (answer.weather ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let season = (answer.season ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        let scene = (answer.scene ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        return .island(state: state, line: String(line.prefix(lineLimit)), weather: weather,
                       km: kmWords(number: answer.kmNumber, text: answer.kmText),
                       season: season.isEmpty ? nil : season, scene: scene.isEmpty ? nil : scene,
                       motion: motionWords(fx: answer.fx, hearts: answer.hearts, body: body))
    }

    private struct Body: Decodable {
        var state: String?
        var line: String?
        var hide: Bool?
        var weather: String?
        var kmNumber: Double?
        var kmText: String?
        var season: String?
        var scene: String?
        var fx: String?
        var hearts: Bool?

        private enum Key: String, CodingKey { case state, line, hide, weather, km, season, scene, fx, hearts }

        init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Key.self)
            state = try? c.decodeIfPresent(String.self, forKey: .state)
            line = try? c.decodeIfPresent(String.self, forKey: .line)
            hide = try? c.decodeIfPresent(Bool.self, forKey: .hide)
            weather = try? c.decodeIfPresent(String.self, forKey: .weather)
            kmNumber = try? c.decodeIfPresent(Double.self, forKey: .km)
            kmText = kmNumber == nil ? (try? c.decodeIfPresent(String.self, forKey: .km)) : nil
            season = try? c.decodeIfPresent(String.self, forKey: .season)
            scene = try? c.decodeIfPresent(String.self, forKey: .scene)
            fx = try? c.decodeIfPresent(String.self, forKey: .fx)
            hearts = try? c.decodeIfPresent(Bool.self, forKey: .hearts)
        }
    }

    /// fx, hearts and the "anim" object (re-encoded as JSON) from the answer; nil when it has none.
    /// A field of the wrong type is left out on its own.
    static func motionWords(fx: String?, hearts: Bool?, body: Data) -> IslandMotionWords? {
        var words = IslandMotionWords()
        let fx = (fx ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
        words.fx = fx.isEmpty ? nil : fx
        words.hearts = hearts
        if let object = (try? JSONSerialization.jsonObject(with: body)) as? [String: Any],
           let anim = object["anim"] as? [String: Any],
           let data = try? JSONSerialization.data(withJSONObject: anim, options: [.sortedKeys]),
           let text = String(data: data, encoding: .utf8) {
            words.anim = text
        }
        return words.isEmpty ? nil : words
    }

    /// 3.2 → "今天走了 3.2 km"; a string is shown as it came; nothing, under 0.05 or not finite → "".
    static func kmWords(number: Double?, text: String?) -> String {
        if let text { return text.trimmingCharacters(in: .whitespacesAndNewlines) }
        guard let km = number, km.isFinite, km >= 0.05 else { return "" }
        let rounded = (km * 10).rounded() / 10
        let words = rounded == rounded.rounded() ? String(Int(rounded)) : String(format: "%.1f", rounded)
        return "今天走了 \(words) km"
    }

    // MARK: deciding

    static func merge(previous: IslandWidgetSnapshot?, answer: IslandWidgetAnswer, now: Date) -> IslandWidgetSnapshot? {
        switch answer {
        case let .island(state, line, weather, km, season, scene, motion):
            return IslandWidgetSnapshot(state: state, line: line, weather: weather, km: km, heardAt: now,
                                        season: season, scene: scene, motion: motion)
        case .hidden:
            guard var kept = previous else {
                return IslandWidgetSnapshot(state: "calm", line: "", weather: "", km: "", heardAt: now)
            }
            kept.heardAt = now
            return kept
        case .unusable:
            return previous
        }
    }

    static func shown(_ snapshot: IslandWidgetSnapshot?, at now: Date) -> IslandWidgetShown {
        guard let snapshot, now.timeIntervalSince(snapshot.heardAt) <= staleAfter else {
            return IslandWidgetShown(state: snapshot?.state ?? "calm", line: staleLine, weather: "", km: "", stale: true,
                                     season: snapshot?.season, scene: snapshot?.scene, motion: snapshot?.motion)
        }
        return IslandWidgetShown(state: snapshot.state, line: snapshot.line, weather: snapshot.weather,
                                 km: snapshot.km, stale: false, season: snapshot.season,
                                 scene: snapshot.scene, motion: snapshot.motion)
    }

    /// Entries for one timeline: now, and the moment the answer turns two hours old if that comes before
    /// the next refresh, so the grey panda appears even when iOS is slow to ask again.
    static func entries(_ snapshot: IslandWidgetSnapshot?, now: Date) -> [(date: Date, shown: IslandWidgetShown)] {
        var result = [(date: now, shown: shown(snapshot, at: now))]
        if let snapshot, !result[0].shown.stale {
            let greyAt = snapshot.heardAt.addingTimeInterval(staleAfter + 1)
            if greyAt > now, greyAt < now.addingTimeInterval(refreshEvery) {
                result.append((date: greyAt, shown: shown(snapshot, at: greyAt)))
            }
        }
        return result
    }

    static func nextRefresh(after now: Date) -> Date { now.addingTimeInterval(refreshEvery) }

    // MARK: the extension's own cache

    static func load(_ defaults: UserDefaults = .standard) -> IslandWidgetSnapshot? {
        guard let data = defaults.data(forKey: cacheKey) else { return nil }
        return try? JSONDecoder().decode(IslandWidgetSnapshot.self, from: data)
    }

    static func save(_ snapshot: IslandWidgetSnapshot, _ defaults: UserDefaults = .standard) {
        if let data = try? JSONEncoder().encode(snapshot) { defaults.set(data, forKey: cacheKey) }
    }

    // MARK: the network

    @available(iOS 15.0, macOS 12.0, *)
    static func fetch(info: [String: Any], session: URLSession = .shared) async -> IslandWidgetAnswer {
        guard let request = request(info: info) else { return .unusable }
        do {
            let (data, response) = try await session.data(for: request)
            return parse(status: (response as? HTTPURLResponse)?.statusCode ?? 0, body: data)
        } catch {
            return .unusable
        }
    }

    /// Ask once, fold the answer into the cache, and return what to draw from.
    @available(iOS 15.0, macOS 12.0, *)
    static func refresh(info: [String: Any] = Bundle.main.infoDictionary ?? [:], now: Date = Date(),
                        defaults: UserDefaults = .standard) async -> IslandWidgetSnapshot? {
        let previous = load(defaults)
        let next = merge(previous: previous, answer: await fetch(info: info), now: now)
        if let next, next != previous { save(next, defaults) }
        return next
    }
}
