// verify-f52-todatekey.mjs — Read-only probe: no code changes
// Tests toDateKey timezone behavior, validatePaymentInput logic, and all F-52 cases

import { toDateKey } from '../src/services/finance/financeDataService.js';

// ── 1. Establish server timezone ────────────────────────────────────────────
const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
const now = new Date();
console.log('\n=== SERVER ENVIRONMENT ===');
console.log('Timezone       :', tz);
console.log('Current time   :', now.toISOString());
console.log('toDateKey(now) :', toDateKey(now));

// ── 2. toDateKey behavior for date-only strings ─────────────────────────────
console.log('\n=== toDateKey — STRING INPUT ===');
const tomorrowStr = '2026-09-29';
const todayStr    = '2026-09-28';
console.log(`toDateKey("${tomorrowStr}") →`, toDateKey(tomorrowStr));
console.log(`toDateKey("${todayStr}")    →`, toDateKey(todayStr));
console.log(`"${tomorrowStr}" > toDateKey(now):`, tomorrowStr > toDateKey(now));

// ── 3. toDateKey behavior for ISO datetime strings ──────────────────────────
console.log('\n=== toDateKey — ISO DATETIME INPUT ===');
const isoUtc      = '2026-09-28T17:00:00.000Z';
const isoOffset   = '2026-09-28T00:00:00+05:30';
const isoMidnight = '2026-09-29T00:00:00.000Z';          // midnight UTC = tomorrow UTC date
console.log(`toDateKey("${isoUtc}")        →`, toDateKey(isoUtc));
console.log(`toDateKey("${isoOffset}")     →`, toDateKey(isoOffset));
console.log(`toDateKey("${isoMidnight}")   →`, toDateKey(isoMidnight), '← midnight UTC tomorrow');

// ── 4. Critical: new Date(dateOnlyString) local vs UTC ──────────────────────
console.log('\n=== new Date(dateOnlyString) local/UTC split ===');
const parsed = new Date('2026-09-29');
console.log('new Date("2026-09-29").toISOString() :', parsed.toISOString(), '← always UTC midnight');
console.log('local .getDate()                     :', parsed.getDate(), '(could be 28 in UTC+5:30!)');
console.log('toDateKey("2026-09-29")              :', toDateKey('2026-09-29'), '← string fast-path, safe');
console.log('toDateKey(new Date("2026-09-29"))    :', toDateKey(parsed), '← Date object, local path!');

// ── 5. Simulate validatePaymentInput logic (fixed version) ──────────────────
const validatePaymentInput = ({ amount, paymentDate, paymentMethod }) => {
  const PAYMENT_METHODS = ['Cash', 'UPI', 'Bank Transfer', 'Card', 'Cheque', 'Other'];
  const err = (msg, code = 400) => Object.assign(new Error(msg), { statusCode: code });
  if (!Number.isFinite(Number(amount)) || Number(amount) <= 0) throw err('Payment amount must be greater than zero.');
  if (!paymentDate) throw err('A valid payment date is required.');
  const dateKey = toDateKey(paymentDate);
  if (!dateKey) throw err('A valid payment date is required.');
  const todayKey = toDateKey(new Date());
  if (dateKey > todayKey) throw err('Payment date cannot be in the future.');
  if (!PAYMENT_METHODS.includes(paymentMethod)) throw err(`Payment method must be one of: ${PAYMENT_METHODS.join(', ')}.`);
  return { dateKey, todayKey };
};

console.log('\n=== validatePaymentInput (FIXED logic) ===');
const cases = [
  { label: 'past date "2020-01-01"',              paymentDate: '2020-01-01' },
  { label: 'today "2026-09-28"',                  paymentDate: '2026-09-28' },
  { label: 'tomorrow "2026-09-29"',               paymentDate: '2026-09-29' },
  { label: 'ISO datetime today UTC',              paymentDate: '2026-09-28T00:00:00.000Z' },
  { label: 'ISO datetime tomorrow midnight UTC',  paymentDate: '2026-09-29T00:00:00.000Z' },
  { label: 'far future "2099-12-31"',             paymentDate: '2099-12-31' },
  { label: 'empty string',                        paymentDate: '' },
  { label: 'null',                                paymentDate: null },
  { label: 'garbage "yesterday"',                 paymentDate: 'yesterday' },
];
for (const { label, paymentDate } of cases) {
  try {
    const r = validatePaymentInput({ amount: 100, paymentDate, paymentMethod: 'Cash' });
    console.log(`  PASS  ${label.padEnd(42)} → dateKey=${r.dateKey} todayKey=${r.todayKey}`);
  } catch (e) {
    console.log(`  BLOCK ${label.padEnd(42)} → ${e.message}`);
  }
}

// ── 6. normalizeDateOnly ISO input verification ──────────────────────────────
import { normalizeDateOnly } from '../src/utils/dateOnly.js';

console.log('\n=== normalizeDateOnly — ISO date inputs ===');
const dateCases = [
  ['2026-09-28', 'plain YYYY-MM-DD'],
  ['2026-09-28T17:25:50.000Z', 'ISO with Z'],
  ['2026-09-28T00:00:00+05:30', 'ISO with +05:30 offset'],
  ['2026-01-15T00:00:00.000Z', 'ISO midnight UTC'],
  [null, 'null'],
  [undefined, 'undefined'],
  ['', 'empty string'],
  ['28-09-2026', 'DD-MM-YYYY (invalid)'],
  ['2023-02-29', 'non-leap-year Feb 29 (invalid)'],
  ['2024-02-29', 'leap year Feb 29 (valid)'],
];
for (const [val, label] of dateCases) {
  try {
    const r = normalizeDateOnly(val, 'Date');
    console.log(`  PASS  ${label.padEnd(40)} → ${JSON.stringify(r)}`);
  } catch (e) {
    console.log(`  BLOCK ${label.padEnd(40)} → ${e.message}`);
  }
}

// ── 7. Client name HTML check ────────────────────────────────────────────────
console.log('\n=== HTML in client names — regex check ===');
const HTML_PATTERN = /<[^>]*>/;
const nameCases = [
  ['<script>alert(1)</script>', true],
  ['<img src=x onerror=alert(1)>', true],
  ['Acme Corp Ltd.', false],
  ['DigiDARA & Co. — クライアント', false],
  ['', false],
];
for (const [name, expectBlocked] of nameCases) {
  const blocked = HTML_PATTERN.test(name);
  const ok = blocked === expectBlocked;
  console.log(`  ${ok ? 'OK  ' : 'FAIL'} "${name.slice(0,40)}" → blocked=${blocked} (expected ${expectBlocked})`);
}

// ── 8. Report type guard ─────────────────────────────────────────────────────
console.log('\n=== Report type guard ===');
const VALID_TYPES = ['financial'];
const reportTypes = [
  ['financial', false],
  ['xyz', true],
  ['revenue', true],
  ['', true],
  ['Financial', true], // case-sensitive
];
for (const [type, expectRejected] of reportTypes) {
  const rejected = !VALID_TYPES.includes(type);
  const ok = rejected === expectRejected;
  console.log(`  ${ok ? 'OK  ' : 'FAIL'} type="${type}" → rejected=${rejected} (expected ${expectRejected})`);
}

console.log('\n=== PROBE COMPLETE ===');
