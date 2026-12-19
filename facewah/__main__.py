import json
from pathlib import Path
from time import monotonic

import rtmidi
from PySide6.QtCore import Qt, QTimer, Signal
from .hud import render
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QProgressBar,
    QGridLayout, QPushButton, QDoubleSpinBox, QSpinBox, QCheckBox, QComboBox,
    QSystemTrayIcon, QMenu, QStyle)

from .camera import Camera
from .midi import Output
from .signal import Filter, calibrate, target

FILE = Path.home() / 'Library/Application Support/FaceWah/settings.json'
FIELDS = {
    'Camera': (0, 15, 0), 'Channel': (1, 16, 1), 'CC': (0, 119, 20),
    'Low': (0, 126, 0), 'High': (1, 127, 127), 'Dead zone %': (0, 20, 5),
    'Gamma': (.4, 2.5, 1.), 'Smooth ms': (0, 150, 10)
}


class Window(QWidget):
    measurement_ready = Signal()
    camera = output = calibration = test = None
    live = False
    valid = seen = preview_time = 0

    def __init__(self):
        super().__init__()
        self.setWindowTitle('FaceWah')
        self.setMinimumWidth(540)
        layout = QGridLayout(self)
        layout.setSpacing(10)
        layout.setContentsMargins(22, 20, 22, 20)
        def add(widget, row, column=0, span=4):
            layout.addWidget(widget, row, column, 1, span)
            return widget

        add(QLabel('<h2>FaceWah</h2>'), 0, 0, 2)
        self.state = add(QLabel('PAUSED'), 0, 2, 2)
        self.video = add(QLabel('Camera off · Video stays on this Mac'), 1)
        self.video.setAlignment(Qt.AlignCenter)
        self.video.setFixedHeight(min(324, max(190, QApplication.primaryScreen().availableGeometry().height()-530)))
        self.video.setStyleSheet('background:#101318;border-radius:12px')
        self.meter = add(QProgressBar(), 2)
        self.meter.setValue(0)
        self.info = add(QLabel('Start camera or send a MIDI test.'), 3)
        self.note = add(QLabel('Allow camera access when prompted.'), 4)
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        self.note.setStyleSheet('color:#79e6bf')
        self.fields = {}
        self.profiles = {}
        for i, (name, (lo, hi, default)) in enumerate(FIELDS.items()):
            row, col = 5+i//2, 2*(i%2)
            add(QLabel(name), row, col, 1)
            box = add(QDoubleSpinBox() if name == 'Gamma' else QSpinBox(), row, col+1, 1)
            box.setRange(lo, hi)
            if name == 'Gamma':
                box.setSingleStep(.1)
            box.setValue(default)
            self.fields[name] = box
        self.inverse = add(QCheckBox('Invert'), 9, 0, 1)
        self.preview = add(QCheckBox('Preview'), 9, 1, 1)
        self.preview.setChecked(True)
        self.route = add(QComboBox(), 9, 2, 2)
        self.route.addItem('FaceWah · virtual')
        def button(title, fn, row, col, span=2):
            b = add(QPushButton(title), row, col, span)
            b.clicked.connect(fn)
            return b
        self.start = button('Start camera', self.toggle_camera, 10, 0)
        self.cal = button('Calibrate', self.begin, 10, 2)
        self.send = button('Send test', self.start_test, 11, 0)
        self.enable = button('Enable MIDI', self.toggle, 11, 2)
        self.enable.setObjectName('primary')
        button('Retry MIDI', self.connect_port, 12, 0, 1)
        button('10 ms', lambda: self.fields['Smooth ms'].setValue(10), 12, 1, 1)
        button('Reset', self.reset, 12, 2, 1)
        button('Quit', self.close, 12, 3, 1)
        self.load()
        for box in self.fields.values():
            box.valueChanged.connect(self.pause)
        self.inverse.toggled.connect(self.pause)
        self.route.currentIndexChanged.connect(self.connect_port)
        self.connect_port()
        self.tray = QSystemTrayIcon(self.style().standardIcon(QStyle.SP_MediaVolume), self)
        self.menu = QMenu(self)
        self.menu.addAction('Show FaceWah', self.showNormal)
        self.menu.addAction('Pause MIDI', self.pause)
        self.menu.addAction('Quit', self.close)
        self.tray.setContextMenu(self.menu)
        self.tray.show()
        self.measurement_ready.connect(self.tick, Qt.QueuedConnection)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)
        self.timer.start(10)

    def values(self):
        return {k: v.value() for k, v in self.fields.items()}

    def load(self):
        if not FILE.exists():
            return
        try:
            data = json.loads(FILE.read_text())
            if data['version'] != 1:
                raise ValueError
            for key, (lo, hi, _) in FIELDS.items():
                if lo <= data[key] <= hi:
                    self.fields[key].setValue(data[key])
            self.inverse.setChecked(data['invert'] is True)
            self.preview.setChecked(data['preview'] is True)
            for key, (c, o) in data['profiles'].items():
                if 0 <= c < o <= 5 and o-c >= .04:
                    self.profiles[key] = (c, o)
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
            self.reset()
        except OSError as exc:
            self.note.setText(str(exc))

    def save(self):
        try:
            FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = FILE.with_suffix('.tmp')
            tmp.write_text(json.dumps(dict(self.values(), version=1, profiles=self.profiles,
                                           invert=self.inverse.isChecked(), preview=self.preview.isChecked())))
            tmp.replace(FILE)
        except OSError as exc:
            self.note.setText(str(exc))

    def reset(self):
        self.pause()
        self.profiles.clear()
        for k, box in self.fields.items():
            if box.isEnabled():
                box.setValue(FIELDS[k][2])
        self.inverse.setChecked(False)
        self.preview.setChecked(True)
        self.note.setText('Settings reset. Calibrate again.')

    def pause(self):
        self.live = False
        self.test = self.calibration = None
        self.filter = Filter()
        self.enable.setText('Enable MIDI')
        self.state.setText('PAUSED')

    def connect_port(self):
        self.pause()
        if self.output:
            self.output.port.close_port()
            self.output = None
        try:
            port = rtmidi.MidiOut()
            ports = port.get_ports()
            if not self.route.currentIndex():
                self.route.blockSignals(True)
                while self.route.count() > 1:
                    self.route.removeItem(1)
                self.route.addItems(ports)
                self.route.blockSignals(False)
                port.open_virtual_port('FaceWah')
            else:
                port.open_port(ports.index(self.route.currentText()))
            self.output = Output(port)
            self.note.setText('MIDI ready · ' + self.route.currentText())
        except Exception as exc:
            self.note.setText('MIDI unavailable. Retry MIDI. ' + str(exc))

    def toggle_camera(self):
        self.pause()
        self.valid = self.seen = 0
        if self.camera:
            self.camera.stop()
            self.camera = None
            self.video.setText('Camera off')
            self.note.setText('Camera stopped')
        else:
            self.camera = Camera(self.values()['Camera'], self.measurement_ready.emit)
            self.video.setText('Starting camera…')
            self.note.setText('Allow camera access, then face the camera.')
        self.fields['Camera'].setEnabled(not self.camera)
        self.start.setText('Stop camera' if self.camera else 'Start camera')

    def start_test(self):
        self.pause()
        self.output.reset()
        self.test = [monotonic(), [32, 96, 64]]
        self.state.setText('TEST')

    def begin(self):
        self.pause()
        self.calibration = (monotonic(), [], [])

    def toggle(self):
        if self.live:
            self.pause()
        else:
            self.output.reset()
            self.filter = Filter()
            self.live = True
            self.enable.setText('Pause MIDI')
            self.note.setText('Pause holds the last position.')

    def transmit(self, now, s, value):
        try:
            self.output.send(now, s['Channel'], s['CC'], value, (s['Low'], s['High']))
        except Exception as exc:
            self.pause()
            self.output = None
            self.note.setText('Retry MIDI. ' + str(exc))

    def tick(self):
        now = monotonic()
        s = self.values()
        key = str(s['Camera'])
        profile = self.profiles.get(key)
        if self.camera and self.camera.error:
            error = self.camera.error
            self.toggle_camera()
            self.note.setText(error)
        result = self.camera.result if self.camera else None
        fresh = False
        if result:
            t, raw, rgb, points = result
            fresh = t > self.seen and now-t < .15 and raw is not None
            if t > self.seen:
                self.fps = 1/(t-self.seen) if self.seen else 0
                self.seen = t
            if fresh:
                self.valid = t
                if profile:
                    x = target(raw, profile, s['Dead zone %']/100, s['Gamma'])
                    self.meter.setValue(round(x*100))
                    if self.live:
                        y = self.filter.update(x, t, s['Smooth ms']/1000)
                        if self.inverse.isChecked():
                            y = 1-y
                        self.transmit(now, s, round(s['Low'] + y*(s['High']-s['Low'])))
            if now-self.preview_time >= 1/15 and not self.isMinimized():
                self.preview_time = now
                h, w = rgb.shape[:2]
                if self.preview.isChecked():
                    level = self.meter.value() if profile and raw is not None else None
                    self.video.setPixmap(render(rgb, points, level, self.fps, self.video.height()))
                else:
                    self.video.setText('Preview hidden · Camera active')

        tracked = now-self.valid < .15
        if self.live:
            self.state.setText('LIVE' if tracked else 'HOLD')
            if now-self.valid >= 3:
                self.pause()
                self.note.setText('Tracking lost. Face camera and enable MIDI again.')
        if self.calibration:
            start, closed, opened = self.calibration
            elapsed = now-start
            if elapsed < 6:
                pose = 'Relax lips closed' if elapsed < 3 else 'Open comfortably'
                self.note.setText(f'{pose} · hold for {3-elapsed%3:.1f} s')
                if fresh and (t-start) % 3 >= 1 and t >= start:
                    (closed if t-start < 3 else opened).append(raw)
            else:
                self.calibration = None
                try:
                    self.profiles[key] = calibrate(closed, opened)
                    self.note.setText('Calibrated. Enable MIDI when ready.')
                    self.save()
                except ValueError as exc:
                    self.note.setText(str(exc))
        if self.test and now >= self.test[0]:
            self.test[0] = now+.25
            self.transmit(now, s, self.test[1].pop(0))
            if self.test and not self.test[1]:
                self.pause()
        ready = self.output is not None and s['Low'] < s['High']
        idle = not (self.test or self.calibration or self.live)
        self.send.setEnabled(ready and idle)
        self.cal.setEnabled(idle and tracked)
        self.enable.setEnabled(self.live or bool(idle and ready and tracked and profile))
        status = 'Tracking' if tracked else ('No face' if self.camera else 'Camera off')
        if result:
            h, w = rgb.shape[:2]
            status += f' · {w}×{h} · {self.fps:.0f} fps'
        last = self.output.last if self.output else None
        status += f' · CC {s["CC"]} → {last if last is not None else "—"}'
        if s['Low'] >= s['High']:
            status += ' · Low must be below High'
        elif not profile:
            status += ' · Uncalibrated'
        self.info.setText(status)

    def closeEvent(self, event):
        self.timer.stop()
        self.pause()
        if self.camera:
            self.camera.stop()
        if self.output:
            self.output.port.close_port()
        self.save()
        self.tray.hide()
        event.accept()


def main():
    app = QApplication([])
    app.setApplicationName('FaceWah')
    app.setStyle('Fusion')
    app.setStyleSheet("""
        QWidget {background:#1c2028;color:#e8edf4;font-size:14px}
        QPushButton,QSpinBox,QDoubleSpinBox,QComboBox {background:#303744;padding:7px;border-radius:6px}
        QPushButton:hover {background:#435063}
        QPushButton#primary:enabled {background:#79e6bf;color:#102b25}
        QPushButton:disabled {color:#848c99}
        QProgressBar {background:#303744;border-radius:5px;text-align:center}
        QProgressBar::chunk {background:#267e6b;border-radius:5px}
    """)
    window = Window()
    window.show()
    app.exec()


if __name__ == '__main__':
    main()
