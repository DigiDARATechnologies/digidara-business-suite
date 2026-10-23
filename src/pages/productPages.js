import {
  Users, UserPlus, CalendarCheck, Wallet, Bot, ClipboardCheck, TrendingUp, FileText, BellRing,
  Receipt, LineChart, MessageSquare, BarChart3, FolderOpen,
} from 'lucide-react'

// Content for the "coming soon" product landing pages (/ai-people-management, /ai-finance)
export const PRODUCT_PAGES = {
  people: {
    title: 'AI People Management',
    color: '#14b8a6',
    heroTitle: ['Run your people,', 'not your paperwork.'],
    heroText:
      'AI-powered HR for growing Indian businesses. Hiring, attendance, leave, payroll support and employee questions — handled in one simple place, so you can focus on the people who make your business work.',
    preview: {
      label: 'AI HR Assistant · preview',
      rows: [
        { from: 'user', text: 'How many leaves do I have left?' },
        { from: 'bot', text: 'Hi Karthik 👋 You have 8 days of casual leave left this year. Want me to apply for you?' },
        { from: 'user', text: 'Yes, 14th and 15th please.' },
        { from: 'bot', text: 'Done ✅ Sent to your manager for approval. I will let you know once it is approved.' },
      ],
    },
    problemsTitle: 'Managing a team should not feel like a second job',
    problems: [
      { icon: ClipboardCheck, title: 'Attendance in notebooks and chats', text: 'Hours lost counting who came, who left early and who is on leave — and still disagreements at month end.' },
      { icon: UserPlus, title: 'Hiring that drags on', text: 'Resumes pile up, interviews get missed and good candidates go elsewhere while you are busy running the business.' },
      { icon: Wallet, title: 'Payroll stress every month', text: 'Salary calculations, deductions and payslips eat days of effort and one small mistake costs trust.' },
      { icon: MessageSquare, title: 'The same questions, every day', text: '“What is my leave balance?” “Where is my payslip?” — your HR time goes to answering the obvious.' },
    ],
    featuresTitle: 'Everything your team needs, in one place',
    features: [
      { icon: UserPlus, title: 'Smart hiring', text: 'Post jobs, collect applications, let AI shortlist matching resumes and schedule interviews for you.' },
      { icon: FolderOpen, title: 'Easy onboarding', text: 'Digital joining forms, document collection and checklists so every new hire feels welcome from day one.' },
      { icon: CalendarCheck, title: 'Attendance & leave', text: 'Simple check-in, shifts, leave requests and approvals — with a clear record for everyone.' },
      { icon: Wallet, title: 'Payroll support', text: 'Salary structures, deductions and payslips prepared accurately so month-end stops being a scramble.' },
      { icon: Bot, title: 'AI HR assistant', text: 'Employees ask on chat about leave, payslips and policies and get instant, friendly answers — 24/7.' },
      { icon: TrendingUp, title: 'People insights', text: 'See attendance patterns, leave trends and team health at a glance to make confident decisions.' },
    ],
    stepsTitle: 'Simple to start. Easy to love.',
    steps: [
      { title: 'Add your team', text: 'Import your employees or add them in minutes.' },
      { title: 'Set your rules', text: 'Define shifts, leave policies and salary structures once.' },
      { title: 'Let AI handle the routine', text: 'Attendance, leave and everyday questions run on autopilot.' },
      { title: 'Lead with insight', text: 'Review clear reports and spend your time on people, not paperwork.' },
    ],
    whoTitle: 'Built for the way Indian businesses work',
    who: ['Retail shops & showrooms', 'Clinics & hospitals', 'Schools & institutes', 'Factories & workshops', 'Agencies & consultants', 'Restaurants & hotels', 'Startups', 'Growing MSMEs'],
    faqs: [
      ['When will AI People Management launch?', 'We are building it right now and will launch soon. Contact us to join the early-access list and be among the first to try it.'],
      ['Who is it for?', 'It is designed for small and growing businesses in India that want professional HR without a big HR team.'],
      ['Will it work with WhatsApp?', 'Yes — the AI HR assistant is planned to answer employee questions on the chat apps they already use.'],
      ['Will it connect with the rest of the DigiDARA suite?', 'That is the plan. People and Finance are being built to work together with your chatbots, automation and AI CRM.'],
      ['How much will it cost?', 'Pricing will be simple and made for MSMEs. Early-access members will hear from us first.'],
      ['Is employee data safe?', 'Protecting employee information is a core design goal. See our Privacy Policy for how we handle data.'],
    ],
  },

  finance: {
    title: 'AI Finance',
    color: '#eab308',
    heroTitle: ['Know your money.', 'Get paid on time.'],
    heroText:
      'Simple AI finance tools for Indian MSMEs. Create invoices, follow up on payments automatically, track expenses and understand your cash flow — without needing to be an accountant.',
    preview: {
      label: 'AI Finance assistant · preview',
      rows: [
        { from: 'user', text: 'How much is pending from Sharma Traders?' },
        { from: 'bot', text: 'Sharma Traders has 2 unpaid invoices. The older one is 12 days overdue.' },
        { from: 'user', text: 'Send them a reminder.' },
        { from: 'bot', text: 'Done ✅ A polite reminder with the payment link has been sent on WhatsApp.' },
      ],
    },
    problemsTitle: 'Most small businesses do not fail from lack of sales — they run short of cash',
    problems: [
      { icon: BellRing, title: 'Chasing payments', text: 'Awkward calls and endless messages just to collect what you have already earned.' },
      { icon: FileText, title: 'Invoices in spreadsheets', text: 'Manual bills, copy-paste errors and no clear view of what is paid and what is pending.' },
      { icon: Receipt, title: 'Expenses nobody tracks', text: 'Receipts get lost and costs quietly add up until the numbers do not make sense.' },
      { icon: LineChart, title: 'No idea of cash flow', text: 'You find out you are short only when a payment is already due.' },
    ],
    featuresTitle: 'Clear money, calm mind',
    features: [
      { icon: FileText, title: 'Easy invoicing', text: 'Create professional, GST-ready invoices in seconds and share them instantly with a payment link.' },
      { icon: BellRing, title: 'Automatic payment reminders', text: 'Polite reminders go out on WhatsApp or email at the right time, so you do not have to chase.' },
      { icon: Receipt, title: 'Expense tracking', text: 'Capture receipts and let AI sort every expense into the right category.' },
      { icon: LineChart, title: 'Cash-flow insights', text: 'See what is coming in, what is going out and what to expect next month — before it surprises you.' },
      { icon: MessageSquare, title: 'Ask your books', text: 'Ask questions in plain language — “who owes me money?” — and get an instant answer.' },
      { icon: BarChart3, title: 'Simple reports', text: 'Sales, outstanding payments and expenses in clear reports your accountant will also appreciate.' },
    ],
    stepsTitle: 'From first invoice to full clarity',
    steps: [
      { title: 'Add your business', text: 'Set up your details and customers in minutes.' },
      { title: 'Create and send invoices', text: 'Bill customers and share payment links instantly.' },
      { title: 'Let reminders do the chasing', text: 'AI follows up politely until you are paid.' },
      { title: 'See the full picture', text: 'Track expenses and cash flow from one simple dashboard.' },
    ],
    whoTitle: 'For every business that sends an invoice',
    who: ['Traders & distributors', 'Retail & wholesale', 'Clinics & services', 'Training institutes', 'Agencies & freelancers', 'Manufacturers', 'Contractors', 'Growing MSMEs'],
    faqs: [
      ['When will AI Finance launch?', 'We are building it right now and will launch soon. Contact us to join the early-access list and be among the first to try it.'],
      ['Do I need to know accounting?', 'No. AI Finance is designed to be simple enough for business owners who are not accountants.'],
      ['Will it send payment reminders automatically?', 'Yes — automatic, polite reminders on WhatsApp and email are a core part of the product plan.'],
      ['Will it work with the DigiDARA suite?', 'That is the plan. Your WhatsApp automation, voice agents and AI CRM are meant to work together with Finance.'],
      ['How much will it cost?', 'Pricing will be simple and made for MSMEs. Early-access members will hear from us first.'],
      ['Is my financial data safe?', 'Protecting your business data is a core design goal. See our Privacy Policy for how we handle data.'],
    ],
  },
}

