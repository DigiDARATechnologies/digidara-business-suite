import { run } from 'node:test';

run({ files: ['tests/integration/payments/paymentFoundation.test.js'] })
  .on('test:fail', (data) => {
    console.log('FAIL:', data.name);
    console.log(data.details.error);
  });
