# FaceWah 🎸

I didn’t have a wah pedal, so I thought… what if **I** was the wah pedal?

[▶ Watch me play it on LinkedIn](https://www.linkedin.com/feed/update/urn:li:activity:7539388901904424960/)

FaceWah watches how far I open my mouth and moves the wah pedal in Logic Pro X. Close my mouth and the pedal goes heel down. Open wide and it goes toe down. I can hold a note and slowly shape the sound just by mouthing “wah.”

Turns out all those guitar faces were good for something.

## How it works

The camera tracks the gap between your lips. FaceWah divides that by the distance between your eyes so leaning toward the camera doesn’t suddenly crank the wah. It uses your closed and open positions to turn that measurement into a MIDI value from 0 to 127.

```text
Your face → camera → FaceWah → MIDI CC20 → Logic’s wah pedal
Your guitar → audio interface → Logic’s guitar track → headphones
```

FaceWah only sends MIDI. Logic handles the sound. The camera frames stay in memory on your Mac, and you can play offline after setup.

## Get it running

I built and tested this on an Apple Silicon Mac with macOS 15, Python 3.12 and Logic Pro X 10.4.8. You’ll need a camera, a way to plug in your guitar, and Python available as `python3.12`.

```sh
git clone https://github.com/Debjit0/facewah.git
cd facewah
bash scripts/setup.sh
./FaceWah.command
```

Setup creates a virtual environment, installs the Python packages and downloads Google’s MediaPipe Face Landmarker model. It checks the model’s SHA-256 before using it. Next time, just double-click **FaceWah.command** and leave Terminal open.

## Teach Logic the trick

You can do this part with the camera off.

1. Open FaceWah first. Leave it paused on **FaceWah · virtual**, channel **1**, CC **20**.
2. In Logic, select your guitar track, choose your audio interface input and click the orange **I** for input monitoring.
3. Add **Audio FX → Amps and Pedals → Pedalboard**. Drop in a manual wah and drag the big black treadle. You should hear the sweep.
4. Press **⌘L** to open Controller Assignments. Check that **Learn** is on and drag the treadle again if needed. You want **Pedalboard → Pedal Position**.
5. In FaceWah, click **Send test**. Logic should learn **Control Change Ch 1, 20**. Turn Learn off.
6. Keep the guitar track selected. Watch the pedal LEDs while clicking **Send test** again. It moves through 25%, 75% and 50% in half a second.

On older Logic versions, if ⌘L does nothing, open **Settings → Advanced**, enable **Show Advanced Tools** and **Control Surfaces**, then try **Logic Pro X → Control Surfaces → Controller Assignments**. The USB controller list can stay empty.

## Now make a face

Click **Start camera** and allow camera access. Sit where you normally play and click **Calibrate**. Keep your lips relaxed and closed for three seconds, then open comfortably for three seconds. Go easy on your jaw. You’ll be doing this for the whole solo.

Check the meter, click **Enable MIDI** and play. You can minimize FaceWah once you’re happy with the response.

| If you notice… | Try this |
| --- | --- |
| The wah feels late | Set **Smooth ms** to 5 or 0. Try a 64-sample audio buffer in Logic if the guitar itself feels late. |
| The pedal jitters | Raise **Smooth ms** to 15–30. |
| You have to open too wide | Recalibrate with a smaller opening or lower **Gamma** to 0.8. |
| It moves backwards | Check **Invert**. |
| Tracking stops | Face the camera and re-enable MIDI. Three seconds without a face pauses output. |

Changing the response controls pauses MIDI. Click **Enable MIDI** again. **Pause** holds the last position. To turn off the sound of the wah, bypass the pedal in Logic.

## Record your guitar faces

Set the guitar track’s automation mode to **Latch** and record. You can also play back an existing guitar take and perform just the wah. Latch can overwrite earlier moves, so switch back to **Read** when you stop. Pause FaceWah before listening back.

Press **A** and choose **Pedalboard → Pedal Position** to edit the curve. This captures plug-in automation rather than a separate MIDI clip.

## Under the hood

- [Camera and landmarks](facewah/camera.py) — OpenCV and MediaPipe
- [Calibration and smoothing](facewah/signal.py) — the mouth-to-pedal maths
- [MIDI output](facewah/midi.py) — python-rtmidi and CoreMIDI
- [Tracking overlay](facewah/hud.py) and [desktop controls](facewah/__main__.py) — PySide6
- [Original technical plan](TRD.md) — design goals and hardware checks

Run the tests without a camera or guitar using `.venv/bin/python -m unittest discover -s tests`.
