<!-- SPDX-License-Identifier: MIT -->
# Launcher tests

- `edge_gesture_test.swift`: the edge swipe classifier (`apps/Dine/Sources/Dine/EdgeGesture.swift`:
  strips, exclusion spans, axis, bindings, commit distances and speed). `tools/dine test unit`
  compiles both files with swiftc for this machine and runs the result
  (`tools/py/dine/test_edge_gesture.py`), so `EdgeGesture.swift` imports no UIKit.
- `window_queue_test.swift`: which event shows a window of Dine's (an app has stopped, isn't
  responding, Dine isn't responding), in what order they open, and when the last one quits Dine or comes back
  (`apps/Dine/Sources/Dine/WindowQueue.swift`), built the same way
  (`tools/py/dine/test_window_queue.py`). `CArtBridge/` gives it ATL's failure codes
  (`dine-atl/src/shared/failure.h`).

The launcher's UI on the phone (Add App's dialog, its swipes, the apps list, Dine's windows with given values and over apps that fail) is `tools/dine test
dine-ui`'s (`tools/py/dine/dineui.py`). Adding an app, the library database and the settings have no
test yet (:=general-todo::DINE-15=:).
