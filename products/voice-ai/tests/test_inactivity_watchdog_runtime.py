"""Exercise the deployed watchdog function with a simulated clock/socket."""
import ast
import asyncio
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
import unittest

from app.services.call_inactivity import CallInactivityPolicy


class Finished(Exception):
    pass


class WatchdogTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_response_done_invokes_bounded_provider_hangup_fallback(self):
        tree=ast.parse(Path('app/api/openai_realtime.py').read_text(encoding='utf-8'))
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.AsyncFunctionDef) and n.name=='inactivity_hangup_fallback')
        sleep=AsyncMock()
        hangup=AsyncMock()
        env={'asyncio':SimpleNamespace(sleep=sleep),'customer_requested_end':True,
             'graceful_hangup_started':False,'graceful_customer_hangup':hangup}
        exec(ast.unparse(node),env)
        await env['inactivity_hangup_fallback']()
        sleep.assert_awaited_once_with(15)
        hangup.assert_awaited_once()
        hangup.reset_mock()
        env['graceful_hangup_started']=True
        await env['inactivity_hangup_fallback']()
        hangup.assert_not_awaited()

    async def test_noise_cannot_extend_final_deadline_and_missing_done_has_fallback(self):
        tree=ast.parse(Path('app/api/openai_realtime.py').read_text(encoding='utf-8'))
        node=next(n for n in ast.walk(tree) if isinstance(n,ast.AsyncFunctionDef) and n.name=='inactivity_watchdog')
        factory='def build():\n    response_in_progress=False\n    customer_requested_end=False\n    response_latency_started_at=None\n'
        factory+='\n'.join('    '+line for line in ast.unparse(node).splitlines())+'\n    return inactivity_watchdog\n'
        clock=[0.0]
        policy=CallInactivityPolicy(15,10)
        sends=[]
        waits=[]
        noise_count=[0]
        fallback_count=[0]
        class Event:
            def clear(self): pass
            async def wait(self): pass
        async def wait_for(coro,timeout):
            coro.close()
            waits.append(timeout)
            if policy.awaiting_final_timeout and noise_count[0]<3:
                clock[0]+=1
                noise_count[0]+=1
                policy.note_assistant_state_change()
                return
            clock[0]+=timeout
            raise asyncio.TimeoutError()
        async def send(data): sends.append(data)
        async def fallback(): pass
        def task(coro):
            coro.close()
            fallback_count[0]+=1
            return MagicMock()
        def stop(): raise Finished()
        fake=SimpleNamespace(wait_for=wait_for,TimeoutError=asyncio.TimeoutError,Future=stop,create_task=task)
        env=dict(asyncio=fake,time=SimpleNamespace(monotonic=lambda:clock[0]),
            greeting_completed=Event(),inactivity_wakeup=Event(),inactivity_policy=policy,
            graceful_hangup_started=False,call_is_listening_for_customer=lambda:True,
            openai_ws=SimpleNamespace(send=send),response_language='english',call_sid=None,
            response_output_modalities=lambda _:['text'],with_session_instructions=lambda x:x,
            inactivity_reprompt_instruction=lambda _:'reprompt',inactivity_goodbye_instruction=lambda _:'goodbye',
            inactivity_hangup_fallback=fallback,background_writes=set(),json=__import__('json'))
        exec(factory,env)
        with self.assertRaises(Finished): await env['build']()()
        self.assertEqual(clock[0],25)
        self.assertEqual(len(sends),2)
        self.assertEqual(fallback_count[0],1)
        self.assertEqual(waits,[15,10,9,8,7])
