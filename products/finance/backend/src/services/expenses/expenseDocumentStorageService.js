import crypto from 'node:crypto'; import path from 'node:path'; import fs from 'node:fs/promises'; import { fileURLToPath } from 'node:url';
const backendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..'); export const expenseStorageRoot = path.join(backendRoot, 'storage', 'expense-documents');
export const maxExpenseUploadBytes = () => { const mb = Number(process.env.EXPENSE_UPLOAD_MAX_MB || 10); return Math.floor((Number.isFinite(mb) && mb > 0 ? Math.min(mb, 50) : 10) * 1024 * 1024); };
const signatures = [{ mime: 'application/pdf', ext: '.pdf', matches: (b) => b.subarray(0, 5).toString() === '%PDF-' }, { mime: 'image/png', ext: '.png', matches: (b) => b.length >= 8 && b.subarray(0, 8).equals(Buffer.from([137,80,78,71,13,10,26,10])) }, { mime: 'image/jpeg', ext: '.jpg', matches: (b) => b.length >= 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff }];
export const validateExpenseUpload = ({ buffer, originalFilename, declaredMimeType }) => {
  if (!Buffer.isBuffer(buffer) || !buffer.length) throw Object.assign(new Error('Upload a non-empty JPG, PNG, or PDF document.'), { statusCode: 400 });
  if (buffer.length > maxExpenseUploadBytes()) throw Object.assign(new Error(`Document exceeds the ${Math.round(maxExpenseUploadBytes() / 1048576)} MB upload limit.`), { statusCode: 413 });
  const originalExt = path.extname(String(originalFilename || '')).toLowerCase(); const signature = signatures.find((item) => item.matches(buffer));
  if (!signature) throw Object.assign(new Error('The file content is not a valid JPG, PNG, or PDF.'), { statusCode: 415 });
  const allowedExt = signature.mime === 'image/jpeg' ? ['.jpg', '.jpeg'] : [signature.ext]; if (!allowedExt.includes(originalExt)) throw Object.assign(new Error('Filename extension does not match the uploaded document content.'), { statusCode: 415 });
  if (declaredMimeType && declaredMimeType !== 'application/octet-stream' && declaredMimeType !== signature.mime) throw Object.assign(new Error('Declared MIME type does not match the uploaded document content.'), { statusCode: 415 });
  return { mimeType: signature.mime, extension: signature.ext, safeOriginalFilename: path.basename(String(originalFilename)).slice(0, 255), sha256Hash: crypto.createHash('sha256').update(buffer).digest('hex') };
};
export const storeExpenseDocument = async (buffer, extension) => { await fs.mkdir(expenseStorageRoot, { recursive: true }); const storedFilename = `${crypto.randomUUID()}${extension}`; const absolutePath = path.join(expenseStorageRoot, storedFilename); await fs.writeFile(absolutePath, buffer, { flag: 'wx', mode: 0o600 }); return { storedFilename, storagePath: storedFilename, absolutePath }; };
export const resolveStoredDocumentPath = (storagePath) => { const resolved = path.resolve(expenseStorageRoot, String(storagePath || '')); if (path.dirname(resolved) !== path.resolve(expenseStorageRoot)) throw Object.assign(new Error('Invalid document storage path.'), { statusCode: 400 }); return resolved; };
export const removeStoredDocument = async (absolutePath) => { try { await fs.unlink(absolutePath); } catch (error) { if (error.code !== 'ENOENT') throw error; } };
