import Foundation

@main
struct PollModelsTests {
    static func main() throws {
        let full = #"{"island":{"state":"happy","line":"在呢。","hide":false},"messages":[{"id":"m1","text":"hello","title":"demo"},{"id":7}]}"#
        let answer = try JSONDecoder().decode(PollResponse.self, from: Data(full.utf8))
        precondition(answer.island?.state == "happy" && answer.island?.line == "在呢。")
        precondition(answer.messages?.count == 1, "a malformed message is skipped alone")
        precondition(answer.messages?.first?.title == "demo")

        let broken = #"{"island":"oops","messages":{"x":1}}"#
        let survived = try JSONDecoder().decode(PollResponse.self, from: Data(broken.utf8))
        precondition(survived.island == nil && survived.messages == nil, "broken keys are dropped, decoding still succeeds")

        // The optional island fields: season, scene, fx, hearts, and anim kept as JSON words; one of the
        // wrong type is dropped on its own and the island stays.
        let moving = #"{"island":{"state":"missing","line":"想你了","season":"spring","scene":"spring","fx":"petals","hearts":true,"anim":{"panda":true,"fx_lock":false,"offsets":{"lock_panda":{"dx":1.5,"dy":-2,"scale":1}}}}}"#
        let animated = try JSONDecoder().decode(PollResponse.self, from: Data(moving.utf8)).island
        precondition(animated?.fx == "petals" && animated?.hearts == true && animated?.scene == "spring" && animated?.season == "spring")
        let animObject = (try? JSONSerialization.jsonObject(with: Data((animated?.anim ?? "").utf8))) as? [String: Any]
        precondition(animObject?["fx_lock"] as? Bool == false && animObject?["offsets"] is [String: Any], "anim kept as JSON")
        let odd = #"{"island":{"state":"happy","line":"好","fx":7,"hearts":"yes","anim":[1,2],"scene":{}}}"#
        let oddIsland = try JSONDecoder().decode(PollResponse.self, from: Data(odd.utf8)).island
        precondition(oddIsland?.state == "happy" && oddIsland?.fx == nil && oddIsland?.hearts == nil
                     && oddIsland?.anim == nil && oddIsland?.scene == nil)

        let empty = try JSONDecoder().decode(PollResponse.self, from: Data("{}".utf8))
        precondition(empty.island == nil && empty.messages == nil)
        print("Poll answer decoding: passed")
    }
}
