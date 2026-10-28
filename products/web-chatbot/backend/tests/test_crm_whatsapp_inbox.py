import os
os.environ.setdefault("DATABASE_URL", "sqlite://")
import hashlib
import hmac
import json
import time
import unittest
from unittest.mock import patch
from datetime import datetime

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.dialects.mysql import DATETIME
from database import Base
from models import Tenant, Agent, WhatsAppConnection, Conversation, Message
from routers.crm_whatsapp import read_inbox, verify_request, SIGNATURE_CONTEXT

@compiles(DATETIME, "sqlite")
def compile_datetime(type_, compiler, **kwargs):
    return "DATETIME"


class SharedInboxSecurityTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        for tid, pid in (("a", "111"), ("b", "222")):
            self.db.add(Tenant(id=tid, name=tid))
            self.db.add(Agent(id="agent-"+tid, tenant_id=tid, name=tid, channel="whatsapp", tone="helpful"))
            self.db.add(WhatsAppConnection(tenant_id=tid, agent_id="agent-"+tid,
                phone_number_id=pid, waba_id="waba-"+tid, access_token="encrypted", display_phone_number="hidden"))
            self.db.add(Conversation(id="conversation-"+tid, tenant_id=tid,
                agent_id="agent-"+tid, channel="whatsapp", visitor_id="919999999999"))
            self.db.add(Message(id="message-"+tid, tenant_id=tid, conversation_id="conversation-"+tid,
                sender="visitor", text="private-"+tid, created_at=datetime(2026,10,28,12)))
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_same_visitor_does_not_leak_other_workspace(self):
        result = read_inbox(self.db, {"tenant_id":"a", "phone_number_id":"111", "phone":"919999999999"})
        self.assertEqual([m["text"] for m in result["messages"]], ["private-a"])
        self.assertNotIn("private-b", json.dumps(result))
        self.assertEqual(read_inbox(self.db,{"tenant_id":"a","phone_number_id":"111"})["total"],1)

    def test_number_owned_by_another_workspace_is_denied(self):
        with self.assertRaises(HTTPException) as caught:
            read_inbox(self.db,{"tenant_id":"a","phone_number_id":"222"})
        self.assertEqual(caught.exception.status_code,409)

    def test_empty_unknown_contact_does_not_fall_back_to_all_messages(self):
        result=read_inbox(self.db,{"tenant_id":"a","phone_number_id":"111","phone":"918888888888"})
        self.assertEqual(result["messages"],[])

    def test_corrupt_foreign_message_and_other_channel_are_not_exposed(self):
        self.db.add(Message(id="corrupt",tenant_id="b",conversation_id="conversation-a",
                            sender="agent",text="foreign-secret",created_at=datetime(2026,10,28,13)))
        self.db.add(Conversation(id="website",tenant_id="a",agent_id="agent-a",channel="website",visitor_id="919999999999"))
        self.db.add(Message(id="web-message",tenant_id="a",conversation_id="website",
                            sender="agent",text="website-secret",created_at=datetime(2026,10,28,13)))
        self.db.commit()
        result=read_inbox(self.db,{"tenant_id":"a","phone_number_id":"111","phone":"919999999999"})
        self.assertEqual([m["text"] for m in result["messages"]],["private-a"])

    def test_older_history_pages_are_bounded_and_do_not_overlap(self):
        self.db.add_all([Message(id=f"history-{i:04}",tenant_id="a",conversation_id="conversation-a",
                        sender="agent",text="history",created_at=datetime(2026,10,28,13)) for i in range(501)])
        self.db.commit()
        body={"tenant_id":"a","phone_number_id":"111","phone":"919999999999"}
        first=read_inbox(self.db,body);older=read_inbox(self.db,{**body,"offset":first["next_offset"]})
        self.assertEqual(len(first["messages"]),500)
        self.assertEqual(len(older["messages"]),2)
        self.assertFalse({m['id'] for m in first['messages']} & {m['id'] for m in older['messages']})

    def test_bad_pages_and_phone_are_rejected(self):
        for extra in ({"offset":-1},{"offset":100001},{"phone":"' OR 1=1"}):
            with self.assertRaises(HTTPException):
                read_inbox(self.db,{"tenant_id":"a","phone_number_id":"111",**extra})

    def test_signatures_expiry_tampering_and_protocol_separation(self):
        with patch.dict(os.environ,{"CRM_INTEGRATION_API_KEY":"key","CRM_INTEGRATION_SIGNING_SECRET":"secret"}):
            raw=b'{"tenant_id":"a"}';stamp=str(int(time.time()))
            signature=hmac.new(b'secret',SIGNATURE_CONTEXT+stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()
            headers={"X-CRM-API-Key":"key","X-CRM-Timestamp":stamp,"X-CRM-Signature":signature}
            verify_request(raw,headers)
            for data,change in ((raw+b' ',{}),(raw,{"X-CRM-Timestamp":"1"}),
                                (raw,{"X-CRM-API-Key":"wrong"}), (raw,{"X-CRM-API-Key":"\u00df"}), (raw,{"X-CRM-Signature":hmac.new(b'secret',stamp.encode()+b'.'+raw,hashlib.sha256).hexdigest()})):
                with self.assertRaises(HTTPException): verify_request(data,{**headers,**change})

    def test_duplicate_reads_do_not_create_messages_or_send_replies(self):
        for _ in range(2):read_inbox(self.db,{"tenant_id":"a","phone_number_id":"111"})
        self.assertEqual(self.db.query(Message).count(),2)

    def test_http_endpoint_rejects_unsigned_and_oversized_requests(self):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from routers.crm_whatsapp import router, get_db
        app=FastAPI();app.include_router(router)
        app.dependency_overrides[get_db]=lambda:self.db
        client=TestClient(app)
        self.assertEqual(client.post("/internal/crm/whatsapp-inbox",json={}).status_code,401)
        self.assertEqual(client.post("/internal/crm/whatsapp-inbox",content="x"*4097).status_code,413)
        self.assertEqual(client.get("/internal/crm/whatsapp-inbox").status_code,405)
