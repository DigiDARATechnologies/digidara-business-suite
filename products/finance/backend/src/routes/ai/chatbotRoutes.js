import express from 'express';
import { askChatbot } from '../../controllers/ai/chatbotController.js';
import { protect } from '../../middleware/authMiddleware.js';
import { requireEntitlement } from '../../middleware/entitlementMiddleware.js';
import { chatbotRateLimit } from '../../middleware/chatbotRateLimit.js';

const router = express.Router();

const validateChatbotMessage = (req, res, next) => {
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

  return next();
};

router.post('/', protect, requireEntitlement('ai_chatbot'), validateChatbotMessage, chatbotRateLimit, askChatbot);

export default router;
