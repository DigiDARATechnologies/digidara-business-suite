import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const escapeHtml = (value) => String(value ?? '').replace(/[&<>"']/g, (character) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[character]);

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const logoPath = path.resolve(__dirname, '../../../../frontend/src/assets/logos/DD logo.jpg');
const LOGO_CID = 'digidara-logo';
const COMPANY = {
  name: 'DigiDARA Technologies Private Limited',
  gst: '33AALCD2580N1ZB',
  phone: '9500406945',
  email: 'senthilkumar@digidaratechnologies.com',
  website: 'www.digidaratechnologies.com',
  address: 'No 8, Periyasamy Tower, 2nd Floor, Chathiram Bus Stand Near, Trichy Tamil Nadu 620002',
};
let logoAvailable = false;

try {
  logoAvailable = fs.existsSync(logoPath);
} catch {
  logoAvailable = false;
}

export const getReminderEmailAttachments = () => (logoAvailable ? [{
  filename: 'digidara-logo.jpg',
  path: logoPath,
  cid: LOGO_CID,
  contentType: 'image/jpeg',
}] : []);

export const buildBrandedReminderEmail = ({
  badge,
  badgeTone = 'violet',
  heading,
  greeting,
  body,
  details = [],
  companyProfile,
  footer,
}) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const companyGst = companyProfile?.gst || 'Not registered';
  const companyPhone = companyProfile?.phone || '';
  const companyEmail = companyProfile?.email || '';
  const companyWebsite = companyProfile?.website || '';
  const companyAddress = companyProfile?.address || '';
  
  if (!footer) {
    footer = `For any clarification, please contact the ${companyName} finance team.`;
  }

  const colors = {
    violet: ['#5B3FD6', '#EEE9FF'],
    green: ['#047857', '#D1FAE5'],
    amber: ['#A16207', '#FEF3C7'],
    rose: ['#BE123C', '#FFE4E6'],
  };
  const [accent, soft] = colors[badgeTone] || colors.violet;
  const rows = details
    .filter((row) => row?.label && row?.value !== undefined && row?.value !== null)
    .map((row) => `<tr><td style="padding:10px 12px;color:#64748b;font-size:13px;border-bottom:1px solid #e2e8f0">${escapeHtml(row.label)}</td><td style="padding:10px 12px;color:#0f172a;font-size:13px;font-weight:700;text-align:right;border-bottom:1px solid #e2e8f0">${escapeHtml(row.value)}</td></tr>`)
    .join('');
  
  const logo = logoAvailable
    ? `<img src="cid:${LOGO_CID}" alt="Company logo" width="54" height="54" style="display:block;width:54px;height:54px;border-radius:12px;object-fit:cover;border:1px solid rgba(255,255,255,0.35)" />`
    : `<div style="width:54px;height:54px;border-radius:12px;background:#ffffff;color:#271442;display:table-cell;vertical-align:middle;text-align:center;font-size:18px;font-weight:900">${companyName.slice(0, 2).toUpperCase()}</div>`;
  
  const companyLineParts = [companyName];
  if (companyGst !== 'Not registered') companyLineParts.push(`GSTIN: ${companyGst}`);
  if (companyPhone) companyLineParts.push(companyPhone);
  if (companyEmail) companyLineParts.push(companyEmail);
  const companyLine = companyLineParts.join(' | ');

  return `<!doctype html>
<html>
  <body style="margin:0;background:#f4f2f8;font-family:Arial,sans-serif;color:#0f172a">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="padding:24px">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:700px;background:#ffffff;border:1px solid #ddd7e8;border-radius:18px;overflow:hidden">
            <tr>
              <td style="background:#271442;padding:24px 28px;color:#ffffff">
                <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                  <tr>
                    <td style="width:68px;vertical-align:middle">${logo}</td>
                    <td style="vertical-align:middle">
                      <div style="font-size:26px;font-weight:900;letter-spacing:0">${escapeHtml(companyName)}</div>
                      <div style="margin-top:5px;color:#ddd3ec;font-size:14px;font-weight:700">Finance Reminder</div>
                    </td>
                  </tr>
                </table>
              </td>
            </tr>
            <tr>
              <td style="padding:34px 30px">
                <span style="display:inline-block;background:${soft};color:${accent};padding:8px 14px;border-radius:999px;font-size:12px;font-weight:900;text-transform:uppercase">${escapeHtml(badge)}</span>
                <h1 style="margin:22px 0 16px;font-size:24px;line-height:1.3;color:#111827">${escapeHtml(heading)}</h1>
                <p style="margin:0 0 10px;color:#334155;font-size:15px;line-height:1.7">${escapeHtml(greeting)}</p>
                <p style="margin:0 0 24px;color:#334155;font-size:15px;line-height:1.7">${escapeHtml(body)}</p>
                <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f8fafc;border:1px solid #e2e8f0;border-radius:14px;overflow:hidden">${rows}</table>
                <p style="margin:26px 0 0;color:#475569;font-size:14px;line-height:1.7">${escapeHtml(footer)}</p>
                <p style="margin:18px 0 0;color:#0f172a;font-size:14px;line-height:1.7">Regards,<br><strong>${escapeHtml(companyName)} Team</strong></p>
              </td>
            </tr>
            <tr>
              <td style="background:#f8fafc;border-top:1px solid #e2e8f0;padding:18px;text-align:center;color:#64748b;font-size:12px;line-height:1.6">
                <strong style="color:#475569">${escapeHtml(companyName)}</strong><br />
                ${companyAddress ? escapeHtml(companyAddress) + '<br />' : ''}
                ${escapeHtml(companyLine)}${companyWebsite ? ' | ' + escapeHtml(companyWebsite) : ''}<br />
                Automated reminder from ${escapeHtml(companyName)}. Please do not share sensitive payment information by email.
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>`;
};
