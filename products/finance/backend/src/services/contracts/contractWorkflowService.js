import { getContractTypeDisplay } from './contractValidationService.js';

export const CONTRACT_TRANSITIONS = Object.freeze({
  Draft: ['Under Review', 'Cancelled'],
  'Under Review': ['Ready to Send', 'Draft', 'Cancelled'],
  'Ready to Send': ['Under Review', 'Cancelled'],
  'Sent to Client': ['Pending Signature', 'Cancelled'],
  'Pending Signature': ['Cancelled'],
  Active: ['Terminated'],
  Approved: ['Ready to Send', 'Cancelled'],
  Sent: ['Pending Signature', 'Cancelled'],
  Accepted: ['Pending Signature', 'Cancelled'],
  Completed: ['Terminated'],
});

export const assertContractTransition = (currentStatus, nextStatus) => {
  if (!CONTRACT_TRANSITIONS[currentStatus]?.includes(nextStatus)) throw Object.assign(new Error(`Contract cannot move from ${currentStatus} to ${nextStatus}.`), { statusCode: 409 });
};

export const assertContractActivation = ({ status, hasSignedDocument }) => {
  if (!['Pending Signature', 'Sent to Client', 'Sent', 'Accepted'].includes(status)) throw Object.assign(new Error('Only a contract awaiting signature can be activated.'), { statusCode: 409 });
  if (!hasSignedDocument) throw Object.assign(new Error('Upload the signed contract before activating this contract.'), { statusCode: 409 });
};

const clean = (value) => String(value || '').replace(/[\r\n]+/g, ' ').trim();
const escapeHtml = (value) => clean(value).replace(/[&<>"']/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);
export const contractEmailContent = (contract, companyProfile = null) => {
  const project = contract.project; const client = project?.client;
  if (!project || !client) throw Object.assign(new Error('The contract must belong to a project with a client.'), { statusCode: 409 });
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(client.email || '').trim())) throw Object.assign(new Error('The selected client does not have a valid email address.'), { statusCode: 400 });
  const projectName = clean(project.projectName); const contractNumber = clean(contract.contractNumber); const clientName = clean(client.clientName); const displayType = clean(getContractTypeDisplay(contract));
  const companyName = clean(companyProfile?.companyName || 'Finance Team');
  const text = `Dear ${clientName},\n\nPlease find attached the contract for ${projectName}.\n\nContract Number: ${contractNumber}\nContract Type: ${displayType}\n\nPlease review the agreement and return the signed copy.\n\nRegards,\n${companyName}`;
  const html = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;background:#f5f3ff;font-family:Arial,Helvetica,sans-serif;color:#1e293b;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f5f3ff;padding:28px 12px;">
    <tr><td align="center">
      <table role="presentation" width="600" cellspacing="0" cellpadding="0" style="width:100%;max-width:600px;background:#ffffff;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden;box-shadow:0 8px 24px rgba(30,41,59,.08);">
        <tr><td style="background:#5b21b6;padding:24px 30px;color:#ffffff;">
          <div style="font-size:21px;font-weight:700;line-height:1.3;">${escapeHtml(companyName)}</div>
          <div style="margin-top:4px;font-size:13px;color:#ddd6fe;">Contract Document</div>
        </td></tr>
        <tr><td style="padding:30px;">
          <p style="margin:0 0 18px;font-size:15px;line-height:1.6;">Dear <strong>${escapeHtml(clientName)}</strong>,</p>
          <p style="margin:0 0 22px;font-size:15px;line-height:1.6;">Please find attached the contract for <strong>${escapeHtml(projectName)}</strong>.</p>
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="margin:0 0 22px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:10px;">
            <tr><td style="padding:13px 16px;color:#64748b;font-size:13px;border-bottom:1px solid #e2e8f0;">Contract Number</td><td align="right" style="padding:13px 16px;font-size:13px;font-weight:700;border-bottom:1px solid #e2e8f0;">${escapeHtml(contractNumber)}</td></tr>
            <tr><td style="padding:13px 16px;color:#64748b;font-size:13px;">Contract Type</td><td align="right" style="padding:13px 16px;font-size:13px;font-weight:700;">${escapeHtml(displayType)}</td></tr>
          </table>
          <p style="margin:0 0 24px;font-size:15px;line-height:1.6;">Please review the agreement and return the signed copy.</p>
          <p style="margin:0;font-size:15px;line-height:1.6;">Regards,<br><strong>${escapeHtml(companyName)}</strong></p>
        </td></tr>
        <tr><td style="padding:16px 30px;background:#f8fafc;border-top:1px solid #e2e8f0;color:#94a3b8;font-size:11px;text-align:center;">This email contains the reviewed contract PDF attached by ${escapeHtml(companyName)}.</td></tr>
      </table>
    </td></tr>
  </table>
</body>
</html>`;
  return { to: clean(client.email), subject: `Contract for ${projectName} - ${contractNumber}`, text, html };
};
