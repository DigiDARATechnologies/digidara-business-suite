import asyncHandler from '../../middleware/asyncHandler.js';
import { acceptInvitation, createInvitation, listInvitations, resendInvitation, revokeInvitation, verifyInvitationToken } from '../../services/team/teamInvitationService.js';

export const inviteUser = asyncHandler(async (req, res) => {
  const { email, role } = req.body;
  const result = await createInvitation({ email, role, req });
  const response = {
    message: result.emailDelivery?.status === 'sent'
      ? 'Invitation sent successfully.'
      : 'Invitation created, but the email could not be delivered. Copy the invitation link or contact an administrator.',
    invitation: result.invitation,
    inviteUrl: result.inviteUrl,
    emailDelivery: { status: result.emailDelivery?.status || 'failed' },
  };
  if (req.entitlementWarning) response.warning = req.entitlementWarning;

  res.status(201).json(response);
});

export const getInvitations = asyncHandler(async (req, res) => {
  const invitations = await listInvitations(req.user.tenantId);
  res.status(200).json({ invitations });
});

export const resendInvite = asyncHandler(async (req, res) => {
  const result = await resendInvitation({ invitationId: req.params.id, req });
  res.status(200).json({
    message: result.emailDelivery?.status === 'sent'
      ? 'Invitation resent successfully.'
      : 'Invitation link renewed, but the email could not be delivered. Copy the invitation link or contact an administrator.',
    invitation: result.invitation,
    inviteUrl: result.inviteUrl,
    emailDelivery: { status: result.emailDelivery?.status || 'failed' },
  });
});

export const revokeInvite = asyncHandler(async (req, res) => {
  const invitation = await revokeInvitation({ invitationId: req.params.id, req });
  res.status(200).json({
    message: 'Invitation revoked successfully.',
    invitation,
  });
});

export const verifyInvite = asyncHandler(async (req, res) => {
  const token = String(req.query.token || '');
  const details = await verifyInvitationToken(token);
  res.status(200).json(details);
});

export const acceptInvite = asyncHandler(async (req, res) => {
  const { token, username, password } = req.body;
  const result = await acceptInvitation({ token, username, password, req });
  const { token: sessionToken, ...acceptedUser } = result;
  if (sessionToken) {
    res.cookie('token', sessionToken, {
      httpOnly: true,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'strict',
      maxAge: 7 * 24 * 60 * 60 * 1000,
    });
  }
  res.status(200).json({
    message: 'Invitation accepted successfully.',
    ...acceptedUser,
  });
});
