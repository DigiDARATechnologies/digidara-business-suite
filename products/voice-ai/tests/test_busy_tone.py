import math
import random
import struct
import unittest
from unittest.mock import MagicMock

from app.services.audio_utils import pcm2ulaw
from app.services.busy_tone import BusyToneDetector
from app.services.telephony.plivo_provider import PlivoProvider


def audio(frequencies, on=.5, off=.5, cycles=3):
    samples = []
    for _ in range(cycles):
        samples.extend(int(5000*sum(math.sin(2*math.pi*f*i/8000) for f in frequencies)/len(frequencies)) for i in range(int(on*8000)))
        samples.extend([0]*int(off*8000))
    return pcm2ulaw(struct.pack('<'+'h'*len(samples), *samples))


class BusyToneTests(unittest.TestCase):
    def detect(self, data):
        detector = BusyToneDetector()
        return any(detector.feed(data[i:i+160]) for i in range(0,len(data),160))

    def test_indian_and_dual_frequency_busy_cadence(self):
        self.assertTrue(self.detect(audio([400],on=.75,off=.75)))
        self.assertTrue(self.detect(audio([425])))
        self.assertTrue(self.detect(audio([480,620])))

    def test_does_not_end_single_beep_continuous_tone_or_ringback(self):
        for data in [audio([425],cycles=1), audio([425],on=4,off=0,cycles=1),
                     audio([425],on=2,off=4), audio([440,480])]:
            self.assertFalse(self.detect(data))

    def test_noise_and_new_call_do_not_inherit_previous_cadence(self):
        rng = random.Random(5)
        noise=pcm2ulaw(struct.pack('<16000h',*[rng.randint(-3000,3000) for _ in range(16000)]))
        self.assertFalse(self.detect(noise))
        first=BusyToneDetector()
        self.assertFalse(first.feed(audio([425],cycles=2)))
        self.assertFalse(BusyToneDetector().feed(audio([425],cycles=1)))

    def test_detection_window_is_bounded_to_first_thirty_seconds(self):
        detector=BusyToneDetector()
        detector.feed(bytes([255])*(30*8000))
        self.assertFalse(detector.feed(audio([425])))

    def test_outbound_calls_use_machine_hangup_only_when_opted_in(self):
        import os
        from unittest.mock import patch
        for setting, expected in (("", None), ("all", "hangup")):
            client=MagicMock()
            client.calls.create.return_value={'request_uuid':'request'}
            provider=PlivoProvider('id','secret','from',client=client)
            with patch.dict(os.environ,{'PLIVO_MACHINE_HANGUP_TENANT_IDS':setting,'PLIVO_NO_MACHINE_HANGUP_TENANT_IDS':''}):
                provider.create_call(to='to',answer_url='https://example.invalid/answer',ring_url='r',hangup_url='h',fallback_url='f',time_limit_seconds=120)
            self.assertEqual(client.calls.create.call_args.kwargs.get('machine_detection'),expected)
