import crypto from 'node:crypto';
import { Op } from 'sequelize';
import sequelize from '../../config/db.js';
import TenantInvitation from '../../models/TenantInvitation.js';
import User, { USER_ROLES, USER_STATUSES } from '../../models/User.js';
import Tenant from '../../models/Tenant.js';
import bcrypt from 'bcryptjs';
import { auditContextFromRequest, recordAuditEvent, recordSecurityEvent } from '../audit/auditService.js';
import { createSession, hashToken } from '../auth/sessionService.js';
import generateToken from '../../utils/generateToken.js';
import { sendEmailNotification } from '../notifications/notificationService.js';
import { tenantFind, tenantFindAll } from '../../utils/tenantHelpers.js';
import EntitlementService from '../saas/entitlementService.js';
import { buildInvitationUrl } from '../../config/frontendUrl.js';
import { validatePasswordPolicy } from '../auth/passwordPolicy.js';

const httpError = (message, statusCode = 400) => Object.assign(new Error(message), { statusCode });

const hashInvitationToken = (token) => crypto.createHash('sha256').update(String(token)).digest('hex');

export const createInvitation = async ({ email, role = 'User', req }) => {
  const tenantId = req.user.tenantId;
  const invitedByUserId = req.user.id;
  const cleanEmail = String(email || '').trim().toLowerCase();
  const cleanRole = String(role || 'User').trim();

  if (!cleanEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
    throw httpError('Enter a valid email address.', 400);
  }
  if (![USER_ROLES.ADMIN, USER_ROLES.USER].includes(cleanRole)) {
    throw httpError('Invalid invitation role. Supported roles: Admin, User.', 400);
  }

  // 1. Check if user already exists
  const existingUser = await User.findOne({ where: { email: cleanEmail } });
  if (existingUser) {
    throw httpError('Invitation failed. The user cannot be invited or an invitation is already pending.', 400);
  }

  // 2. Check for active pending invitation in this tenant
  const activePending = await TenantInvitation.findOne({
    where: {
      tenantId,
      email: cleanEmail,
      acceptedAt: null,
      revokedAt: null,
      expiresAt: { [Op.gt]: new Date() },
    },
  });
  if (activePending) {
    throw httpError('Invitation failed. The user cannot be invited or an invitation is already pending.', 400);
  }

  // 3. Generate token & hash
  const rawToken = crypto.randomBytes(32).toString('hex');
  const tokenHash = hashInvitationToken(rawToken);
  const expiresAt = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000); // 7 days

  const invitation = await sequelize.transaction(async (transaction) => {
    const created = await TenantInvitation.create({
      tenantId,
      email: cleanEmail,
      role: cleanRole,
      tokenHash,
      expiresAt,
      invitedBy: invitedByUserId,
    }, { transaction });

    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('users');
    await EntitlementService.incrementUsage(tenantId, 'users', 1, periodStart, periodEnd, transaction);

    return created;
  });

  const inviteUrl = buildInvitationUrl(rawToken);

  // Send invitation email (best-effort; failure must not block invitation creation)
  let emailDelivery = { status: 'failed', error: 'Invitation email was not attempted.' };
  try {
    const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
    const companyProfile = await CompanyProfile.findOne({ where: { tenantId } }).catch(() => null);
    const companyName = companyProfile?.companyName || 'Finance Team';

    emailDelivery = await sendEmailNotification({
      destination: cleanEmail,
      recipientType: 'invited_user',
      type: 'TEAM_INVITATION',
      entityType: 'TenantInvitation',
      entityId: `${invitation.id}:${tokenHash.slice(0, 12)}`,
      scheduledDate: new Date().toISOString().slice(0, 10),
      title: `You have been invited to join ${companyName}`,
      message: `You were invited to join ${companyName} as a ${cleanRole}. Click here to accept your invitation: ${inviteUrl}`,
      html: `<div style="font-family: Arial, sans-serif; padding: 20px; color: #333;"><h2>You're Invited!</h2><p>You have been invited to join ${companyName} as <strong>${cleanRole}</strong>.</p><p><a href="${inviteUrl}" style="background-color: #4F46E5; color: white; padding: 12px 20px; text-decoration: none; border-radius: 6px; display: inline-block;">Accept Invitation</a></p><p style="color: #666; font-size: 12px;">This invitation will expire in 7 days.</p></div>`,
    });
  } catch (error) {
    emailDelivery = { status: 'failed', error: String(error?.message || error) };
    console.error('[TeamInvitation] Email delivery failed:', error);
  }

  await recordAuditEvent({
    action: 'INVITATION_CREATED',
    entityType: 'TenantInvitation',
    entityId: invitation.id,
    description: `Created invitation for ${cleanEmail} as ${cleanRole}.`,
    afterData: { invitationId: invitation.id, email: cleanEmail, role: cleanRole, expiresAt },
    context: auditContextFromRequest(req),
  });

  return { invitation, token: rawToken, inviteUrl, emailDelivery };
};

