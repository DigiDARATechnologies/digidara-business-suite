# DigiDara LiveKit Agent package.
#
# The LiveKit call path itself was retired -- everything that named this
# package after it is gone. memory_kb.py is the one file left here and is
# NOT legacy: its search()/get_fast_context() are the live per-tenant BM25
# knowledge-base retrieval, imported directly by app/api/openai_realtime.py
# and called on every turn of the active Plivo + OpenAI Realtime call path.
# It only lives in this folder because it was never moved out when the
# LiveKit path was removed (confirmed 2026-09-11: no other modules remain
# here to move or mark as dead).
