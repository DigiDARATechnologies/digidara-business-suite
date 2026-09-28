

async function testRateLimit() {
  const url = 'http://localhost:5001/api/auth/login';
  
  console.log("TEST 1: Same IP, Different Emails (Should NOT block)");
  let blockedTest1 = false;
  for (let i = 0; i < 25; i++) {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'X-Forwarded-For': '192.168.1.100'
      },
      body: JSON.stringify({ email: `user${i}@example.com`, password: 'password123' })
    });
    if (res.status === 429) {
      blockedTest1 = true;
      console.log(`❌ Failed: Blocked at attempt ${i + 1}`);
      break;
    }
  }
  if (!blockedTest1) console.log("✅ Passed: Different users on same IP are NOT blocked by each other.");

  console.log("\nTEST 2: Same IP, Same Email (Should BLOCK at attempt 21)");
  let blockedTest2At = -1;
  for (let i = 0; i < 25; i++) {
    const res = await fetch(url, {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'X-Forwarded-For': '192.168.1.101'
      },
      body: JSON.stringify({ email: 'target@example.com', password: 'password123' })
    });
    if (res.status === 429) {
      blockedTest2At = i + 1;
      break;
    }
  }
  if (blockedTest2At === 21) {
    console.log("✅ Passed: Blocked exactly at attempt 21.");
  } else {
    console.log(`❌ Failed: Blocked at attempt ${blockedTest2At} instead of 21.`);
  }

}

testRateLimit().catch(console.error);
