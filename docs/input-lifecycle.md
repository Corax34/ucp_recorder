# Live input ownership

Recorder exposes `inputStateVersion == 1`, `getInputState()` and
`observeInputTransitions(callback)` to other modules. This interface does not
change the replay format or submit any commands.

`getInputState()` is synchronous and read-only. It returns
`{version=1, generation=integer, blocked=boolean, replayViewReady=boolean, mode, status}`.
Before startup completes it is blocked. Observers may subscribe during module enable
without forcing a load order. It remains blocked on disabled or failed startup.
Consumers must recheck immediately before native dispatch, reject unavailable or
unrecognized data, and cancel pending gestures when generation changes.

Ordinary idle and recording sessions permit live input. During playback,
`blocked` stays true. `replayViewReady` permits presentation-only input on a
loaded replay, including paused and completed replays. It is false during
startup, world transitions, loading and playback failure. Consumers still check
the native screen, text, modal, focus and synchronization state before dispatch.

Observers run synchronously before and after world transitions, with generation
already advanced. Before callbacks run, live input is blocked. Callbacks may only
cancel their own local input: do not advance, pause, load or change Recorder's
world. A returned function unsubscribes. Observer failure aborts the transition
and leaves input blocked; all other observers still receive cancellation.

The existing session start/reset, ordinary-load and snapshot-seek owners invoke
these boundaries. Nested reset/load stays blocked throughout; no tick polling or
additional native hooks are installed. A failed transition stays blocked for the
rest of the launch because its world is uncertain.

Custom Hotkeys consumes this interface using its existing UCP Lua bridge. Native
integration and two-PC acceptance must be reported separately from component tests.
