import CompanyProfile from '../../models/CompanyProfile.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import sequelize from '../../config/db.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';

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
