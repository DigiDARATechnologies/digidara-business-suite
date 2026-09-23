const http = require('http');

const run = () => {
  const req = http.request({
    hostname: 'localhost',
    port: 5000,
    path: '/api/auth/login',
    method: 'POST',
    headers: {'Content-Type': 'application/json'}
  }, res => {
    let data = '';
    res.on('data', d => data += d);
    res.on('end', () => {
      const parsed = JSON.parse(data);
      const token = parsed.token;
      
      const invoiceData = {
        invoiceCategory: 'BC',
        studentId: 1, // assuming there's a student with ID 1
        recipientType: 'student',
        invoiceNumber: 'DD/BC/26-27/0002',
        issueDate: '2026-09-23',
        dueDate: '2026-10-23',
        currency: 'INR',
        amount: 100,
        clientName: 'Test Student',
        clientEmail: 'student@example.com',
        clientPhone: '1234567890',
        clientCompany: 'Course',
        clientAddress: '123 Street',
        paymentMethod: 'Bank Transfer',
        gstType: 'IGST',
        notes: '',
        terms: '',
        items: [{ description: 'Test', qty: 1, unitPrice: 100, tax: 0, discount: 0 }]
      };
      
      const createReq = http.request({
        hostname: 'localhost',
        port: 5000,
        path: '/api/invoices',
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        }
      }, createRes => {
        let cd = '';
        createRes.on('data', d => cd += d);
        createRes.on('end', () => {
          console.log('Status:', createRes.statusCode);
          console.log('Body:', cd);
        });
      });
      createReq.write(JSON.stringify(invoiceData));
      createReq.end();
    });
  });
  
  req.write(JSON.stringify({ email: 'admin@digidara.com', password: 'password' }));
  req.end();
};
run();
