/**
 * F-48 SECURITY TEST: Cross-tenant student ID on invoice creation
 *
 * This test verifies that Tenant A cannot create an invoice referencing
 * a student belonging to Tenant B.
 *
 * Strategy:
 *   1. Register Tenant A and Tenant B (two separate accounts).
 *   2. Tenant B creates a student (studentB).
 *   3. Tenant A tries to create an invoice with studentB's ID.
 *   4. EXPECTED: 400 error "Selected student was not found."
 *   5. Also: Tenant A creates their own student and invoices it — should succeed.
 */
const http = require('http');

const PORT = 5001;
const HOST = 'localhost';

function request(method, path, body, sessionCookie) {
  return new Promise((resolve, reject) => {
    const headers = { 'Content-Type': 'application/json' };
    if (sessionCookie) headers.Cookie = sessionCookie;
    const req = http.request({ hostname: HOST, port: PORT, path, method, headers }, (res) => {
      let data = '';
      res.on('data', (d) => (data += d));
      res.on('end', () => {
        let parsed;
        try { parsed = JSON.parse(data); } catch { parsed = data; }
        resolve({ status: res.statusCode, body: parsed, sessionCookie: res.headers['set-cookie']?.[0] || null });
      });
    });
    req.on('error', reject);
    if (body) req.write(JSON.stringify(body));
    req.end();
  });
}

const ts = Date.now();

