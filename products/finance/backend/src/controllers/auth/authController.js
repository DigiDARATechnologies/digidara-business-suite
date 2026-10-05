import bcrypt from 'bcryptjs';
import User, { USER_ROLES, USER_STATUSES } from '../../models/User.js';
import Tenant, { TENANT_STATUSES } from '../../models/Tenant.js';
import CompanyProfile from '../../models/CompanyProfile.js';
import sequelize from '../../config/db.js';
import generateToken from '../../utils/generateToken.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import SaaSPlan from '../../models/SaaSPlan.js';
import TenantSubscription from '../../models/TenantSubscription.js';
import { auditContextFromRequest, recordSecurityEvent } from '../../services/audit/auditService.js';
import { createSession, hashToken, revokeUserSessions } from '../../services/auth/sessionService.js';
import Session from '../../models/Session.js';
import { OAuth2Client } from 'google-auth-library';
import crypto from 'crypto';

const GOOGLE_CLIENT_ID = process.env.GOOGLE_CLIENT_ID || '952657482476-0k4sprkomrkbq07d5ikcb4a5j0m03lfd.apps.googleusercontent.com';
const googleClient = new OAuth2Client(GOOGLE_CLIENT_ID);

const httpError = (message, statusCode) => Object.assign(new Error(message), { statusCode });
const safeUser = (user, token = null) => ({
  id: user.id,
  username: user.username,
  email: user.email,
  role: user.role,
  tenantId: user.tenantId,
  phone: user.phone,
  status: user.status || USER_STATUSES.ACTIVE,
  ...(token ? { token } : {}),
});
const safeAudit = (event) => recordSecurityEvent(event).catch((error) => console.error('security_audit_failed', error.message));
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const hasStrongPassword = (password) => (
  password.length >= 10
  && /[a-z]/.test(password)
  && /[A-Z]/.test(password)
  && /\d/.test(password)
  && /[^A-Za-z0-9]/.test(password)
);

// Simple list of common passwords to reject (can be expanded)
const COMMON_PASSWORDS = [
  '123456', '12345678', '123456789', 'password', 'qwerty', 'abc123', '111111', '123123', 'password1', '12345',
];
const isCommonPassword = (pwd) => {
  const lower = pwd.trim().toLowerCase();
  if (COMMON_PASSWORDS.includes(lower)) return true;
  if (/^password\W*\d*$/.test(lower) || /^\d*\W*password$/.test(lower)) return true;
  if (/^qwerty\W*\d*$/.test(lower)) return true;
  if (/^admin\W*\d*$/.test(lower)) return true;
  return false;
};

export const validatePasswordPolicy = (password) => {
  const pwd = String(password || '');
  if (pwd.length > 72) throw httpError('Password must be at most 72 characters.', 400);
  if (isCommonPassword(pwd)) throw httpError('Password is too common. Choose a more secure password.', 400);
  if (!hasStrongPassword(pwd)) throw httpError('Password must be at least 10 characters and include uppercase, lowercase, number, and symbol.', 400);
};
const issueSession = async (user, req) => {
  const context = auditContextFromRequest(req);
  const session = await createSession(user.id, context);
  const token = generateToken(user.id, session.id);
  await session.update({ sessionTokenHash: hashToken(token) });
  return { token, session, context };
};

const validateRegistration = ({ username, email, password, organizationName }) => {
  if (!String(username || '').trim()) throw httpError('Full name is required.', 400);
  if (String(username).trim().length < 2 || String(username).trim().length > 80) throw httpError('Full name must be between 2 and 80 characters.', 400);
  if (!String(email || '').trim()) throw httpError('Email is required.', 400);
  if (!emailPattern.test(String(email))) throw httpError('Enter a valid email address.', 400);
  // Enforce password policy
  validatePasswordPolicy(password);
  if (organizationName !== undefined && organizationName !== null && String(organizationName).trim().length > 0) {
    if (String(organizationName).trim().length < 2 || String(organizationName).trim().length > 100) {
      throw httpError('Organization name must be between 2 and 100 characters.', 400);
    }
  }
};

