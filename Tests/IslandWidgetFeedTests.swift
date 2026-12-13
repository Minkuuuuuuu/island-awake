import Foundation

@main
enum IslandWidgetFeedTests {
    static func body(_ text: String) -> Data { Data(text.utf8) }

    static func main() {
        // Asking: the address comes from IslandWidgetURL (http or https); headers from IslandWidgetHeaders,
        // empty and unexpanded values dropped; no address means no request.
        let asked = IslandWidgetFeed.request(info: ["IslandWidgetURL": "http://192.168.1.2:8787/widget"])
        precondition(asked?.url?.absoluteString == "http://192.168.1.2:8787/widget")
        precondition(asked?.httpMethod == "GET")
        precondition(asked?.value(forHTTPHeaderField: "Accept") == "application/json")
        let withHeaders = IslandWidgetFeed.request(info: ["IslandWidgetURL": "https://example.org/widget",
                                                          "IslandWidgetHeaders": ["X-Demo-Token": "t1", "X-Empty": "  ",
                                                                                  "X-Unset": "$(SOME_SETTING)"]])
        precondition(withHeaders?.url?.host == "example.org")
        precondition(withHeaders?.value(forHTTPHeaderField: "X-Demo-Token") == "t1")
        precondition(withHeaders?.value(forHTTPHeaderField: "X-Empty") == nil)
        precondition(withHeaders?.value(forHTTPHeaderField: "X-Unset") == nil)
        precondition(IslandWidgetFeed.request(info: [:]) == nil)
        precondition(IslandWidgetFeed.request(info: ["IslandWidgetURL": "$(WIDGET_URL)"]) == nil)
        precondition(IslandWidgetFeed.request(info: ["IslandWidgetURL": "ftp://example.org/widget"]) == nil)

        // Reading: only a 200 with a state and a line counts; hide keeps the last one.
        let ok = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"missing","line":"想你了","updated_at":"2026-12-10T10:00:03+08:00"}"#))
        precondition(ok == .island(state: "missing", line: "想你了", weather: "", km: ""))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"calm","line":"在呢","hide":true}"#)) == .hidden)
        precondition(IslandWidgetFeed.parse(status: 403, body: body(#"{"state":"calm","line":"在呢"}"#)) == .unusable)
        precondition(IslandWidgetFeed.parse(status: 503, body: body("")) == .unusable)
        precondition(IslandWidgetFeed.parse(status: 200, body: body("<html>login</html>")) == .unusable)
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"calm","line":"   "}"#)) == .unusable)
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"line":"在呢"}"#)) == .unusable)
        let long = String(repeating: "长", count: 40)
        if case let .island(_, line, _, _, _, _, _) = IslandWidgetFeed.parse(status: 200, body: body("{\"state\":\"calm\",\"line\":\"\(long)\"}")) {
            precondition(line.count == IslandWidgetFeed.lineLimit)
        } else { preconditionFailure("a long line is cut, not dropped") }
        // Optional extras: weather as words, km as a number or words; a wrong type drops only that field.
        let extras = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","weather":"多云 14°","km":3.24}"#))
        precondition(extras == .island(state: "happy", line: "好", weather: "多云 14°", km: "今天走了 3.2 km"))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","km":1}"#))
                     == .island(state: "happy", line: "好", weather: "", km: "今天走了 1 km"))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","km":"6 公里"}"#))
                     == .island(state: "happy", line: "好", weather: "", km: "6 公里"))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","km":0,"weather":{"t":1}}"#))
                     == .island(state: "happy", line: "好", weather: "", km: ""))

        // build 31: the optional season rides along; empty or a wrong type is left out (nil = by the month).
        let seasoned = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"garden","line":"在院子里浇水。","season":"winter"}"#))
        precondition(seasoned == .island(state: "garden", line: "在院子里浇水。", weather: "", km: "", season: "winter"))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","season":3}"#))
                     == .island(state: "happy", line: "好", weather: "", km: ""))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","season":" "}"#))
                     == .island(state: "happy", line: "好", weather: "", km: ""))
        let t9 = Date(timeIntervalSince1970: 1_800_000_000)
        let kept = IslandWidgetFeed.merge(previous: nil, answer: seasoned, now: t9)
        precondition(kept?.season == "winter")
        precondition(IslandWidgetFeed.shown(kept, at: t9).season == "winter")
        precondition(IslandWidgetFeed.shown(kept, at: t9.addingTimeInterval(7_201)).season == "winter")
        // build 32: the optional scene rides along the same way.
        let scened = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"下雪也高兴。","season":"winter","scene":"snow"}"#))
        precondition(scened == .island(state: "happy", line: "下雪也高兴。", weather: "", km: "", season: "winter", scene: "snow"))
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","scene":["night"]}"#))
                     == .island(state: "happy", line: "好", weather: "", km: ""))
        let snowy = IslandWidgetFeed.merge(previous: nil, answer: scened, now: t9)
        precondition(snowy?.scene == "snow" && IslandWidgetFeed.shown(snowy, at: t9).scene == "snow")
        precondition(IslandWidgetFeed.shown(snowy, at: t9.addingTimeInterval(7_201)).scene == "snow")
        // build 33: fx, hearts and anim ride along; anim is kept as JSON words; wrong types drop alone.
        let moving = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"missing","line":"想你了","fx":"petals","hearts":true,"anim":{"panda":true,"fx_widget":false,"offsets":{"widget_panda":{"dx":0,"dy":-2,"scale":1.0}}}}"#))
        if case let .island(_, _, _, _, _, _, motion?) = moving {
            precondition(motion.fx == "petals" && motion.hearts == true)
            let anim = (try? JSONSerialization.jsonObject(with: Data((motion.anim ?? "").utf8))) as? [String: Any]
            precondition(anim?["fx_widget"] as? Bool == false && anim?["offsets"] != nil)
        } else { preconditionFailure("fx, hearts and anim are kept") }
        precondition(IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","fx":3,"hearts":"yes","anim":[1]}"#))
                     == .island(state: "happy", line: "好", weather: "", km: ""))
        let none = IslandWidgetFeed.parse(status: 200, body: body(#"{"state":"happy","line":"好","fx":"none"}"#))
        precondition(none == .island(state: "happy", line: "好", weather: "", km: "", motion: IslandMotionWords(fx: "none")))
        let carried = IslandWidgetFeed.merge(previous: nil, answer: moving, now: t9)
        precondition(carried?.motion?.fx == "petals" && IslandWidgetFeed.shown(carried, at: t9).motion?.hearts == true)
        // A build 30 cache (no season key) still loads.
        let old = Data(#"{"state":"winter","line":"在呢","weather":"","km":"","heardAt":0}"#.utf8)
        precondition((try? JSONDecoder().decode(IslandWidgetSnapshot.self, from: old))?.season == nil)
        precondition((try? JSONDecoder().decode(IslandWidgetSnapshot.self, from: old))?.state == "winter")

        // Deciding: an answer replaces the cache, hide refreshes only the clock, a failure keeps it.
        let t0 = Date(timeIntervalSince1970: 1_800_000_000)
        let first = IslandWidgetFeed.merge(previous: nil, answer: ok, now: t0)
        precondition(first == IslandWidgetSnapshot(state: "missing", line: "想你了", weather: "", km: "", heardAt: t0))
        let later = t0.addingTimeInterval(3_600)
        precondition(IslandWidgetFeed.merge(previous: first, answer: .unusable, now: later) == first)
        precondition(IslandWidgetFeed.merge(previous: first, answer: .hidden, now: later)?.heardAt == later)
        precondition(IslandWidgetFeed.merge(previous: first, answer: .hidden, now: later)?.line == "想你了")
        precondition(IslandWidgetFeed.merge(previous: nil, answer: .hidden, now: later)?.line == "")
        precondition(IslandWidgetFeed.merge(previous: nil, answer: .unusable, now: later) == nil)

        // Showing: fresh for two hours, then the grey branch keeps its state and says so.
        precondition(IslandWidgetFeed.shown(first, at: t0.addingTimeInterval(7_200)).stale == false)
        let grey = IslandWidgetFeed.shown(first, at: t0.addingTimeInterval(7_201))
        precondition(grey == IslandWidgetShown(state: "missing", line: IslandWidgetFeed.staleLine, weather: "", km: "", stale: true))
        precondition(IslandWidgetFeed.shown(nil, at: t0).stale)
        precondition(IslandWidgetFeed.shown(nil, at: t0).state == "calm")

        // Timeline: a grey entry is added only when the two hours run out before the next refresh.
        precondition(IslandWidgetFeed.entries(first, now: t0).count == 1)
        let nearly = IslandWidgetFeed.entries(first, now: t0.addingTimeInterval(7_000))
        precondition(nearly.count == 2 && nearly[1].shown.stale && !nearly[0].shown.stale)
        precondition(nearly[1].date > t0.addingTimeInterval(7_200))
        precondition(IslandWidgetFeed.entries(first, now: t0.addingTimeInterval(9_000)).count == 1)
        precondition(IslandWidgetFeed.nextRefresh(after: t0) == t0.addingTimeInterval(1_800))

        // The extension's own cache round-trips.
        let defaults = UserDefaults(suiteName: "island-awake.widget.tests")!
        defaults.removeObject(forKey: IslandWidgetFeed.cacheKey)
        precondition(IslandWidgetFeed.load(defaults) == nil)
        IslandWidgetFeed.save(first!, defaults)
        precondition(IslandWidgetFeed.load(defaults) == first)
        defaults.removeObject(forKey: IslandWidgetFeed.cacheKey)

        print("island widget feed checks passed")
    }
}
