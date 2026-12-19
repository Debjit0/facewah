from math import dist, exp, isfinite
from statistics import median


def openness(points, width, height):
    def point(i):
        return points[i].x * width, points[i].y * height
    span = dist(point(33), point(263))
    gap = dist(point(13), point(14))
    if span >= 40 and isfinite(span + gap):
        return gap / span


def calibrate(closed, opened):
    if min(len(closed), len(opened)) < 30:
        raise ValueError("Too few frames. Improve lighting and try again.")
    c, o = median(closed), median(opened)
    noise = max(median(abs(x - center) for x in samples)
                for samples, center in [(closed, c), (opened, o)])
    if o - c < .04 or o - c <= 6 * noise:
        raise ValueError("Hold steady and open a little wider. Try again.")
    return c, o


def target(raw, profile, dead, gamma):
    c, o = profile
    x = ((raw - c) / (o - c) - dead) / (1 - 2 * dead)
    return max(0., min(1., x)) ** gamma


class Filter:
    last = None
    value = 0.
    recovery = None
    count = 0

    def update(self, x, now, tau):
        if self.last is None:
            self.value = x
        elif now - self.last >= .15:
            self.recovery = (self.value, now)
            self.count = 0
        if self.recovery:
            self.count += 1
            start, t = self.recovery
            if self.count <= 3:
                self.recovery = start, now
            else:
                fraction = min(1, (now - t) / .15)
                self.value = start + fraction * (x - start)
                if fraction == 1:
                    self.recovery = None
        elif self.last is not None:
            self.value = x if not tau else x + (self.value - x) * exp((self.last-now)/tau)
        self.last = now
        return self.value
