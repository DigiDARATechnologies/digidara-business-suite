import { PdfTextExtractor } from './extractors/pdfTextExtractor.js'; import { GroqExpenseExtractor } from './extractors/groqExpenseExtractor.js'; import { classifyExpense } from './expenseClassificationService.js'; import { confidenceFromExtraction, validateExpenseExtraction } from './expenseExtractionValidationService.js';
const pdf = new PdfTextExtractor(); const groq = new GroqExpenseExtractor();
export const extractExpenseDocument = async ({ buffer, mimeType, userId, adapter = groq }) => {
  let pdfText = ''; if (pdf.supports(mimeType)) pdfText = (await pdf.extract({ buffer })).text;
  const result = await adapter.extract({ buffer, mimeType, pdfText, userId }); const providerData = result.data || {}; const classification = classifyExpense(providerData); const combined = { ...providerData, ...classification };
  const { data, warnings } = validateExpenseExtraction(combined); if (result.warning) warnings.unshift(result.warning); const confidence = confidenceFromExtraction(data, warnings, classification);
  const items = Array.isArray(providerData.items) ? providerData.items.filter((item) => item && typeof item.description === 'string').slice(0, 100) : [];
  return { data: { ...data, ...confidence, rawExtraction: { provider: result.provider, fields: providerData }, validationWarnings: warnings }, items, status: warnings.length ? 'NeedsReview' : 'Extracted' };
};
