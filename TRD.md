# FaceWah technical requirements document

Draft 1.0 · Python prototype · 17 December 2026

## 1. Product and scope

A guitarist wearing no special equipment can sweep a wah in Logic by silently opening and closing their mouth while both hands remain on the guitar. Closed lips correspond to heel down, a comfortable opening to toe down. Intermediate positions must be playable and sustained. The performer can look down at the fretboard briefly without a sudden sweep.

FaceWah sends MIDI only. The guitar, audio interface, monitoring, plug-ins, automation and audio buffer remain under Logic's control. Version 1 supports one seated performer, one camera and one continuous controller. Other gestures, audio processing, plug-in development, automatic Logic configuration and distribution outside this Mac are out of scope.

## 2. Target and technology decisions

Observed host is Apple Silicon, macOS 15.0.1, Logic Pro X 10.4.8 and Python 3.12.8. Confirm native arm64 execution before installing packages. Hardware performance and Logic mapping remain unverified.

| Layer | Proposed implementation | Responsibility |
|---|---|---|
| Runtime | CPython 3.12 in .venv | Isolate dependencies |
| Capture | OpenCV with AVFoundation | Select camera, request 640 × 480 at 30 fps, report actual format |
| Tracking | MediaPipe Tasks Face Landmarker with local .task model | Single face, VIDEO mode, timestamped RGB frames |
| Signal | Python math and NumPy | Lip geometry, robust calibration, filtering |
| Output | python-rtmidi with CoreMIDI | Virtual MIDI source named FaceWah |
| Desktop | PySide6 | Controls, preview, system tray, status |
| Tests | pytest and fake clock, tracker and MIDI sink | Deterministic tests without hardware |

Python coordinates compiled camera, inference and MIDI libraries. Keeping audio outside the process allows the team to evaluate Python against measured control latency before considering native code.

Create the environment with `python3 -m venv .venv`. Verify compatible wheels together, select only one OpenCV package, lock exact versions and hashes, and record the model URL, license, version and SHA-256. Verify the model during setup. Run offline thereafter. Missing or corrupt assets must produce a setup error. Planned entry point is `.venv/bin/python -m facewah`.

## 3. First session and Logic integration

1. Launch FaceWah with transmission off. Select a camera and start preview. Explain camera access before the macOS prompt. For development the launching terminal or IDE may require permission.
2. Create the virtual source before opening Logic. Show its name and connection status. A successful port creation cannot confirm Logic is receiving it.
3. In Logic, use a test project with a monitored guitar track. Insert Pedalboard, choose a manual wah, and verify that dragging its position sweeps the sound. Start before the amp simulation. Assign position to Macro A if direct assignment is unavailable.
4. Move the target control, open Controller Assignments in Learn mode (default Command-L), and press Send Test in FaceWah. Emit CC values 32, 96 and 64 at 250 ms intervals on the selected route. Exit Learn mode. Verify absolute 0–127 scaling and the intended track. Check for unintended volume or instrument changes.
5. Calibrate, enable transmission and play. Verify with the app minimized. Optionally record plug-in automation in Touch mode, return to Read and pause FaceWah for playback. Verify playback separately.
6. If the source is invisible, check Logic MIDI inputs and reopen Logic after saving work. Offer an existing MIDI output such as an enabled IAC bus as a manual fallback. Send to only one destination. Never enable an IAC bus automatically.

Apple's linked guide covers a later Logic release. Confirm the exact pedal, parameter, Learn behavior and macro availability on 10.4.8 in the first integration test. If necessary, test another manually controllable wah filter. Record the working configuration in the README.

## 4. Runtime design

Camera worker → latest frame → inference worker → latest measurement → controller → MIDI sink.

- Stamp frames at capture with a monotonic clock. Use strictly increasing milliseconds for MediaPipe. Convert BGR to RGB. Mirror only the displayed preview.
- Keep one pending frame and one latest result. Replace stale work instead of accumulating a queue. Run synchronous detection on the inference worker. Start detection, presence and tracking thresholds at 0.5.
- Run controller and watchdog independently of inference, checking every 10 ms. Serialize all MIDI writes there. Pass immutable settings snapshots between threads. Discard results from prior camera sessions or older than 150 ms.
- Keep Qt on the main thread. Refresh meters at up to 30 Hz and preview at 15 Hz. Disable preview rendering when hidden. Continue tracking while minimized.
- On stop or quit, cancel tests, stop sends, release camera and model, join workers and close MIDI. On wake, reopen devices in paused mode.

## 5. Mouth signal and calibration

Use inner lip landmarks 13 and 14 and outer eye corners 33 and 263 for the selected model. Confirm indices visually with a debug overlay before tuning. Convert normalized coordinates to pixels using frame width and height. Compute Euclidean lip gap divided by eye span to reduce sensitivity to camera distance and head roll. Reject absent faces, nonfinite coordinates and eye spans under 40 pixels. Extreme head turns and another person entering the frame can cause unreliable control.

Calibration pauses live MIDI. Prompt the player to sit in playing position, relax with lips closed, then open as far as feels comfortable during a song. For each pose allow 1 second to settle and sample for 2 seconds. Require at least 30 valid frames per pose. Use medians C and O. Require O − C ≥ 0.04 and greater than six times the larger within-pose median absolute deviation. On failure explain how to retry and retain the previous profile. Save only after both stages pass.

For each valid measurement r, use the following mapping. Clamp limits values to [0, 1]. Time units are milliseconds.

