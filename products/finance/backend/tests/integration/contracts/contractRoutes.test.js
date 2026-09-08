import assert from 'node:assert/strict';
import test from 'node:test';
import app from '../../../src/app.js';

const withServer = async (callback) => { const server = app.listen(0); try { await callback(`http://127.0.0.1:${server.address().port}`); } finally { await new Promise((resolve) => server.close(resolve)); } };

test('contract, project-contract, upload, and protected document routes require authentication', async () => withServer(async (base) => {
  const responses = await Promise.all([
    fetch(`${base}/api/projects/1/contracts`),
    fetch(`${base}/api/projects/1/contracts`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ title: 'Contract' }) }),
    fetch(`${base}/api/contracts/1`),
    fetch(`${base}/api/contracts/1`, { method: 'DELETE' }),
    fetch(`${base}/api/contracts/1/documents`, { method: 'POST', headers: { 'content-type': 'application/pdf', 'x-file-name': 'contract.pdf' }, body: Buffer.from('%PDF-1.4') }),
    fetch(`${base}/api/contract-documents/1/file`),
    fetch(`${base}/api/contracts/1/generate-pdf`, { method: 'POST' }),
    fetch(`${base}/api/contracts/1/send`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ contractDocumentId: 1 }) }),
    fetch(`${base}/api/contracts/1/activate`, { method: 'POST' }),
  ]);
  assert.deepEqual(responses.map((response) => response.status), [401, 401, 401, 401, 401, 401, 401, 401, 401]);
}));