export const registerUser = asyncHandler(async (req, res) => {

  if (req.body?.username !== undefined && typeof req.body.username !== 'string') throw httpError('Username must be a string.', 400);
  if (req.body?.name !== undefined && typeof req.body.name !== 'string') throw httpError('Name must be a string.', 400);
  if (req.body?.email !== undefined && typeof req.body.email !== 'string') throw httpError('Email must be a string.', 400);
  if (req.body?.password !== undefined && typeof req.body.password !== 'string') throw httpError('Password must be a string.', 400);
  if (req.body?.organizationName !== undefined && typeof req.body.organizationName !== 'string') throw httpError('Organization name must be a string.', 400);
  if (req.body?.companyName !== undefined && typeof req.body.companyName !== 'string') throw httpError('Company name must be a string.', 400);

  const username = String(req.body?.username || req.body?.name || '').trim();
  const email = String(req.body?.email || '').trim().toLowerCase();
  const password = String(req.body?.password || '');
  const orgInput = String(req.body?.organizationName || req.body?.companyName || '').trim();
  const organizationName = orgInput || `${username}'s Organization`;

  validateRegistration({ username, email, password, organizationName });

  const userExists = await User.findOne({ where: { email } });
  if (userExists) throw httpError('Registration failed. Please check your details.', 400);

  let baseSlug = organizationName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '') || 'org';
  let slug = baseSlug;

  const existingTenant = await Tenant.findOne({ where: { slug } });
  if (existingTenant) {
    slug = `${baseSlug}-${Date.now().toString(36).slice(-4)}`;
  }

  const passwordHash = await bcrypt.hash(password, 10);

  const { tenant, user } = await sequelize.transaction(async (transaction) => {
    const createdTenant = await Tenant.create({
      name: organizationName,
      slug,
      status: TENANT_STATUSES.ACTIVE,
    }, { transaction });

    const createdUser = await User.create({
      username,
      email,
      password: passwordHash,
      tenantId: createdTenant.id,
      role: USER_ROLES.ADMIN,
      status: USER_STATUSES.ACTIVE,
    }, { transaction });

    await CompanyProfile.create({
      tenantId: createdTenant.id,
      companyName: organizationName,
      email: email,
    }, { transaction });

    // Create default Free SaaS subscription for the new tenant
    const freePlan = await SaaSPlan.findOne({ where: { slug: 'free' }, transaction });
    await TenantSubscription.create({ tenantId: createdTenant.id, planId: freePlan.id, status: 'ACTIVE' }, { transaction });
    return { tenant: createdTenant, user: createdUser };

  });

  const { token, context } = await issueSession(user, req);
  await safeAudit({
    action: 'USER_ORGANIZATION_REGISTERED',
    entityType: 'Tenant',
    entityId: tenant.id,
    description: `Registered new tenant "${tenant.name}" and admin user "${user.username}".`,
    afterData: { tenantId: tenant.id, tenantName: tenant.name, userId: user.id },
    context: { ...context, actorUserId: user.id, actorUsername: user.username, actorRole: user.role }
  });

  res.cookie('token', token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'strict',
    maxAge: 7 * 24 * 60 * 60 * 1000,
  });

  return res.status(201).json({
    ...safeUser(user, token),
    tenant: {
      id: tenant.id,
      name: tenant.name,
      slug: tenant.slug,
      status: tenant.status,
    },
  });
});

export const loginUser = asyncHandler(async (req, res) => {
  if (req.body?.email !== undefined && typeof req.body.email !== 'string') throw httpError('Email must be a string.', 400);
  if (req.body?.username !== undefined && typeof req.body.username !== 'string') throw httpError('Username must be a string.', 400);
  if (req.body?.password !== undefined && typeof req.body.password !== 'string') throw httpError('Password must be a string.', 400);
  const email = String(req.body?.email || '').trim().toLowerCase();
  const username = String(req.body?.username || '').trim();
  const password = String(req.body?.password || '');
  if ((!email && !username) || !password) throw httpError('Email or username and password are required.', 400);

  if (String(password || '').length > 72) throw httpError('Password must be at most 72 characters.', 400);
    const user = email
    ? await User.findOne({ where: { email } })
    : await User.findOne({ where: { username } });

  const DUMMY_HASH = '$2a$10$vI8aWBnW3fID.ZQ4/zo1G.q1lRps.9cGLcZEiGDMVr5yUP1KUOYTa';
  const hashToCompare = user ? user.password : DUMMY_HASH;
  const passwordMatch = await bcrypt.compare(password, hashToCompare);

  if (user && user.lockedUntil && user.lockedUntil > new Date()) {
    await safeAudit({ action: 'AUTH_LOGIN_LOCKED', entityId: user.id, description: 'Attempted login to locked account.', metadata: { attemptedIdentity: email || username }, context: { ...auditContextFromRequest(req), tenantId: user.tenantId } });
    throw httpError('Invalid credentials', 401);
  }

  if (!user || !passwordMatch) {
    if (user) {
      user.failedLoginAttempts = (user.failedLoginAttempts || 0) + 1;
      if (user.failedLoginAttempts >= 5) {
        user.lockedUntil = new Date(Date.now() + 15 * 60 * 1000); // Lock for 15 minutes
      }
      await user.save();
    }
    await safeAudit({ action: 'AUTH_LOGIN_FAILURE', description: 'Authentication failed.', metadata: { attemptedIdentity: email || username }, context: { ...auditContextFromRequest(req), tenantId: user?.tenantId } });
    throw httpError('Invalid credentials', 401);
  }

  if (user.status === USER_STATUSES.DISABLED) {
    await safeAudit({ action: 'AUTH_LOGIN_DISABLED', entityId: user.id, description: 'Disabled account attempted login.', metadata: { attemptedIdentity: email || username }, context: { ...auditContextFromRequest(req), tenantId: user.tenantId } });
    throw httpError('This account is disabled. Contact an administrator.', 403);
  }

  // Reset lockout
  user.failedLoginAttempts = 0;
  user.lockedUntil = null;
  await user.save();

  const { token, session, context } = await issueSession(user, req);
  await safeAudit({ action: 'AUTH_LOGIN_SUCCESS', entityId: user.id, description: 'User signed in.', metadata: { sessionId: session.id }, context: { ...context, tenantId: user.tenantId, actorUserId: user.id, actorUsername: user.username, actorRole: user.role } });
  // Set JWT as httpOnly cookie
  res.cookie('token', token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'strict',
    maxAge: 7 * 24 * 60 * 60 * 1000, // 7 days
  });
  return res.status(200).json(safeUser(user, token));
});

