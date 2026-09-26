import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const layout = readFileSync(new URL('../src/components/layout.tsx', import.meta.url), 'utf8');
const widget = readFileSync(new URL('../src/components/ChatbotWidget.tsx', import.meta.url), 'utf8');

test('authenticated layout renders the chatbot for employees and admins', () => {
  assert.equal(layout.includes('{isAdmin && (\n        <ChatbotWidget'), false);
  assert.ok(layout.includes('<ChatbotWidget'));
  assert.ok(layout.includes('userRole={isAdmin ? "Admin" : "Employee"}'));
  assert.ok(layout.includes('onOpenChange={setIsChatOpen}'));
});

test('employee widget keeps the employee endpoint and employee-facing labels', () => {
  assert.ok(widget.includes('fetchWithAuth("/api/chatbot/ask"'));
  assert.ok(widget.includes('DigiDARA People Assistant'));
  assert.ok(widget.includes('Employee workspace'));
  assert.ok(widget.includes('Open DigiDARA People Assistant'));
  assert.ok(widget.includes('{isEmployee ? "People Assistant" : "Admin AI"}'));
  assert.ok(widget.includes('DigiDARA People Assistant**'));
  assert.ok(widget.includes('Ask your People Assistant...'));
});
