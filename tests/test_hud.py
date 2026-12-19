import os
import unittest
from types import SimpleNamespace
import numpy as np
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
from PySide6.QtWidgets import QApplication
from facewah.hud import render


class Display(unittest.TestCase):
    def test_overlay(self):
        app = QApplication.instance() or QApplication([])
        rgb = np.zeros((480,640,3),dtype=np.uint8)
        points = [SimpleNamespace(x=.3+i%10*.04,y=.2+i%17*.03) for i in range(478)]
        for face in (None,points):
            pix = render(rgb,face,42,30,300)
            self.assertEqual(pix.deviceIndependentSize().height(),300)
        self.assertFalse(rgb.any())
