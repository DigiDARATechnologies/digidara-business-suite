import { DocumentExtractor } from './documentExtractor.js';

const endpoint = 'https://api.groq.com/openai/v1/chat/completions';
const CURRENT_EXPENSE_MODEL = 'qwen/qwen3.8-27b';
const RETIRED_EXPENSE_MODELS = new Set(['qwen/qwen3.6-27b', 'llama-3.3-70b-versatile']);
const schema = 'Return only JSON with nullable keys: vendorName, documentNumber, documentDate (YYYY-MM-DD), dueDate (YYYY-MM-DD), currency (3-letter code), subtotal, taxAmount, totalAmount, paymentMethod, description, taxRegistrationNumber, projectReference, items (array of description, quantity, unitPrice, taxAmount, totalAmount). Never infer a value that is not visible.';

const parseJson = (content) => {
  const cleaned = String(content || '').trim().replace(/^```(?:json)?/i, '').replace(/```$/, '').trim();
  const parsed = JSON.parse(cleaned);
  if (!parsed || Array.isArray(parsed) || typeof parsed !== 'object') {
    throw new Error('Extraction provider returned an invalid JSON object.');
  }
  return parsed;
};

const configuredModel = (mimeType) => mimeType === 'application/pdf'
  ? (process.env.GROQ_EXPENSE_TEXT_MODEL || process.env.GROQ_MODEL || CURRENT_EXPENSE_MODEL)
  : (process.env.GROQ_EXPENSE_VISION_MODEL || CURRENT_EXPENSE_MODEL);

export const resolveExpenseModel = (mimeType) => {
  const model = configuredModel(mimeType).trim();
  return RETIRED_EXPENSE_MODELS.has(model) ? CURRENT_EXPENSE_MODEL : model;
};

const providerError = async (response) => {
  let detail = '';
  try {
    const payload = await response.json();
    detail = payload?.error?.message ? ` ${payload.error.message}` : '';
  } catch {
    // The status code is enough when the provider does not return JSON.
  }
  return new Error(`Extraction provider returned status ${response.status}.${detail}`);
};

export class GroqExpenseExtractor extends DocumentExtractor {
  supports(mimeType) {
    return ['image/jpeg', 'image/png', 'application/pdf'].includes(mimeType);
  }

  async extract({ buffer, mimeType, pdfText, userId }) {
    if (String(process.env.GROQ_DISABLED || '').toLowerCase() === 'true' || !process.env.GROQ_API_KEY) {
      return { data: {}, provider: 'none', warning: 'AI extraction is not configured; manual review is required.' };
    }

    const model = resolveExpenseModel(mimeType);
    if (mimeType === 'application/pdf' && !pdfText?.trim()) {
      return { data: {}, provider: 'pdf-text', warning: 'No embedded PDF text was found. Scanned PDF OCR is not available.' };
    }

    const controller = new AbortController();
    const timeout = setTimeout(
      () => controller.abort(),
      Math.min(Math.max(Number(process.env.EXPENSE_EXTRACTION_TIMEOUT_MS || 20000), 3000), 30000),
    );
    const content = mimeType === 'application/pdf'
      ? `${schema}\n\nDocument text:\n${pdfText.slice(0, 30000)}`
      : [
          { type: 'text', text: schema },
          { type: 'image_url', image_url: { url: `data:${mimeType};base64,${buffer.toString('base64')}` } },
        ];

    try {
      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${process.env.GROQ_API_KEY}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model,
          messages: [{ role: 'user', content }],
          temperature: 0,
          response_format: { type: 'json_object' },
          max_completion_tokens: 800,
          user: String(userId),
        }),
        signal: controller.signal,
      });
      if (!response.ok) throw await providerError(response);
      const payload = await response.json();
      return {
        data: parseJson(payload?.choices?.[0]?.message?.content),
        provider: `groq:${model}`,
      };
    } catch (error) {
      if (error.name === 'AbortError') throw new Error('Extraction provider timed out.');
      throw error;
    } finally {
      clearTimeout(timeout);
    }
  }
}

export { parseJson as parseExpenseExtractionJson, CURRENT_EXPENSE_MODEL };
