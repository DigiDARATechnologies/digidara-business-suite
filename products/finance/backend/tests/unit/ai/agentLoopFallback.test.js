import test from 'node:test';
import assert from 'node:assert/strict';

import { executeAgentLoop } from '../../../src/services/ai/chatbot/agentLoopService.js';

test('finance agent returns the verified database fallback when Groq is disabled', async () => {
  const previousDisabled = process.env.GROQ_DISABLED;
  process.env.GROQ_DISABLED = 'true';

  try {
    const result = await executeAgentLoop(
      "Today's Finance Summary",
      [],
      1,
      1,
      "Today's finance summary: collected revenue Rs. 0, expenses Rs. 0, net profit Rs. 0, 0 paid invoices, and outstanding amount Rs. 0.",
    );

    assert.match(result.reply, /Today's finance summary/);
    assert.equal(result.source, 'live_database_fallback');
    assert.equal(result.fallbackUsed, true);
    assert.equal(result.fallbackReason, 'provider_unavailable');
    assert.doesNotMatch(result.reply, /could not generate/i);
  } finally {
    if (previousDisabled === undefined) delete process.env.GROQ_DISABLED;
    else process.env.GROQ_DISABLED = previousDisabled;
  }
});
