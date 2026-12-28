// SPDX-License-Identifier: MIT
// Compiled with apps/Dine/Sources/Dine/WindowQueue.swift by tools/py/dine/test_window_queue.py.
import CArtBridge
import Foundation

typealias Queue = WindowQueue<String>

@main
struct WindowQueueTest {
    static func main() {
        var failures = 0
        func expect<T: Equatable>(_ what: String, _ got: T, _ want: T) {
            guard got != want else { return }
            print("FAIL \(what): \(got), want \(want)")
            failures += 1
        }

        // each event: in front in a dev build, in the back there, then both in a release build
        let everywhere = [true, true, true, true], inFrontOnly = [true, false, true, false]
        let devOnly = [true, true, false, false], nowhere = [false, false, false, false]
        let table: [(String, WindowEvent, [Bool])] = [
            ("A01", .failed(ATL_FAILURE_EXCEPTION), everywhere),
            ("A02", .failed(ATL_FAILURE_OUT_OF_MEMORY), inFrontOnly),
            ("A03", .failed(ATL_FAILURE_OWN_HANDLER), devOnly),
            ("A04", .failed(ATL_FAILURE_JNI), everywhere),
            ("A05", .failed(ATL_FAILURE_REFERENCES), everywhere),
            ("A06", .failed(ATL_FAILURE_FINALIZER), everywhere),
            ("A07", .failed(ATL_FAILURE_HUNG), nowhere),
            ("A08", .failed(ATL_FAILURE_START_HUNG), nowhere),
            ("A09", .failed(ATL_FAILURE_NO_NATIVE_CODE), everywhere),
            ("A10", .failed(ATL_FAILURE_NO_START), everywhere),
            ("D02", .failed(ATL_FAILURE_OUTSIDE_APPS), everywhere),
            ("D03", .failed(ATL_FAILURE_NO_VM), everywhere),
            ("hung", .hung, inFrontOnly),
            ("the VM stuck", .vmStuck, everywhere),
        ]
        for (what, event, want) in table {
            let got = [(true, true), (false, true), (true, false), (false, false)].map { inFront, devBuild in
                WindowPolicy.shows(event, inFront: inFront, devBuild: devBuild)
            }
            expect(what, got, want)
        }

        func queue(_ keys: Queue.Key...) -> Queue {
            var queue = Queue()
            for key in keys { queue.add(key, "\(key)") }
            return queue
        }
        func keys(_ queue: Queue) -> [Queue.Key] { queue.entries.map(\.key) }

        expect("nothing open", queue().open == nil, true)
        expect("the order they came", keys(queue(.failed(app: "a"), .hung(app: "b"), .failedOutsideApps)),
               [.failed(app: "a"), .hung(app: "b"), .failedOutsideApps])
        expect("the first is open", queue(.failed(app: "a"), .failed(app: "b")).open?.key, .failed(app: "a"))

        var twice = Queue()
        expect("an app's first crash", twice.add(.failed(app: "a"), "first"), true)
        expect("its second crash", twice.add(.failed(app: "a"), "second"), false)
        expect("the first crash stays", twice.entries.map(\.content), ["first"])
        expect("a second failure outside the apps", keys(queue(.failedOutsideApps, .failedOutsideApps)), [.failedOutsideApps])

        expect("no VM, told by each start", keys(queue(.noVM, .noVM, .failedOutsideApps)), [.noVM, .failedOutsideApps])

        expect("another app's question stays", keys(queue(.hung(app: "a"), .failed(app: "b"))),
               [.hung(app: "a"), .failed(app: "b")])

        var stuck = queue(.failed(app: "a"), .hung(app: "b"), .vmStuck)
        expect("the stuck window goes first", keys(stuck), [.vmStuck, .failed(app: "a"), .hung(app: "b")])
        stuck.remove(.vmStuck)
        expect("the open one comes back", stuck.open?.key, .failed(app: "a"))
        stuck.remove(.hung(app: "b"))
        expect("a waiting question taken back, the open crash stays", keys(stuck), [.failed(app: "a")])
        stuck.add(.hung(app: "b"), "again")
        expect("a question behind the open crash", keys(stuck), [.failed(app: "a"), .hung(app: "b")])
        stuck.remove(.hung(app: "b"))
        stuck.remove(.hung(app: "a"))
        expect("one that isn't there", keys(stuck), [.failed(app: "a")])

        // each tick: whether it counts and the window is open
        func steps(_ count: inout StuckCount, _ ticks: [(Bool, Bool)]) -> [StuckCount.Step] {
            ticks.map { count.tick(counts: $0, isOpen: $1) }
        }
        let open = (true, true), waiting = (true, false), uncounted = (false, true)
        var count = StuckCount(limit: 3)
        expect("no answer", steps(&count, [open, open, open]), [.none, .none, .quit])
        count = StuckCount(limit: 3)
        expect("time that doesn't count", steps(&count, [open, uncounted, uncounted, open, uncounted, open]),
               [.none, .none, .none, .none, .none, .quit])
        count = StuckCount(limit: 3)
        _ = steps(&count, [open, open])
        count.restart()
        expect("Wait, and no answer again", steps(&count, [waiting, waiting, waiting, open, open, open]),
               [.none, .none, .open, .none, .none, .quit])

        if failures > 0 { exit(1) }
        print("windows ok")
    }
}
