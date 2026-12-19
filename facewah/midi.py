class Output:
    def __init__(self, port):
        self.port = port
        self.reset()

    def reset(self):
        self.last = None
        self.time = -1

    def send(self, now, channel, cc, value, endpoints=(0, 127)):
        if now - self.time < 1/60 or value == self.last:
            return
        if self.last is not None and abs(value-self.last) < 2 and value not in endpoints:
            return
        self.port.send_message([175 + channel, cc, value])
        self.last, self.time = value, now
