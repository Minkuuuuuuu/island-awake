#if canImport(ActivityKit)
import ActivityKit
import Foundation

/// The one Live Activity. No images ride in here (without App Groups the extension cannot read the
/// App's files): only names and one short line, far below ActivityKit's 4 KB limit. The pictures and the
/// animation fonts are compiled into the extension.
@available(iOS 16.1, *)
struct IslandAttributes: ActivityAttributes {
    struct ContentState: Codable, Hashable {
        /// One of PandaState's names (the App passes the server's name through PandaState(name:)).
        var state: String
        /// The line of the moment (≤ 30 characters).
        var line: String
        /// spring | summer | autumn | winter from the server; nil = the month on the phone.
        var season: String? = nil
        /// The scene from the server (IslandScene); nil = the extension works it out.
        var scene: String? = nil
        /// The floating bits ("snow" … or "none"; nil = by the scene), the hearts (nil = by the state)
        /// and the server's animation switches and nudges as JSON words (nil = the defaults). All optional,
        /// so a state saved by an older build still decodes.
        var fx: String? = nil
        var hearts: Bool? = nil
        var anim: String? = nil
    }
}

enum IslandWords {
    /// Shown by the extension once the activity passed its staleDate: the App stopped answering.
    static let stale = "后台掉了，点开 App 看看"
    /// A small name over the line on the open island and the lock-screen card (for example your AI's
    /// name). Empty: no name, only the line.
    static let speaker = ""
}
#endif
