"""Exercise the actual frontend formatter with Node's TypeScript support."""
import json
from pathlib import Path
import shutil
import subprocess
import unittest


@unittest.skipUnless(shutil.which("node"), "Node required for frontend formatter")
class CallHeadingTests(unittest.TestCase):
    def test_direction_contact_details_and_missing_customer(self):
        module = (Path(__file__).resolve().parents[1] / "src/utils/callHeading.ts").as_uri()
        script = "import { callHeading, inboundCallerLabel } from " + json.dumps(module) + ";\n" + """
import assert from 'node:assert/strict';
const contact = {name: ' Ranjeeth ', phone: ' +919876543210 '};
assert.equal(callHeading({id:355, call_direction:'inbound'}, contact), 'Incoming call from +919876543210');
assert.equal(callHeading({id:355, call_direction:'outbound'}, contact), 'Outgoing call to Ranjeeth · +919876543210');
assert.equal(callHeading({id:355, call_direction:'outbound'}, {phone:contact.phone}), 'Outgoing call to +919876543210');
assert.equal(callHeading({id:355, call_direction:'outbound'}, {name:contact.name}), 'Outgoing call to Ranjeeth');
assert.equal(callHeading({id:355, call_direction:'outbound'}), 'Outgoing call #355');
assert.equal(callHeading({id:355, call_direction:'inbound'}, {phone:' '}), 'Incoming call #355');
assert.equal(callHeading({id:355}), 'Call #355');
assert.equal(inboundCallerLabel('inbound', ' +919876543210 ', 'Inbound caller'), '+919876543210');
assert.equal(inboundCallerLabel('outbound', '+919876543210', 'Customer name'), 'Customer name');
assert.equal(inboundCallerLabel('inbound', ' ', 'Inbound caller'), 'Inbound caller');
assert.equal(inboundCallerLabel(undefined, '+919876543210', '--'), '--');
"""
        subprocess.run(["node", "--experimental-strip-types", "--input-type=module", "-e", script], check=True, capture_output=True, text=True)
