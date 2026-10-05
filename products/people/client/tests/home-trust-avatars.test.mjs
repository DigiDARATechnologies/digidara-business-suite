import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const home = readFileSync(new URL('../src/pages/home.tsx', import.meta.url), 'utf8');

test('trust avatars do not depend on an external image host', () => {
  assert.doesNotMatch(home, /pravatar\.cc|<img[^>]+Trusted by/i);
  assert.match(home, /UserRound/);
  assert.match(home, /Trusted by 500\+ HR Leaders/);
});
