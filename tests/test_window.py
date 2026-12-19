import os
import unittest
from unittest.mock import patch, MagicMock

os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from facewah import __main__ as ui


class WindowTest(unittest.TestCase):
    def test_performance(self):
        app = ui.QApplication.instance() or ui.QApplication([])
        with patch.object(ui.rtmidi, 'MidiOut') as factory, patch.object(ui, 'FILE') as file, \
                patch.object(ui, 'monotonic') as clock, patch.object(ui, 'Camera') as camera:
            file.exists.return_value = False
            port = factory.return_value
            port.get_ports.return_value = []
            clock.return_value = 10
            window = ui.Window()
            window.show()
            app.processEvents()
            clock.return_value = 10
            window.send.click()
            for t in (10,10.25,10.5):
                clock.return_value = t
                window.tick()
            self.assertEqual([call.args[0][-1] for call in port.send_message.call_args_list], [32,96,64])
            window.start.click()
            camera.return_value.error = None
            frame = MagicMock(shape=(480,640,3))
            window.preview.setChecked(False)
            def sample(t, raw):
                clock.return_value = t
                camera.return_value.result = t,raw,frame,None
                camera.call_args.args[1]()
                app.processEvents()
            sample(11,0)
            window.cal.click()
            for i in range(1,182):
                sample(11+i/30,0 if i < 90 else .2)
            self.assertTrue(window.enable.isEnabled())
            window.enable.click()
            sample(17.1,.2)
            port.send_message.assert_called_with([176,20,127])
            sample(17.4,None)
            self.assertEqual(window.state.text(),'HOLD')
            sample(20.2,None)
            self.assertFalse(window.live)
            window.close()
            camera.return_value.stop.assert_called_once()
