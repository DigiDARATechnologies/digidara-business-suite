import { test } from "node:test";
import assert from "node:assert/strict";
import { pollAutomationSync } from "../src/utils/automationSync.js";

test("temporary progress errors recover to complete results", async () => {
  let calls = 0;
  const seen = [];
  const final = { status: "completed", accepted: 36, rejected: 45, failed: 6 };
  const result = await pollAutomationSync({ status: "running", processed: 60, total: 87 }, async () => {
    if (++calls < 3) throw { response: { status: 502 } };
    return final;
  }, (data, reconnecting) => seen.push([data.processed, reconnecting]), { wait: async () => {} });
  assert.equal(result, final);
  assert.deepEqual(seen, [[60, false], [60, true], [60, true]]);
});

test("persistent failure stops after bounded retries; no restart callback exists", async () => {
  let calls = 0;
  await assert.rejects(pollAutomationSync({ status: "queued" }, async () => {
    calls++; throw new Error("network");
  }, () => {}, { wait: async () => {} }), /network/);
  assert.equal(calls, 5);
});

test("authorization failure does not retry and cancellation does not fetch", async () => {
  let calls = 0;
  await assert.rejects(pollAutomationSync({ status: "running" }, async () => {
    calls++; throw { response: { status: 403 } };
  }, () => {}, { wait: async () => {} }));
  assert.equal(calls, 1);
  const controller = new AbortController(); controller.abort();
  assert.equal(await pollAutomationSync({ status: "running" }, () => assert.fail(), () => assert.fail(), { signal: controller.signal }), null);
});
