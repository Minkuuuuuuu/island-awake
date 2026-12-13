import Foundation

/// What one poll answer carries. Every key may be missing, and a key that does not decode is dropped on
/// its own, so a server-side mistake in one field never costs the others.
struct PollResponse: Decodable {
    let island: IslandInfo?
    let messages: [Message]?

    private enum CodingKeys: String, CodingKey { case island, messages }

    init(from decoder: Decoder) throws {
        let values = try decoder.container(keyedBy: CodingKeys.self)
        island = try? values.decodeIfPresent(IslandInfo.self, forKey: .island)
        messages = (try? values.decodeIfPresent([Lenient<Message>].self, forKey: .messages))?.compactMap(\.value)
    }
}

/// One element of a list that is skipped (nil) when it does not decode.
struct Lenient<T: Decodable>: Decodable {
    let value: T?
    init(from decoder: Decoder) throws { value = try? T(from: decoder) }
}

/// The panda's state and the island's line, decided on the server. `hide` ends the activity. The rest
/// is optional: `season` and `scene` pick the sky and the floor, `fx` the floating bits ("snow" … or
/// "none"), `hearts` the hearts, and `anim` the animation switches and nudges (kept as JSON words and read
/// by the extension, see Island/IslandMotion.swift).
struct IslandInfo: Decodable, Equatable {
    let state: String?
    let line: String?
    let hide: Bool?
    let season: String?
    let scene: String?
    let fx: String?
    let hearts: Bool?
    let anim: String?

    private enum Key: String, CodingKey { case state, line, hide, season, scene, fx, hearts, anim }

    /// Each field on its own: one of the wrong type is left out instead of losing the whole island.
    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Key.self)
        state = try? c.decodeIfPresent(String.self, forKey: .state)
        line = try? c.decodeIfPresent(String.self, forKey: .line)
        hide = try? c.decodeIfPresent(Bool.self, forKey: .hide)
        season = try? c.decodeIfPresent(String.self, forKey: .season)
        scene = try? c.decodeIfPresent(String.self, forKey: .scene)
        fx = try? c.decodeIfPresent(String.self, forKey: .fx)
        hearts = try? c.decodeIfPresent(Bool.self, forKey: .hearts)
        anim = (try? c.decodeIfPresent(JSONWords.self, forKey: .anim))?.flatMap { $0.objectText }
    }
}

/// Any JSON value, decoded only to be written back out as JSON text (the "anim" object).
enum JSONWords: Decodable {
    case null, bool(Bool), number(Double), string(String), array([JSONWords]), object([String: JSONWords])

    private struct Key: CodingKey {
        var stringValue: String
        var intValue: Int? { nil }
        init(stringValue: String) { self.stringValue = stringValue }
        init?(intValue: Int) { return nil }
    }

    init(from decoder: Decoder) throws {
        if let keyed = try? decoder.container(keyedBy: Key.self) {
            var out: [String: JSONWords] = [:]
            for key in keyed.allKeys { out[key.stringValue] = try keyed.decode(JSONWords.self, forKey: key) }
            self = .object(out)
            return
        }
        if var list = try? decoder.unkeyedContainer() {
            var out: [JSONWords] = []
            while !list.isAtEnd { out.append(try list.decode(JSONWords.self)) }
            self = .array(out)
            return
        }
        let single = try decoder.singleValueContainer()
        if single.decodeNil() { self = .null }
        else if let value = try? single.decode(Bool.self) { self = .bool(value) }
        else if let value = try? single.decode(Double.self) { self = .number(value) }
        else { self = .string(try single.decode(String.self)) }
    }

    var plain: Any {
        switch self {
        case .null: return NSNull()
        case let .bool(value): return value
        case let .number(value): return value
        case let .string(value): return value
        case let .array(values): return values.map(\.plain)
        case let .object(values): return values.mapValues(\.plain)
        }
    }

    /// The JSON text of an object; nil for anything else.
    var objectText: String? {
        guard case .object = self,
              let data = try? JSONSerialization.data(withJSONObject: plain, options: [.sortedKeys]) else { return nil }
        return String(data: data, encoding: .utf8)
    }
}

/// A message the server wants the phone to be told about. `id` is what de-duplicates it.
struct Message: Decodable, Equatable {
    let id: String
    let text: String
    let title: String?
}
