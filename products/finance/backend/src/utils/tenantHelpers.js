// Lightweight tenant helper functions for explicit tenant‑scoped queries
// Do NOT hide security logic – each function is a thin wrapper around Sequelize calls.

/**
 * Find a single record by its primary key ensuring it belongs to the given tenant.
 * Returns `null` if not found or tenant mismatch.
 */
export const tenantFind = async (Model, id, tenantId, options = {}) => {
  // Fetch the record, then ensure it belongs to the tenant if tenantId is provided.
  const record = await Model.findOne({ where: { id }, ...options });
  if (record && tenantId != null && record.tenantId != null && Number(record.tenantId) !== Number(tenantId)) {
    return null;
  }
  return record;
};

/**
 * Find all records of a model that belong to the tenant.
 * `extraWhere` can contain additional filtering criteria.
 */
export const tenantFindAll = async (Model, tenantId, options = {}) =>
  Model.findAll({ ...options, where: { tenantId, ...(options.where || {}) } });

/**
 * Create a new record and explicitly set its tenantId.
 * `data` should NOT contain a tenantId field – it will be overridden.
 */
export const tenantCreate = async (Model, data, tenantId, options = {}) =>
  Model.create({ ...data, tenantId }, options);

/**
 * Update an existing instance (already verified to belong to the tenant).
 */
export const tenantUpdate = async (instance, updates) =>
  instance.update(updates);

/**
 * Delete an existing instance (already verified to belong to the tenant).
 */
export const ensureTenantOwnership = (instance, tenantId) => {
  if (!instance || Number(instance.tenantId) !== Number(tenantId)) {
    const err = new Error('Forbidden: resource does not belong to your tenant.');
    err.statusCode = 403;
    throw err;
  }
};

export const tenantDestroy = async (instance) =>
  instance.destroy();