export const listInvitations = async (tenantId) => {
  return tenantFindAll(TenantInvitation, tenantId, {
    include: [{ model: User, as: 'inviter', attributes: ['id', 'username', 'email'] }],
    order: [['createdAt', 'DESC']],
  });
};

export const resendInvitation = async ({ invitationId, req }) => {
  const tenantId = req.user.tenantId;
  const invitation = await tenantFind(TenantInvitation, invitationId, tenantId);
  if (!invitation) throw httpError('Invitation not found in your organization.', 404);
  if (invitation.acceptedAt || invitation.revokedAt) {
    throw httpError('Accepted or revoked invitations cannot be resent.', 409);
  }

  const rawToken = crypto.randomBytes(32).toString('hex');
  const tokenHash = hashInvitationToken(rawToken);
  const expiresAt = new Date(Date.now() + 7 * 24 * 60 * 60 * 1000);

  await invitation.update({
    tokenHash,
    expiresAt,
    invitedBy: req.user.id,
  });

  const inviteUrl = buildInvitationUrl(rawToken);

  let emailDelivery = { status: 'failed', error: 'Invitation email was not attempted.' };
  try {
    const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
    const companyProfile = await CompanyProfile.findOne({ where: { tenantId } }).catch(() => null);
    const companyName = companyProfile?.companyName || 'Finance Team';

    emailDelivery = await sendEmailNotification({
      destination: invitation.email,
      recipientType: 'invited_user',
      type: 'TEAM_INVITATION_RESENT',
      entityType: 'TenantInvitation',
      entityId: `${invitation.id}:${tokenHash.slice(0, 12)}`,
      scheduledDate: new Date().toISOString().slice(0, 10),
      title: `Reminder: Invitation to join ${companyName}`,
      message: `Your invitation to join ${companyName} has been updated. Accept here: ${inviteUrl}`,
      html: `<div style="font-family: Arial, sans-serif; padding: 20px; color: #333;"><h2>Invitation Reminder</h2><p>Your invitation to join ${companyName} as <strong>${invitation.role}</strong> was updated.</p><p><a href="${inviteUrl}" style="background-color: #4F46E5; color: white; padding: 12px 20px; text-decoration: none; border-radius: 6px; display: inline-block;">Accept Invitation</a></p></div>`,
    });
  } catch (error) {
    emailDelivery = { status: 'failed', error: String(error?.message || error) };
    console.error('[TeamInvitation] Email delivery failed:', error);
  }

  await recordAuditEvent({
    action: 'INVITATION_RESENT',
    entityType: 'TenantInvitation',
    entityId: invitation.id,
    description: `Resent invitation to ${invitation.email}.`,
    context: auditContextFromRequest(req),
  });

  return { invitation, token: rawToken, inviteUrl, emailDelivery };
};

