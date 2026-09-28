import CompanyProfile from '../../models/CompanyProfile.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import sequelize from '../../config/db.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import InvoiceSetting from '../../models/InvoiceSetting.js';

const DEFAULT_COMPANY_PROFILE = {
  id: 1,
  companyName: 'DigiDARA Technologies',
  email: 'info@digidaratechnologies.com',
  phone: '+91 98765 43210',
  gst: '29ABCDE1234F1Z5',
  website: 'https://digidaratechnologies.com',
  address: 'Chennai, Tamil Nadu, India - 600001',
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
  const { companyName, email, phone, gst, website, address } = req.body;

  if (!companyName?.trim() || !email?.trim()) {
    res.status(400);
    throw new Error('Company name and email are required.');
  }

  const profile = await getOrCreateCompanyProfile(req.user.tenantId);
  const before = profile.toJSON();
  await sequelize.transaction(async (transaction) => {
    await profile.update({
      companyName: companyName.trim(), email: email.trim(), phone: phone?.trim() || '', gst: gst?.trim() || '', website: website?.trim() || '', address: address?.trim() || '',
    }, { transaction });
    await recordAuditEvent({ action: 'SETTINGS_CHANGED', entityType: 'CompanyProfile', entityId: profile.id, description: 'Company profile settings changed.', beforeData: before, afterData: profile, context: auditContextFromRequest(req), transaction });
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
