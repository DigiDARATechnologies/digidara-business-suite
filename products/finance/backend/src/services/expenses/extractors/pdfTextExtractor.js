import zlib from 'node:zlib';
import { getDocument } from 'pdfjs-dist/legacy/build/pdf.mjs';
import { DocumentExtractor } from './documentExtractor.js';

const cleanText = (value) => String(value || '')
  .replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, '')
  .replace(/[ \t]+\n/g, '\n')
  .trim()
  .slice(0, 50000);

const unescapePdf = (value) => value
  .replace(/\\([nrtbf()\\])/g, (_match, token) => ({
    n: '\n', r: '\r', t: '\t', b: '\b', f: '\f', '(': '(', ')': ')', '\\': '\\',
  }[token]))
  .replace(/\\[0-7]{1,3}/g, (octal) => String.fromCharCode(parseInt(octal.slice(1), 8)));

const stringsFromContent = (text) => [
  ...text.matchAll(/\((?:\\.|[^\\)])*\)\s*(?:Tj|'|")/g),
].map((match) => unescapePdf(match[0].slice(1, match[0].lastIndexOf(')')))).concat(
  [...text.matchAll(/\[(.*?)\]\s*TJ/gs)].flatMap((match) => (
    [...match[1].matchAll(/\((?:\\.|[^\\)])*\)/g)]
      .map((part) => unescapePdf(part[0].slice(1, -1)))
  )),
);

const legacyTextFallback = (buffer) => {
  const latin = buffer.toString('latin1');
  const chunks = stringsFromContent(latin);
  for (const match of latin.matchAll(/stream\r?\n([\s\S]*?)\r?\nendstream/g)) {
    try {
      const inflated = zlib.inflateSync(Buffer.from(match[1], 'latin1')).toString('latin1');
      chunks.push(...stringsFromContent(inflated));
    } catch {
      // Non-Flate streams are ignored. PDF content is parsed, never executed.
    }
  }
  return cleanText(chunks.join('\n'));
};

const extractWithPdfJs = async (buffer) => {
  const loadingTask = getDocument({
    data: new Uint8Array(buffer),
    isEvalSupported: false,
    useSystemFonts: true,
  });
  const document = await loadingTask.promise;
  const pages = [];
  try {
    for (let pageNumber = 1; pageNumber <= document.numPages; pageNumber += 1) {
      const page = await document.getPage(pageNumber);
      const content = await page.getTextContent();
      pages.push(content.items.map((item) => item.str || '').join(' '));
      page.cleanup();
    }
  } finally {
    await document.destroy();
  }
  return cleanText(pages.join('\n'));
};

export class PdfTextExtractor extends DocumentExtractor {
  supports(mimeType) {
    return mimeType === 'application/pdf';
  }

  async extract({ buffer }) {
    try {
      const text = await extractWithPdfJs(buffer);
      if (text) return { text, provider: 'pdf-text' };
    } catch {
      // Preserve support for minimal PDFs and return a safe empty result for scanned documents.
    }
    return { text: legacyTextFallback(buffer), provider: 'pdf-text' };
  }
}
