import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const source = readFileSync(new URL("../src/pages/employees/analytics.tsx", import.meta.url), "utf8");

test("employee analytics uses canonical API root URLs without redirects", () => {
  assert.match(source, /fetchWithAuth\("\/api\/employees\/"\)/);
  assert.match(source, /fetchWithAuth\("\/api\/attendance\/"\)/);
  assert.doesNotMatch(source, /fetchWithAuth\("\/api\/attendance"\)/);
});
