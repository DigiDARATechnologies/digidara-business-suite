const knowledge = {
  auth: {
    login: 'Use the Login page with a registered email and password. An invalid email or password returns an Invalid credentials message.',
    token: 'Protected pages and APIs require a JWT stored by the browser after login. No token or Not authorized means the session is missing, expired, or invalid; log in again.',
    logout: 'Use Logout in the sidebar. Logout clears the stored JWT and user session, then returns the user to the Login page.',
  },
  dashboard: {
    overview: 'Dashboard shows collected revenue from Paid invoices, pending invoice value, expenses, net profit, collection health, recent invoices, and monthly trends.',
    refresh: 'Dashboard data is loaded from the API. After a CRUD change, revisit or refresh Dashboard. If it stays stale, confirm the save succeeded and the backend is reachable.',
  },
  students: {
    create: 'Open Students from the sidebar, choose Add Student, enter the required name and email plus optional phone, course, fees, and status, then save.',
    manage: 'The Students page supports search, status/course filters, editing, deletion, and Excel export.',
    limitation: 'The current student model stores total fees but does not store payment transactions or a reliable outstanding balance.',
  },
  clients: {
    create: 'Open Clients from the sidebar, choose Add Client, enter the required client name and email plus company, project amount, and status, then save.',
    manage: 'The Clients page supports search, editing, deletion, and Excel export.',
    limitation: 'Client amount is a recorded project amount; it is not marked as paid or pending, and invoices are not linked to client records.',
  },
  invoices: {
    create: 'Open Invoices and choose Create Invoice. Select category and dates, enter client and line-item details, choose GST and payment status, review totals, then save.',
    status: 'On the Invoices page, use the Payment Status dropdown in the invoice row. Supported statuses are Paid, Unpaid, Pending, Overdue, Draft, and Cancelled.',
    statusMeanings: 'Paid means collected; Unpaid means not collected; Pending means awaiting completion or payment; Overdue means past due and unpaid; Draft means not finalized; Cancelled means voided.',
    pdf: 'On the Invoices page, use the download icon in the invoice row, or open Preview and choose Download PDF. The browser downloads the generated tax invoice PDF.',
    gst: 'Each line item calculates tax after discount. IGST shows the full tax as IGST; CGST + SGST splits the total tax equally between CGST and SGST.',
    signature: 'The authorized signature appears near the bottom of Invoice Preview and the generated PDF. If its image is unavailable, a signature line is shown.',
  },
  expenses: {
    create: 'Open Expenses from the sidebar, choose Record Expense, enter category, Direct or Indirect expense type, positive amount, date, and description, then save.',
    manage: 'The Expenses page supports search, Direct/Indirect summaries, editing, deletion, and Excel export.',
  },
  reports: {
    export: 'Open Reports, select the month and year, then choose PDF, Excel, or CSV from the page header.',
    contents: 'Reports summarize revenue, expenses, profit, invoice status, clients, students, monthly trends, and client revenue for the selected period.',
  },
  settings: {
    navigation: 'Open Settings from the sidebar. Configuration areas include Company Profile, User Profile, Invoice Settings, Theme, Notifications, and Security.',
  },
  chatbot: {
    usage: 'The DigiDARA AI Assistant answers live finance questions and provides ERP workflow, login, invoice, troubleshooting, and testing guidance.',
    connection: 'If the chatbot cannot connect, confirm the backend is running, VITE_API_BASE_URL points to the backend /api URL, the user is logged in, and the network permits the request.',
  },
  troubleshooting: {
    blankPage: 'Refresh once, confirm the frontend compiled without errors, check that VITE_API_BASE_URL is configured, and inspect the browser console. Log in again if the session expired.',
    unauthorized: 'A 401, Not authorized, or No token response means the JWT is missing, expired, or invalid. Log out and sign in again. If it persists, verify the backend JWT configuration.',
    chatbot: 'Confirm the backend is running and /api/chatbot is reachable, then log in again. The route is protected. Groq failures should return a rule-based fallback.',
    pdf: 'Allow browser downloads, retry from Invoice Preview, confirm the invoice contains valid data, and check the browser console. For a missing signature only, verify the signature asset or settings.',
    dashboard: 'Confirm the create/update request succeeded, refresh Dashboard, and verify the backend is reachable. Dashboard totals are recalculated from current invoice and expense records.',
  },
  testing: {
    login: 'Test valid login, invalid password, unknown email, empty fields, expired or missing token, logout, and protected-page redirect. Invalid credentials should show a clear error.',
    invoice: 'Test create, validation, generated number, GST totals, edit, every payment status, preview, PDF download, Excel export, filters, and delete confirmation.',
    crud: 'For each module test create, list refresh, search/filter, edit, validation errors, delete confirmation, cancellation, API failure handling, and export where available.',
    deployment: 'Before deployment test environment variables, production API URL, database connectivity, JWT expiry, CORS, authenticated routes, Groq timeout/fallback, secret scanning, builds, logs, responsive UI, PDF/export downloads, and backup/rollback.',
  },
};

