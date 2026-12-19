from unittest import TestCase
from types import SimpleNamespace
from facewah.signal import calibrate, openness, target, Filter
from facewah.midi import Output


class CoreTests(TestCase):
    def test_geometry(self):
        points = {i: SimpleNamespace(x=x, y=y) for i,x,y in
                  [(13,.5,.5),(14,.5,.6),(33,.25,.3),(263,.75,.3)]}
        self.assertAlmostEqual(openness(points,640,480), .15)
        self.assertIsNone(openness(points,60,45))

    def test_calibration(self):
        self.assertEqual(calibrate([0]*40+[1], [.2]*40), (0,.2))
        for bad in [[.2]*29, [.01]*50, [.1,.4]*20]:
            with self.assertRaises(ValueError):
                calibrate([0]*40,bad)

    def test_curve(self):
        for x, expected in [(-1,0),(.1,.5),(.3,1)]:
            self.assertAlmostEqual(target(x,(0,.2),.05,1),expected)

    def test_recovery(self):
        f = Filter()
        self.assertEqual(f.update(0,0,.03),0)
        for t in [.2,.23,.26]:
            self.assertEqual(f.update(1,t,.03),0)
        self.assertAlmostEqual(f.update(1,.335,.03),.5)
        self.assertEqual(f.update(1,.42,.03),1)

    def test_output(self):
        messages = []
        out = Output(SimpleNamespace(send_message=messages.append))
        for t, value in enumerate([32,96,32,33,34,35,126,126,127]):
            out.send(t/100,1,20,value)
        self.assertEqual(messages,[[176,20,i] for i in (32,34,126,127)])

    def test_fast_sweep(self):
        for tau, expected in [(.030, 85), (.010, 122), (0, 127)]:
            f = Filter()
            f.update(0, 0, tau)
            self.assertEqual(round(127*f.update(1, 1/30, tau)), expected)
