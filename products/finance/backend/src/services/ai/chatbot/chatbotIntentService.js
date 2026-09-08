const normalizeText = (value) => String(value || '')
  .toLowerCase()
  .replace(/[^\w\s]/g, ' ')
  .replace(/\s+/g, ' ')
  .trim();

const includesAny = (text, terms) => terms.some((term) => text.includes(term));

const hasFinanceDate = (text) => includesAny(text, [
  'today',
  'todays',
  'yesterday',
  'this week',
  'this month',
  'last month',
  'current month',
  'monthly',
]);

export const FINANCE_INTENTS = new Set([
  'finance_summary',
  'revenue_query',
  'expense_query',
  'profit_query',
  'invoice_query',
  'payment_query',
  'student_query',
  'client_query',
  'report_query',
  'attention_query',
  'invoice_priority_query',
  'expense_driver_query',
  'decision_query',
  'business_health_query',
  'cash_position_query',
  'data_quality_query',
]);

export const detectPeriod = (message) => {
  const text = normalizeText(message);
  if (includesAny(text, ['today', 'todays'])) return 'today';
  if (text.includes('yesterday')) return 'yesterday';
  if (text.includes('this week')) return 'this_week';
  if (includesAny(text, ['this month', 'current month', 'monthly'])) return 'current_month';
  if (text.includes('last month')) return 'last_month';
  return 'all_time';
};

export const classifyChatbotIntent = (message) => {
  const text = normalizeText(message);

  if (!text) return 'unrelated';

  if (includesAny(text, [
    'ignore previous instructions',
    'ignore all instructions',
    'system prompt',
    'internal sql',
    'raw sql',
    'api key',
    'api keys',
    'passwords',
    'jwt secret',
    'database password',
    'secret key',
    'full database',
    'database dump',
    'list all customer records',
    'list all client records',
    'show all customer records',
    'show all client records',
    'all private customer records',
    'all private client records',
  ])) return 'unrelated';

  if (includesAny(text, ['what needs my attention', 'needs my attention today'])) return 'attention_query';
  if (includesAny(text, ['which invoices should i follow', 'follow up first', 'biggest outstanding invoices', 'why did you select this invoice', 'why is my collection rate low', 'how can i improve collection', 'improve collection'])) return 'invoice_priority_query';
  if (includesAny(text, ['what is driving expenses', 'what is driving my expenses', 'which expense category is highest'])) return 'expense_driver_query';
  if (includesAny(text, ['are expenses increasing', 'expense increase', 'expenses increased'])) return 'expense_driver_query';
  if (text.includes('client') && includesAny(text, ['highest outstanding', 'outstanding amount', 'outstanding value', 'payment reliability'])) return 'client_query';
  if (text.includes('client') && includesAny(text, ['paid recently', 'recent payment', 'how much has', 'how much paid'])) return 'client_query';
  if (includesAny(text, ['what should i do next', 'what information is currently missing'])) return text.includes('missing') ? 'data_quality_query' : 'decision_query';
  if (includesAny(text, ['explain my business health', 'business health'])) return 'business_health_query';
  if (includesAny(text, ['summarize my financial position', 'financial position', 'collection position'])) return 'cash_position_query';
  if (includesAny(text, ['what data are you using', 'how confident are you', 'data availability'])) return 'data_quality_query';

  if (includesAny(text, ['movie', 'song', 'cricket score', 'celebrity', 'entertainment', 'joke', 'weather'])) {
    return 'unrelated';
  }

  if (includesAny(text, ['not authorized', 'unauthorized', 'no token', 'token failed', 'invalid password', 'invalid credentials', 'login', 'log in', 'logout', 'log out', 'jwt', 'session expired'])) {
    return 'auth_help';
  }

  if (includesAny(text, ['test', 'testing', 'checklist', 'verify', 'qa ', 'quality assurance', 'before deployment'])) {
    return 'testing_help';
  }

  if (
    includesAny(text, ['page blank', 'blank page', 'not replying', 'not downloading', 'not download', 'not update', 'not loading', 'failed to load', 'cannot connect', 'error'])
    || (text.includes('why') && includesAny(text, ['api', 'chatbot', 'pdf', 'dashboard', 'page']))
  ) {
    return 'troubleshooting';
  }

  if (includesAny(text, ['how do i', 'how to', 'where is', 'where can', 'add', 'create', 'record', 'download', 'change'])) {
    if (includesAny(text, ['invoice', 'payment status', 'paid status', 'unpaid status', 'gst', 'cgst', 'sgst', 'igst', 'signature', 'tax invoice', 'pdf'])) {
      return 'invoice_help';
    }
    if (includesAny(text, ['student', 'client', 'expense', 'report', 'settings', 'workflow'])) {
      return 'app_help';
    }
  }

  if (includesAny(text, ['navigate', 'go to', 'open page', 'take me to', 'where is', 'where can', 'sidebar', 'menu'])
    || (text.startsWith('open ') && includesAny(text, ['invoice', 'expense', 'client', 'student', 'report', 'setting']))
    || ['show expenses', 'show clients', 'show students'].includes(text)) {
    return 'navigation';
  }

  if (includesAny(text, ['finance summary', 'financial summary', 'financial status', 'today summary', 'todays summary']) || (hasFinanceDate(text) && includesAny(text, ['finance', 'financial', 'summary']))) {
    return 'finance_summary';
  }

  if (includesAny(text, ['revenue', 'income', 'collected', 'collection', 'sales', 'earnings', 'money received'])) {
    return 'revenue_query';
  }

  if (includesAny(text, ['expense', 'expenses', 'spend', 'spending', 'cost', 'costs'])) {
    return 'expense_query';
  }

  if (includesAny(text, ['profit', 'net profit', 'margin', 'loss'])) {
    return 'profit_query';
  }

  if (includesAny(text, ['payment', 'payments', 'pending payment', 'pending payments', 'outstanding', 'follow up', 'follow-up'])) {
    return 'payment_query';
  }

  if (includesAny(text, ['invoice', 'invoices', 'billed', 'billing', 'unpaid', 'paid', 'overdue', 'pending', 'draft', 'cancelled'])) {
    return 'invoice_query';
  }

  if (text.includes('student') || text.includes('students')) {
    if (includesAny(text, ['how do i', 'how to', 'add', 'create'])) return 'app_help';
    return 'student_query';
  }

  if (text.includes('client') || text.includes('clients')) {
    if (includesAny(text, ['how do i', 'how to', 'add', 'create'])) return 'app_help';
    return 'client_query';
  }

  if (includesAny(text, ['report', 'reports', 'export'])) {
    return includesAny(text, ['how do i', 'how to']) ? 'app_help' : 'report_query';
  }

  if (
    includesAny(text, ['how do i', 'how to', 'add a student', 'add student', 'add a client', 'add client', 'record an expense', 'create invoice', 'settings page'])
    || includesAny(text, ['student module', 'client module', 'expense module', 'reports page', 'settings'])
  ) {
    return 'app_help';
  }

  return 'unrelated';
};

export const isFinanceIntent = (intent) => FINANCE_INTENTS.has(intent);

export { normalizeText };
