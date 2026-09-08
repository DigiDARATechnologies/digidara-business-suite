import crypto from 'node:crypto';
import path from 'node:path';
import fs from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

const backendRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../..');
export const contractStorageRoot = path.join(backendRoot, 'storage', 'contract-documents');
export const maxContractUploadBytes = () => {
  const mb = Number(process.env.CONTRACT_UPLOAD_MAX_MB || 10);
  return Math.floor((Number.isFinite(mb) && mb > 0 ? Math.min(mb, 50) : 10) * 1024 * 1024);
};
const signatures = [
  { mime: 'application/pdf', extension: '.pdf', matches: (buffer) => buffer.subarray(0, 5).toString() === '%PDF-' },
  { mime: 'image/png', extension: '.png', matches: (buffer) => buffer.length >= 8 && buffer.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10])) },
  { mime: 'image/jpeg', extension: '.jpg', matches: (buffer) => buffer.length >= 3 && buffer[0] === 0xff && buffer[1] === 0xd8 && buffer[2] === 0xff },
];

export const validateContractUpload = ({ buffer, originalFilename, declaredMimeType }) => {
  if (!Buffer.isBuffer(buffer) || !buffer.length) throw Object.assign(new Error('Upload a non-empty JPG, PNG, or PDF contract document.'), { statusCode: 400 });
  if (buffer.length > maxContractUploadBytes()) throw Object.assign(new Error(`Document exceeds the ${Math.round(maxContractUploadBytes() / 1048576)} MB upload limit.`), { statusCode: 413 });
  const originalExtension = path.extname(String(originalFilename || '')).toLowerCase();
  const signature = signatures.find((item) => item.matches(buffer));
  if (!signature) throw Object.assign(new Error('The file content is not a valid JPG, PNG, or PDF.'), { statusCode: 415 });
  const extensions = signature.mime === 'image/jpeg' ? ['.jpg', '.jpeg'] : [signature.extension];
  if (!extensions.includes(originalExtension)) throw Object.assign(new Error('Filename extension does not match the uploaded document content.'), { statusCode: 415 });
  if (declaredMimeType && declaredMimeType !== 'application/octet-stream' && declaredMimeType !== signature.mime) throw Object.assign(new Error('Declared MIME type does not match the uploaded document content.'), { statusCode: 415 });
  return { mimeType: signature.mime, extension: signature.extension, safeOriginalFilename: path.basename(String(originalFilename)).slice(0, 255), sha256Hash: crypto.createHash('sha256').update(buffer).digest('hex') };
};

export const storeContractDocument = async (buffer, extension) => {
  await fs.mkdir(contractStorageRoot, { recursive: true });
  const storedFilename = `${crypto.randomUUID()}${extension}`;
  const absolutePath = path.join(contractStorageRoot, storedFilename);
  await fs.writeFile(absolutePath, buffer, { flag: 'wx', mode: 0o600 });
  return { storedFilename, storagePath: storedFilename, absolutePath };
};
export const resolveContractDocumentPath = (storagePath) => {
  const resolved = path.resolve(contractStorageRoot, String(storagePath || ''));
  if (path.dirname(resolved) !== path.resolve(contractStorageRoot)) throw Object.assign(new Error('Invalid contract document storage path.'), { statusCode: 400 });
  return resolved;
};
export const removeContractDocumentFile = async (absolutePath) => { try { await fs.unlink(absolutePath); } catch (error) { if (error.code !== 'ENOENT') throw error; } };
