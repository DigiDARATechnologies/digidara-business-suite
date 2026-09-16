import asyncHandler from '../../middleware/asyncHandler.js';
import { classifyChatbotIntent, isFinanceIntent } from '../../services/ai/chatbot/chatbotIntentService.js';
import { buildFinanceContext, buildFinanceFallbackReply } from '../../services/finance/financeContextService.js';
import { getGroqReply } from '../../services/ai/chatbot/groqService.js';
import { getKnowledgeContext, getKnowledgeFallback } from '../../services/ai/chatbot/erpKnowledgeBase.js';
import Invoice from '../../models/Invoice.js';
import { Op } from 'sequelize';
import EntitlementService from '../../services/saas/entitlementService.js';
import sequelize from '../../config/db.js';

const containsUnsafeFinanceModelOutput = (text) => /\d|₹|\b(?:rs\.?|inr|rupees?|percent|select|insert|update|delete|drop|alter|create|truncate)\b/i.test(String(text || ''));

const buildNavigationReply = async (message, tenantId) => {
  const text = String(message || '').toLowerCase();
  const invoiceNumberMatch = String(message || '').match(/\b(?:DD[\w/-]*\d|invoice\s+([\w/-]+))\b/i);
  if (text.includes('invoice') && invoiceNumberMatch && !text.includes('unpaid')) {
    const token = invoiceNumberMatch[1] || invoiceNumberMatch[0];
    const invoice = await Invoice.findOne({ where: { tenantId, invoiceNumber: { [Op.like]: `%${token.replace(/^invoice\s+/i, '')}%` } }, attributes: ['id', 'invoiceNumber'] });
    if (invoice) return { reply: `Opening invoice ${invoice.invoiceNumber}.`, route: `/invoice/${invoice.id}` };
  }
  if (text.includes('invoice')) return { reply: 'Opening the invoice workspace with the requested safe filter.', route: text.includes('unpaid') ? '/invoice?status=Unpaid' : '/invoice' };
  if (text.includes('expense')) return { reply: 'Open Expenses from the sidebar to record, edit, search, and export expenses.', route: '/expenses' };
  if (text.includes('student')) return { reply: 'Open Students from the sidebar to add, edit, search, filter, or export student records.', route: '/student-finance' };
  if (text.includes('client')) return { reply: 'Open Clients from the sidebar to add, edit, search, or export client records.', route: '/client-finance' };
  if (text.includes('report')) return { reply: 'Open Reports from the sidebar to review monthly finance summaries and export PDF, Excel, or CSV files.', route: '/reports' };
  if (text.includes('setting')) return { reply: 'Open Settings from the sidebar for company profile, user profile, invoice settings, theme, notifications, and security.', route: '/settings' };
  return { reply: 'Use the sidebar to open Dashboard, Students, Clients, Invoices, Expenses, Reports, or Settings.', route: null };
};

export const askChatbot = asyncHandler(async (req, res) => {
  const message = typeof req.body?.message === 'string' ? req.body.message.trim() : '';

  if (!message) {
    return res.status(400).json({
      reply: 'Please enter a message.',
      intent: 'empty_message',
      source: 'validation',
      fallbackUsed: true,
    });
  }

  if (message.length > 500) {
    return res.status(400).json({
      reply: 'Please keep chatbot messages to 500 characters or fewer.',
      intent: 'message_too_long',
      source: 'validation',
      fallbackUsed: true,
    });
  }

  const intent = classifyChatbotIntent(message);

  if (isFinanceIntent(intent)) {
    const financeContext = await buildFinanceContext({ intent, message }, req.user.tenantId);
    const fallbackReply = buildFinanceFallbackReply(financeContext, message);
    let reply = fallbackReply;
    let fallbackUsed = false;

    try {
      const qualitative = await getGroqReply({
        message,
        intent,
        financeContext,
        userId: req.user?.id,
      });
      if (qualitative && !containsUnsafeFinanceModelOutput(qualitative)) {
        reply = `${fallbackReply} ${qualitative}`;
        
        await sequelize.transaction(async (transaction) => {
          const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('ai_chatbot');
          await EntitlementService.incrementUsage(req.user.tenantId, 'ai_chatbot', 1, periodStart, periodEnd, transaction);
        });
      } else {
        fallbackUsed = true;
      }
    } catch (error) {
      fallbackUsed = true;
      console.error('Groq chatbot fallback:', error.message);
    }

    return res.status(200).json({
      reply,
      intent,
      source: 'live_database',
      period: financeContext.period,
      data: financeContext.data,
      fallbackUsed,
    });
  }

  if (intent === 'navigation') {
    const navigation = await buildNavigationReply(message, req.user.tenantId);
    return res.status(200).json({
      reply: navigation.reply,
      intent,
      source: 'navigation',
      route: navigation.route,
      fallbackUsed: true,
    });
  }

  if (intent === 'unrelated') {
    return res.status(200).json({
      reply: 'I can help with DigiDARA finance data, invoices, expenses, students, clients, reports, login, troubleshooting, and ERP workflows. I cannot help with unrelated topics or secrets.',
      intent,
      source: 'scope_guard',
      fallbackUsed: true,
    });
  }

  const knowledgeContext = getKnowledgeContext(intent);
  const fallbackReply = getKnowledgeFallback(intent, message);
  let reply = fallbackReply;
  let fallbackUsed = false;

  try {
    reply = await getGroqReply({
      message,
      intent,
      knowledgeContext,
      userId: req.user?.id,
    }) || fallbackReply;
    fallbackUsed = reply === fallbackReply;
    
    if (!fallbackUsed) {
      await sequelize.transaction(async (transaction) => {
        const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('ai_chatbot');
        await EntitlementService.incrementUsage(req.user.tenantId, 'ai_chatbot', 1, periodStart, periodEnd, transaction);
      });
    }
  } catch (error) {
    fallbackUsed = true;
    console.error('Groq chatbot fallback:', error.message);
  }

  return res.status(200).json({
    reply,
    intent,
    source: 'erp_knowledge_base',
    fallbackUsed,
  });
});
