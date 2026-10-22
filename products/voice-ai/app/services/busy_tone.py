"""Detect repeated carrier busy cadence, never customer termination intent."""
import math
import struct
from app.services.audio_utils import ulaw2pcm


class BusyToneDetector:
    """Require 3 narrow-band 400/425 Hz or 480+620 Hz bursts in first 30 s.

    Each burst must be 0.3–0.8 s, separated by 0.2–0.8 s off-time.
    Speech, single beeps, continuous tones and long ringback do not qualify.
    """
    def __init__(self):
        self.buffer = bytearray()
        self.samples_seen = 0
        self.on = False
        self.run = 0
        self.cycles = 0
        self.detected = False

    @staticmethod
    def _tone(samples):
        energy = sum(x*x for x in samples)
        if energy < len(samples) * 120**2:
            return False
        powers = {}
        for hz in (400, 425, 480, 620):
            coefficient = 2 * math.cos(2 * math.pi * hz / 8000)
            a = b = 0.0
            for value in samples:
                a, b = value + coefficient*a-b, a
            powers[hz] = max(0, a*a+b*b-coefficient*a*b) * 2 / (len(samples)*energy)
        return max(powers[400], powers[425]) > .75 or (
            powers[480] > .20 and powers[620] > .20
            and powers[480]+powers[620] > .75
        )

    def feed(self, mulaw):
        if self.detected or self.samples_seen >= 30*8000:
            return self.detected
        self.buffer.extend(ulaw2pcm(mulaw))
        while len(self.buffer) >= 1600:
            samples = struct.unpack('<800h', self.buffer[:1600])
            del self.buffer[:1600]
            self.samples_seen += 800  # 100 ms, independent of media frame size
            tone = self._tone(samples)
            if tone == self.on:
                self.run += 1
                if self.run > 8:
                    self.cycles = 0
            else:
                if self.on:
                    self.cycles = self.cycles+1 if 3 <= self.run <= 8 else 0
                elif not 2 <= self.run <= 8:
                    self.cycles = 0
                self.on, self.run = tone, 1
            if self.cycles >= 3:
                self.detected = True
                return True
        return False