export const googleAuth = asyncHandler(async (req, res) => {
  const { credential } = req.body;
  if (!credential) throw httpError('Google credential is required.', 400);
  if (!GOOGLE_CLIENT_ID) throw httpError('Google login is not configured on the server.', 500);

  let payload;
  try {
    const ticket = await googleClient.verifyIdToken({
      idToken: credential,
      audience: GOOGLE_CLIENT_ID,
    });
    payload = ticket.getPayload();
  } catch (error) {
    throw httpError('Invalid Google credential.', 401);
  }

  const { sub: googleId, email: googleEmail, email_verified, name: googleName } = payload;
  if (!email_verified) throw httpError('Your Google email address must be verified.', 401);

  const email = googleEmail.toLowerCase();
  let user = await User.findOne({ where: { googleId } });

  if (!user) {
    user = await User.findOne({ where: { email } });
    if (user) {
      user.googleId = googleId;
      await user.save();
    }
  }

  if (user) {
    if (user.status === USER_STATUSES.DISABLED) {
      await safeAudit({ action: 'AUTH_LOGIN_DISABLED', entityId: user.id, description: 'Disabled account attempted Google login.', metadata: { attemptedIdentity: email }, context: { ...auditContextFromRequest(req), tenantId: user.tenantId } });
      throw httpError('This account is disabled. Contact an administrator.', 403);
    }
    // reset lockout
    if (user.lockedUntil) {
      user.lockedUntil = null;
      user.failedLoginAttempts = 0;
      await user.save();
    }
  } else {
    // Auto-register the user if they don't exist
    const username = googleName || email.split('@')[0];
    const organizationName = `${username}'s Organization`;
    
    let baseSlug = organizationName.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '') || 'org';
    let slug = baseSlug;

    const existingTenant = await Tenant.findOne({ where: { slug } });
    if (existingTenant) {
      slug = `${baseSlug}-${Date.now().toString(36).slice(-4)}`;
    }

    // Generate a random password for Google-registered users since they authenticate via Google
    const randomPassword = crypto.randomBytes(32).toString('hex');
    const passwordHash = await bcrypt.hash(randomPassword, 10);

    const result = await sequelize.transaction(async (transaction) => {
      const createdTenant = await Tenant.create({
        name: organizationName,
        slug,
        status: TENANT_STATUSES.ACTIVE,
      }, { transaction });

      const createdUser = await User.create({
        username,
        email,
        password: passwordHash,
        googleId,
        tenantId: createdTenant.id,
        role: USER_ROLES.ADMIN,
        status: USER_STATUSES.ACTIVE,
      }, { transaction });

      await CompanyProfile.create({
        tenantId: createdTenant.id,
        companyName: organizationName,
        email: email,
      }, { transaction });

      const freePlan = await SaaSPlan.findOne({ where: { slug: 'free' }, transaction });
      await TenantSubscription.create({ tenantId: createdTenant.id, planId: freePlan.id, status: 'ACTIVE' }, { transaction });
      return { tenant: createdTenant, user: createdUser };
    });
    
    user = result.user;
    
    // Add audit log for auto-registration
    const tempContext = auditContextFromRequest(req);
    await safeAudit({
      action: 'USER_ORGANIZATION_REGISTERED_GOOGLE',
      entityType: 'Tenant',
      entityId: result.tenant.id,
      description: `Auto-registered new tenant "${result.tenant.name}" via Google Login.`,
      afterData: { tenantId: result.tenant.id, tenantName: result.tenant.name, userId: user.id },
      context: { ...tempContext, actorUserId: user.id, actorUsername: user.username, actorRole: user.role }
    });
  }

  const { token, session, context } = await issueSession(user, req);
  await safeAudit({ action: 'AUTH_LOGIN_SUCCESS_GOOGLE', entityId: user.id, description: 'User signed in with Google.', metadata: { sessionId: session.id }, context: { ...context, tenantId: user.tenantId, actorUserId: user.id, actorUsername: user.username, actorRole: user.role } });
  
  res.cookie('token', token, {
    httpOnly: true,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'strict',
    maxAge: 7 * 24 * 60 * 60 * 1000,
  });
  
  return res.status(200).json(safeUser(user, token));
});

