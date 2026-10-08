import CompanyProfile from '../../models/CompanyProfile.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import sequelize from '../../config/db.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import InvoiceSetting from '../../models/InvoiceSetting.js';
import Tenant from '../../models/Tenant.js';

const DEFAULT_COMPANY_PROFILE = {
  id: 1,
  companyName: 'DigiDARA Technologies',
  email: 'info@digidaratechnologies.com',
  phone: '+91 98765 43210',
  gst: '29ABCDE1234F1Z5',
  website: 'https://digidaratechnologies.com',
  address: 'Chennai, Tamil Nadu, India - 600001',
};

const MAX_LOGO_BYTES = 2 * 1024 * 1024;
const logoPattern = /^data:image\/(png|jpeg);base64,([A-Za-z0-9+/]+={0,2})$/;

const validationError = (message) => {
  const error = new Error(message);
  error.statusCode = 400;
  return error;
};

export const normalizeCompanyLogoDataUrl = (value) => {
  if (value === undefined) return undefined;
  if (value === null || value === '') return null;
  if (typeof value !== 'string') throw validationError('Company logo must be a PNG or JPG image.');

  const match = value.match(logoPattern);
  if (!match) throw validationError('Company logo must be a valid PNG or JPG image.');
  const [, mimeSubtype, encoded] = match;
  const image = Buffer.from(encoded, 'base64');
  if (!image.length || image.length > MAX_LOGO_BYTES) throw validationError('Company logo must be 2 MB or less.');

  const isPng = image.length >= 8 && image.subarray(0, 8).equals(Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]));
  const isJpeg = image.length >= 3 && image[0] === 0xff && image[1] === 0xd8 && image[2] === 0xff;
  if ((mimeSubtype === 'png' && !isPng) || (mimeSubtype === 'jpeg' && !isJpeg)) {
    throw validationError('Company logo content does not match its image type.');
  }
  return value;
};

const auditProfile = (value) => {
  const plain = typeof value?.toJSON === 'function' ? value.toJSON() : value;
  const { logoDataUrl, ...fields } = plain || {};
  return { ...fields, logoConfigured: Boolean(logoDataUrl) };
};

const getOrCreateCompanyProfile = async (tenantId) => {
  const [profile] = await CompanyProfile.findOrCreate({
    where: { tenantId },
    defaults: { ...DEFAULT_COMPANY_PROFILE, tenantId, id: undefined },
  });

  return profile;
};

export const getCompanyProfile = asyncHandler(async (req, res) => {
  // The tenant is attached by the auth middleware (req.tenant). Fall back to req.user.tenantId for safety.
  const tenantId = req.tenant?.id || req.user?.tenantId;
  if (!tenantId) {
    return res.status(400).json({ message: 'Tenant context missing.' });
  }
  const profile = await getOrCreateCompanyProfile(tenantId);
  res.status(200).json(profile);
});

export const updateCompanyProfile = asyncHandler(async (req, res) => {
  const { companyName, email, phone, gst, website, address, logoDataUrl } = req.body;

  if (!companyName?.trim() || !email?.trim()) {
    res.status(400);
    throw new Error('Company name and email are required.');
  }

  const tenantId = req.tenant?.id || req.user?.tenantId;
  if (!tenantId) throw validationError('Tenant context missing.');
  const normalizedLogo = normalizeCompanyLogoDataUrl(logoDataUrl);
  const profile = await getOrCreateCompanyProfile(tenantId);
  const before = auditProfile(profile);
  await sequelize.transaction(async (transaction) => {
    const changes = {
      companyName: companyName.trim(), email: email.trim(), phone: phone?.trim() || '', gst: gst?.trim() || '', website: website?.trim() || '', address: address?.trim() || '',
    };
    if (normalizedLogo !== undefined) changes.logoDataUrl = normalizedLogo;
    await profile.update(changes, { transaction });
    await recordAuditEvent({ action: 'SETTINGS_CHANGED', entityType: 'CompanyProfile', entityId: profile.id, description: 'Company profile settings changed.', beforeData: before, afterData: auditProfile(profile), context: auditContextFromRequest(req), transaction });
  });

  res.status(200).json(profile);
});

const DEFAULT_INVOICE_SETTING = {
  prefix: 'DD',
  paymentTerms: '30',
  currency: 'INR',
  footerNotes: 'Thank you for your business. Please pay within the due date.',
};

const getOrCreateInvoiceSetting = async (tenantId) => {
  const [setting] = await InvoiceSetting.findOrCreate({
    where: { tenantId },
    defaults: { ...DEFAULT_INVOICE_SETTING, tenantId },
  });
  return setting;
};

export const getInvoiceSettings = asyncHandler(async (req, res) => {
  const tenantId = req.tenant?.id || req.user?.tenantId;
  const setting = await getOrCreateInvoiceSetting(tenantId);
  res.status(200).json(setting);
});

export const updateInvoiceSettings = asyncHandler(async (req, res) => {
  const { prefix, paymentTerms, currency, footerNotes } = req.body;
  const setting = await getOrCreateInvoiceSetting(req.user.tenantId);
  const before = setting.toJSON();
  await sequelize.transaction(async (transaction) => {
    await setting.update({
      prefix: prefix?.trim() || 'DD',
      paymentTerms: paymentTerms?.trim() || '30',
      currency: currency?.trim() || 'INR',
      footerNotes: footerNotes?.trim() || '',
    }, { transaction });
    await recordAuditEvent({ action: 'SETTINGS_CHANGED', entityType: 'InvoiceSetting', entityId: setting.id, description: 'Invoice settings changed.', beforeData: before, afterData: setting, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json(setting);
});

export const getModuleSettings = asyncHandler(async (req, res) => {
  res.status(200).json({ studentsModuleEnabled: Boolean(req.tenant?.studentsModuleEnabled) });
});

export const updateModuleSettings = asyncHandler(async (req, res) => {
  if (typeof req.body?.studentsModuleEnabled !== 'boolean') {
    throw validationError('studentsModuleEnabled must be true or false.');
  }
  const tenant = await Tenant.findByPk(req.user.tenantId);
  if (!tenant) throw validationError('Tenant context missing.');

  const before = { studentsModuleEnabled: Boolean(tenant.studentsModuleEnabled) };
  await sequelize.transaction(async (transaction) => {
    await tenant.update({ studentsModuleEnabled: req.body.studentsModuleEnabled }, { transaction });
    await recordAuditEvent({
      action: 'STUDENTS_MODULE_CHANGED',
      entityType: 'Tenant',
      entityId: tenant.id,
      description: `Students module ${tenant.studentsModuleEnabled ? 'enabled' : 'disabled'} for this organization.`,
      beforeData: before,
      afterData: { studentsModuleEnabled: Boolean(tenant.studentsModuleEnabled) },
      context: auditContextFromRequest(req),
      transaction,
    });
  });
  res.status(200).json({ studentsModuleEnabled: Boolean(tenant.studentsModuleEnabled) });
});