export const revokeInvitation = async ({ invitationId, req }) => {
  const tenantId = req.user.tenantId;
  const invitation = await tenantFind(TenantInvitation, invitationId, tenantId);
  if (!invitation) throw httpError('Invitation not found in your organization.', 404);
  if (invitation.acceptedAt) throw httpError('Accepted invitations cannot be revoked.', 409);

  await invitation.update({ revokedAt: new Date() });

  await recordAuditEvent({
    action: 'INVITATION_REVOKED',
    entityType: 'TenantInvitation',
    entityId: invitation.id,
    description: `Revoked invitation for ${invitation.email}.`,
    context: auditContextFromRequest(req),
  });

  return invitation;
};

export const verifyInvitationToken = async (rawToken) => {
  if (!rawToken || typeof rawToken !== 'string') throw httpError('Invitation token is required.', 400);
  const tokenHash = hashInvitationToken(rawToken);

  const invitation = await TenantInvitation.findOne({
    where: { tokenHash },
    include: [{ model: Tenant, as: 'tenant', attributes: ['id', 'name', 'slug', 'status'] }],
  });

  if (!invitation) throw httpError('Invalid invitation token.', 404);
  if (invitation.revokedAt) throw httpError('This invitation has been revoked.', 410);
  if (invitation.acceptedAt) throw httpError('This invitation has already been accepted.', 410);
  if (new Date(invitation.expiresAt) <= new Date()) throw httpError('This invitation has expired.', 410);
  if (invitation.tenant?.status === 'Suspended') throw httpError('Your organization account is suspended.', 403);

  return {
    valid: true,
    email: invitation.email,
    role: invitation.role,
    tenantName: invitation.tenant?.name || 'Organization',
    expiresAt: invitation.expiresAt,
  };
};

export const acceptInvitation = async ({ token, username, password, req }) => {
  if (username !== undefined && typeof username !== 'string') throw httpError('Username must be a string.', 400);
  if (password !== undefined && typeof password !== 'string') throw httpError('Password must be a string.', 400);
  const cleanUsername = String(username || '').trim();
  const cleanPassword = String(password || '');

  if (!cleanUsername || cleanUsername.length < 2) throw httpError('Full name must be at least 2 characters.', 400);
  
  validatePasswordPolicy(cleanPassword);

  const tokenHash = hashInvitationToken(token);

  const invitation = await TenantInvitation.findOne({ where: { tokenHash } });
  if (!invitation) throw httpError('Invalid invitation token.', 404);
  if (invitation.revokedAt) throw httpError('This invitation has been revoked.', 410);
  if (invitation.acceptedAt) throw httpError('This invitation has already been accepted.', 410);
  if (new Date(invitation.expiresAt) <= new Date()) throw httpError('This invitation has expired.', 410);

  const existingUser = await User.findOne({ where: { email: invitation.email } });
  if (existingUser) {
    throw httpError('Acceptance failed. Please check your details.', 400);
  }

  const passwordHash = await bcrypt.hash(cleanPassword, 10);

  const user = await sequelize.transaction(async (transaction) => {
    const created = await User.create({
      username: cleanUsername,
      email: invitation.email,
      password: passwordHash,
      tenantId: invitation.tenantId,
      role: invitation.role,
      status: USER_STATUSES.ACTIVE,
    }, { transaction });

    await invitation.update({ acceptedAt: new Date() }, { transaction });

    return created;
  });

  // Issue session
  const context = auditContextFromRequest(req);
  const session = await createSession(user.id, context);
  const sessionToken = generateToken(user.id, session.id);
  await session.update({ sessionTokenHash: hashToken(sessionToken) });

  await recordSecurityEvent({
    action: 'INVITATION_ACCEPTED',
    entityType: 'User',
    entityId: user.id,
    description: `Invitation accepted by ${user.email} for tenant ID ${user.tenantId}.`,
    afterData: { userId: user.id, tenantId: user.tenantId, role: user.role },
    context: { ...context, actorUserId: user.id, actorUsername: user.username, actorRole: user.role },
  });

  return {
    id: user.id,
    username: user.username,
    email: user.email,
    role: user.role,
    tenantId: user.tenantId,
    status: user.status,
    token: sessionToken,
  };
};
