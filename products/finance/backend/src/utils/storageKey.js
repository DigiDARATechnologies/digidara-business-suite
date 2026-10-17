// backend/src/utils/storageKey.js
/**
 * Generate a tenant-prefixed storage key for an object.
 * Format: tenants/{tenantId}/{category}/{uuid}{ext}
 *
 * @param {string} tenantId - The tenant identifier (derived from auth context).
 * @param {string} category - Logical category such as 'contracts', 'invoices', 'receipts', etc.
 * @param {string} originalName - Original filename provided by the user (used only to derive extension).
 * @returns {string} The storage key.
 */
export function generateStorageKey(tenantId, category, originalName) {
  // Use crypto random UUID for uniqueness.
  const { randomUUID } = require('crypto');
  const uuid = randomUUID();
  // Extract extension including dot, fallback to empty string.
  const extMatch = /\.[^./\\]*$/.exec(originalName);
  const ext = extMatch ? extMatch[0] : '';
  return `tenants/${tenantId}/${category}/${uuid}${ext}`;
}