export const getProfile = asyncHandler(async (req, res) => res.status(200).json(safeUser(req.user)));

export const updateProfile = asyncHandler(async (req, res) => {
  const user = await User.findByPk(req.user.id);
  if (!user) throw httpError('Your session is no longer valid. Please sign in again.', 401);

  const username = typeof req.body?.username === 'string' ? req.body.username.trim() : '';
  const email = typeof req.body?.email === 'string' ? req.body.email.trim().toLowerCase() : '';
  const phone = typeof req.body?.phone === 'string' ? req.body.phone.trim() : null;
  if (username) user.username = username;

  if (email && email !== user.email) {
    const emailExists = await User.findOne({ where: { email } });
    if (emailExists) throw httpError('Email already in use', 409);
    user.email = email;
  }

  if (typeof req.body?.phone === 'string') user.phone = phone || null;
  await user.save();
  return res.status(200).json(safeUser(user));
});

export const logoutUser = asyncHandler(async (req, res) => {
  await req.session.update({ revokedAt: new Date() });
  await recordSecurityEvent({ action: 'AUTH_LOGOUT', entityId: req.user.id, description: 'Current session signed out.', metadata: { sessionId: req.session.id }, context: auditContextFromRequest(req) });
  // Clear httpOnly auth cookie
  res.clearCookie('token');
  return res.status(200).json({ message: 'Signed out successfully.' });
});

export const listSessions = asyncHandler(async (req, res) => {
  const sessions = await Session.findAll({ where: { userId: req.user.id }, order: [['createdAt', 'DESC']], attributes: ['id', 'createdAt', 'expiresAt', 'revokedAt', 'lastSeenAt', 'ipAddress', 'userAgent'] });
  return res.status(200).json(sessions.map((session) => ({ ...session.toJSON(), current: session.id === req.session.id, active: !session.revokedAt && new Date(session.expiresAt) > new Date() })));
});

export const revokeOtherSessions = asyncHandler(async (req, res) => {
  await revokeUserSessions(req.user.id, { exceptSessionId: req.session.id });
  await recordSecurityEvent({ action: 'AUTH_SESSION_REVOKED', entityId: req.user.id, description: 'Other sessions were revoked.', metadata: { retainedSessionId: req.session.id }, context: auditContextFromRequest(req) });
  return res.status(200).json({ message: 'Other sessions signed out.' });
});

export const changePassword = asyncHandler(async (req, res) => {
  if (req.body?.currentPassword !== undefined && typeof req.body.currentPassword !== 'string') throw httpError('Current password must be a string.', 400);
  if (req.body?.newPassword !== undefined && typeof req.body.newPassword !== 'string') throw httpError('New password must be a string.', 400);
  const currentPassword = String(req.body?.currentPassword || '');
  const newPassword = String(req.body?.newPassword || '');
  validatePasswordPolicy(newPassword);
  if (newPassword === currentPassword) throw httpError('New password must be different from the current password.', 400);
  const user = await User.findByPk(req.user.id);
  if (!user || !(await bcrypt.compare(currentPassword, user.password))) throw httpError('Current password is incorrect.', 400);
  user.password = await bcrypt.hash(newPassword, 10);
  await user.save();
  await revokeUserSessions(user.id, { exceptSessionId: req.session.id });
  await recordSecurityEvent({ action: 'AUTH_PASSWORD_CHANGED', entityId: user.id, description: 'Password changed and other sessions revoked.', context: auditContextFromRequest(req) });
  return res.status(200).json({ message: 'Password changed successfully. Other sessions were signed out.' });
});