```text
x = clamp((r - C) / (O - C))
u = clamp((x - dead_zone) / (1 - 2 * dead_zone))
target = u ** gamma
alpha = 1 if tau == 0 else 1 - exp(-dt / tau)
filtered = filtered + alpha * (target - filtered)
position = 1 - filtered if inverted else filtered
cc = round(low + position * (high - low))
```

Initialize filtered from the first target on enable. Update on fresh samples only. Use elapsed sample time for dt. Lower gamma gives more sweep with small openings. Snap to the exact endpoint when within one MIDI step of a fully closed or open target.

## 6. Controls and MIDI contract

| Setting | Default | Allowed |
|---|---|---|
| Channel | 1 | 1–16 |
| Controller | 20 | 0–119, warn for common assigned controls including CC11 expression |
| Output range | 0–127 | Integers with low < high |
| Dead zone per end | 5% | 0–20% |
| Sensitivity exponent | 1.0 | 0.4–2.5 |
| Smoothing time constant | 30 ms | 0–150 ms |
| Invert | Off | On or off |
| Low latency preset | Off | Sets smoothing to 10 ms |
| Preview | On | On or off |

Use CC20 initially to reduce conflicts with expression control. Send three bytes [0xB0 + channel − 1, controller, cc]. Limit to 60 messages per second, coalescing to the newest value. Send the first value, then changes of at least two steps from the last sent value or any changed endpoint. Suppress duplicates. Route changes pause output and require explicit re-enable.

Show camera selector, optional mirrored preview with lip markers, normalized openness, last transmitted value, tracking state, frame rate, source, channel and CC. Provide Start/Stop Camera, Calibrate, Send Test, Enable/Pause MIDI, Reset Settings and Quit. Tray menu must expose Pause and Quit. Pause freezes the last Logic position. It does not bypass the audio effect. Send Test is available only while paused and is the sole exception to paused silence.

## 7. Failure behavior and privacy

- Start paused on every launch. Enable requires a valid calibration for the camera, fresh tracking and a working port.
- After 150 ms without a valid sample, indicate tracking loss and hold the last value without sends. After three consecutive valid frames, interpolate from the held position to the current target over 150 ms before resuming normal filtering. After 3 seconds of loss, pause until manually enabled.
- On camera denial, busy device or disconnect, pause and show the specific recovery action. On MIDI failure, stop sends, show the error and offer Retry. Never silently reroute.
- Store versioned settings and per-camera calibration in ~/Library/Application Support/FaceWah/settings.json using atomic writes. Validate on load. Ignore malformed profiles and offer recalibration. Changing camera invalidates the active profile until a matching one loads.
- Process frames in memory. No frame, landmark or audio recording, telemetry or runtime network calls. Diagnostics contain only timing, counters and device errors. Stopping the camera releases access even if the tray remains active.

## 8. Acceptance tests and performance targets

These are proposed release gates, not measured results. Test on the target Mac with Logic actively monitoring guitar.

| Test | Pass condition |
|---|---|
| Mapping | With defaults, C, midpoint and O settle at 0, 64 and 127. Inversion swaps endpoints. Outliers clamp. |
| Calibration | Reject insufficient samples and indistinguishable poses. Restore valid calibration after restart. |
| Musical range | Ten comfortable sweeps reach ≤5 and ≥122 each time. Sustained relaxed lips stay within three steps for 5 seconds. |
| Responsiveness | At least 24 valid updates/s under steady lighting. Capture timestamp to MIDI write p95 ≤50 ms across 60 seconds of motion. |
| Physical response | Target ≤100 ms median from visible opening onset to audible filter movement across 20 trials. Use synchronized external video and audio with consent. |
| MIDI | Verify exact bytes, rate limit, duplicates, pause, test sequence and route changes with a fake sink and a MIDI monitor. |
| Tracking loss | Cover camera briefly and then for 4 seconds. Verify hold, smooth recovery and manual restart respectively. |
| Logic | Test sweep and live mouth movement control only the selected wah. Confirm minimized operation and document automation results. |
| Endurance | Run 30 minutes with Logic. No growing backlog, crashes, stuck camera access after quit or audible dropouts attributable to FaceWah. |

Software timing excludes camera exposure, driver buffering, time to reach the filtered target and Logic audio latency. Report both measurements separately. If timing fails, profile capture buffering, inference and rendering before reducing smoothing or changing languages.

## 9. Delivery sequence

1. **Prove routing.** Build a Python test sender and verify the manual wah sweep in Logic 10.4.8. Resolve mapping before building the UI.
2. **Prove playability.** Add tracking, calibration, mapping and loss handling. Run deterministic tests and play a guitar passage at several tempos.
3. **Build the desktop controls.** Add preview, tray, persistence, recovery and offline setup. Run acceptance tests and document actual values.
4. **Prepare local release.** Deliver source, locked dependencies, model setup, launch instructions, Logic mapping guide and test report. A standalone signed app is optional future work.

## References

- [Google Face Landmarker Python guide](https://developers.google.com/edge/mediapipe/solutions/vision/face_landmarker/python)
- [MediaPipe package and platform wheels](https://pypi.org/project/mediapipe/)
- [python-rtmidi virtual output example](https://spotlightkid.github.io/python-rtmidi/readme.html)
- [Apple Pedalboard macro controls](https://support.apple.com/en-mide/guide/logicpro/lgcef14a3ae2/10.7/mac/11.0)