async function run() {
  console.log('=== F-48 SECURITY TEST: Cross-tenant studentId on invoice ===\n');

  // 1. Register Tenant A
  console.log('1) Registering Tenant A...');
  const regA = await request('POST', '/api/auth/register', {
    name: `TenantA_${ts}`,
    email: `tenantA_${ts}@test.com`,
    password: 'TestPass123!',
    tenantName: `OrgA_${ts}`,
  });
  if (regA.status !== 201 && regA.status !== 200) {
    console.error('   FAIL: Could not register Tenant A:', regA.status, JSON.stringify(regA.body));
    process.exit(1);
  }
  const tokenA = regA.sessionCookie;
  if (!tokenA) throw new Error('Tenant A registration did not set a session cookie.');
  console.log('   OK — Tenant A registered. tenantId:', regA.body.user?.tenantId || regA.body.tenantId);

  // 2. Register Tenant B
  console.log('2) Registering Tenant B...');
  const regB = await request('POST', '/api/auth/register', {
    name: `TenantB_${ts}`,
    email: `tenantB_${ts}@test.com`,
    password: 'TestPass123!',
    tenantName: `OrgB_${ts}`,
  });
  if (regB.status !== 201 && regB.status !== 200) {
    console.error('   FAIL: Could not register Tenant B:', regB.status, JSON.stringify(regB.body));
    process.exit(1);
  }
  const tokenB = regB.sessionCookie;
  if (!tokenB) throw new Error('Tenant B registration did not set a session cookie.');
  console.log('   OK — Tenant B registered. tenantId:', regB.body.user?.tenantId || regB.body.tenantId);

  // 3. Tenant B creates a student
  console.log('3) Tenant B creates a student...');
  const studentRes = await request('POST', '/api/students', {
    name: `VictimStudent_${ts}`,
    email: `victim_${ts}@test.com`,
    phone: '9999999999',
    course: 'Secret Course',
    fees: 50000,
  }, tokenB);
  if (studentRes.status !== 201 && studentRes.status !== 200) {
    console.error('   FAIL: Could not create student for Tenant B:', studentRes.status, JSON.stringify(studentRes.body));
    process.exit(1);
  }
  const victimStudentId = studentRes.body.id;
  console.log(`   OK — Student created (id=${victimStudentId}, name="${studentRes.body.name}", email="${studentRes.body.email}")`);

  // 4. Tenant A attempts to create an invoice with Tenant B's studentId
  console.log(`4) Tenant A tries to create invoice with studentId=${victimStudentId} (belongs to Tenant B)...`);
  const attackRes = await request('POST', '/api/invoices', {
    invoiceCategory: 'BC',
    studentId: victimStudentId,
    recipientType: 'student',
    issueDate: '2026-09-23',
    dueDate: '2026-10-23',
    currency: 'INR',
    amount: 100,
    clientName: 'Attacker Name',
    clientEmail: 'attacker@test.com',
    clientPhone: '0000000000',
    clientCompany: 'Attacker Org',
    clientAddress: '123 Evil Street',
    paymentMethod: 'Bank Transfer',
    gstType: 'IGST',
    items: [{ description: 'Test item', qty: 1, unitPrice: 100, tax: 0, discount: 0 }],
  }, tokenA);

  if (attackRes.status >= 400) {
    console.log(`   ✅ PASS — Request correctly rejected. Status: ${attackRes.status}`);
    console.log(`   Message: "${attackRes.body?.message || attackRes.body}"`);
  } else {
    console.log(`   ❌ FAIL — Request SUCCEEDED (status ${attackRes.status}). Cross-tenant data leak!`);
    console.log(`   Leaked data on invoice:`, JSON.stringify({
      clientName: attackRes.body?.clientName,
      clientEmail: attackRes.body?.clientEmail,
      clientPhone: attackRes.body?.clientPhone,
      studentId: attackRes.body?.studentId,
    }));
    process.exit(1);
  }

  // 5. Tenant A creates their OWN student and invoices them (should succeed)
  console.log('5) Tenant A creates their own student...');
  const ownStudentRes = await request('POST', '/api/students', {
    name: `OwnStudent_${ts}`,
    email: `own_${ts}@test.com`,
    phone: '1111111111',
    course: 'Normal Course',
    fees: 30000,
  }, tokenA);
  if (ownStudentRes.status !== 201 && ownStudentRes.status !== 200) {
    console.error('   FAIL: Could not create own student:', ownStudentRes.status, JSON.stringify(ownStudentRes.body));
    process.exit(1);
  }
  const ownStudentId = ownStudentRes.body.id;
  console.log(`   OK — Own student created (id=${ownStudentId})`);

  console.log(`6) Tenant A creates invoice with own studentId=${ownStudentId}...`);
  const goodRes = await request('POST', '/api/invoices', {
    invoiceCategory: 'BC',
    studentId: ownStudentId,
    recipientType: 'student',
    issueDate: '2026-09-23',
    dueDate: '2026-10-23',
    currency: 'INR',
    amount: 200,
    clientName: 'Own Student',
    clientEmail: `own_${ts}@test.com`,
    clientPhone: '1111111111',
    clientCompany: 'Normal Course',
    clientAddress: '123 Good Street',
    paymentMethod: 'Bank Transfer',
    gstType: 'IGST',
    items: [{ description: 'Legit item', qty: 1, unitPrice: 200, tax: 0, discount: 0 }],
  }, tokenA);

  if (goodRes.status === 201 || goodRes.status === 200) {
    console.log(`   ✅ PASS — Own-tenant invoice created successfully (status ${goodRes.status})`);
  } else {
    console.log(`   ❌ FAIL — Could not create invoice with own student. Status: ${goodRes.status}`);
    console.log(`   Body:`, JSON.stringify(goodRes.body));
    process.exit(1);
  }

  // 7. Also test UPDATE path — Tenant A tries to update the invoice to point to Tenant B's student
  console.log(`7) Tenant A tries to UPDATE invoice to use Tenant B's studentId=${victimStudentId}...`);
  const invoiceId = goodRes.body.id;
  const updateAttackRes = await request('PUT', `/api/invoices/${invoiceId}`, {
    studentId: victimStudentId,
    clientName: 'Attacker Name',
    clientEmail: 'attacker@test.com',
  }, tokenA);

  if (updateAttackRes.status >= 400) {
    console.log(`   ✅ PASS — Update correctly rejected. Status: ${updateAttackRes.status}`);
    console.log(`   Message: "${updateAttackRes.body?.message || updateAttackRes.body}"`);
  } else {
    console.log(`   ❌ FAIL — Update SUCCEEDED (status ${updateAttackRes.status}). Cross-tenant leak on update!`);
    process.exit(1);
  }

  console.log('\n=== ALL TESTS PASSED ✅ ===');
}

run().catch((err) => {
  console.error('Test error:', err);
  process.exit(1);
});