const includesAny = (text, terms) => terms.some((term) => text.includes(term));

export const classifyIntent = (message) => {
  const text = String(message || '').toLowerCase();

  if (includesAny(text, ['test', 'testing', 'checklist', 'verify', 'qa ', 'quality assurance', 'before deployment'])) {
    return 'testing_help';
  }

  if (
    includesAny(text, ['total revenue', 'collected revenue', 'total expense', 'net profit', 'monthly profit', 'finance summary', 'financial status'])
    || includesAny(text, ['unpaid invoice', 'overdue invoice', 'pending payment', 'clients need follow-up'])
  ) {
    return 'finance_data';
  }

  if (
    includesAny(text, ['invalid password', 'invalid credentials', 'login', 'log in', 'logout', 'log out', 'no token', 'not authorized', 'unauthorized', 'jwt', 'session expired'])
  ) {
    return 'auth_help';
  }

  if (
    includesAny(text, ['page blank', 'blank page', 'not replying', 'not downloading', 'not download', 'not update', 'not loading', 'failed to load', 'cannot connect'])
    || (text.includes('why') && includesAny(text, ['error', 'api', 'chatbot', 'pdf', 'dashboard', 'page']))
  ) {
    return 'troubleshooting';
  }

  if (includesAny(text, ['invoice', 'payment status', 'paid status', 'unpaid status', 'gst', 'cgst', 'sgst', 'igst', 'signature', 'tax invoice', 'pdf'])) {
    return 'invoice_help';
  }

  if (
    includesAny(text, ['how do i', 'how to', 'where is', 'where can', 'add a student', 'add student', 'add a client', 'add client', 'record an expense', 'export report', 'settings page'])
    || includesAny(text, ['student module', 'client module', 'expense module', 'reports page', 'settings'])
  ) {
    return 'app_help';
  }

  return 'general_unknown';
};

export const getKnowledgeContext = (intent) => {
  const topicsByIntent = {
    app_help: ['dashboard', 'students', 'clients', 'expenses', 'reports', 'settings', 'chatbot'],
    auth_help: ['auth'],
    invoice_help: ['invoices'],
    navigation: ['dashboard', 'students', 'clients', 'invoices', 'expenses', 'reports', 'settings'],
    troubleshooting: ['troubleshooting', 'auth', 'chatbot'],
    testing_help: ['testing', 'auth', 'invoices'],
    unrelated: ['chatbot'],
    general_unknown: ['chatbot'],
  };

  return Object.fromEntries((topicsByIntent[intent] || []).map((topic) => [topic, knowledge[topic]]));
};

export const getKnowledgeFallback = (intent, message) => {
  const text = String(message || '').toLowerCase();

  if (intent === 'auth_help') {
    if (includesAny(text, ['invalid password', 'invalid credentials'])) return knowledge.auth.login;
    if (includesAny(text, ['no token', 'not authorized', 'unauthorized', 'jwt'])) return knowledge.auth.token;
    if (includesAny(text, ['logout', 'log out'])) return knowledge.auth.logout;
    return `${knowledge.auth.login} ${knowledge.auth.token}`;
  }

  if (intent === 'invoice_help') {
    if (text.includes('status')) return `${knowledge.invoices.status} ${knowledge.invoices.statusMeanings}`;
    if (includesAny(text, ['pdf', 'download'])) return knowledge.invoices.pdf;
    if (includesAny(text, ['gst', 'cgst', 'sgst', 'igst', 'tax'])) return knowledge.invoices.gst;
    if (text.includes('signature')) return knowledge.invoices.signature;
    return knowledge.invoices.create;
  }

  if (intent === 'troubleshooting') {
    if (text.includes('pdf')) return knowledge.troubleshooting.pdf;
    if (text.includes('chatbot')) return knowledge.troubleshooting.chatbot;
    if (includesAny(text, ['unauthorized', 'not authorized', 'token'])) return knowledge.troubleshooting.unauthorized;
    if (text.includes('dashboard')) return knowledge.troubleshooting.dashboard;
    return knowledge.troubleshooting.blankPage;
  }

  if (intent === 'testing_help') {
    if (text.includes('login') || text.includes('password')) return knowledge.testing.login;
    if (text.includes('invoice')) return knowledge.testing.invoice;
    if (text.includes('deployment')) return knowledge.testing.deployment;
    return knowledge.testing.crud;
  }

  if (intent === 'app_help') {
    if (text.includes('student')) return knowledge.students.create;
    if (text.includes('client')) return knowledge.clients.create;
    if (text.includes('expense')) return knowledge.expenses.create;
    if (text.includes('report') || text.includes('export')) return knowledge.reports.export;
    if (text.includes('setting')) return knowledge.settings.navigation;
    return knowledge.dashboard.overview;
  }

  return 'I can help with DigiDARA ERP finance data, students, clients, invoices, expenses, reports, settings, login, troubleshooting, and testing. Please ask a question about this application.';
};

export default knowledge;
