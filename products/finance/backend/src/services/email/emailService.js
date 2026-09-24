import nodemailer from 'nodemailer';

/**
 * Nodemailer Email Service
 *
 * Configured via environment variables:
 *   SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_FROM_EMAIL
 *
 * Falls back to console/stream output in local dev if SMTP_HOST is not set
 * or set to placeholder so local testing never crashes.
 */

const isSmtpConfigured = () => {
  const host = String(process.env.SMTP_HOST || '').trim();
  return host && host !== 'smtp.mailtrap.io' && host !== 'localhost';
};

const createTransporter = () => {
  const host = String(process.env.SMTP_HOST || '').trim();
  const port = Number(process.env.SMTP_PORT || 587);
  const user = String(process.env.SMTP_USER || '').trim();
  const pass = String(process.env.SMTP_PASS || '').trim();

  // Real SMTP connection if valid host & credentials provided
  if (host && user && pass && !host.includes('your_smtp')) {
    return nodemailer.createTransport({
      host,
      port,
      secure: port === 465,
      auth: { user, pass },
      tls: {
        rejectUnauthorized: false,
      },
    });
  }

  // Local JSON/stream fallback transporter for testing without live SMTP server
  return {
    sendMail: async (options) => {
      console.log('----------------------------------------------------');
      console.log('[EmailService Dev Stream] Email mock-sent:');
      console.log(`  To: ${options.to}`);
      console.log(`  From: ${options.from}`);
      console.log(`  Subject: ${options.subject}`);
      console.log(`  Body: ${options.text}`);
      console.log('----------------------------------------------------');
      return { messageId: `mock-${Date.now()}` };
    },
  };
};

let transporterInstance = null;

const getTransporter = () => {
  if (!transporterInstance) {
    transporterInstance = createTransporter();
  }
  return transporterInstance;
};

/**
 * Send an email
 * @param {object} opts - { to, subject, text, html }
 */
export const sendEmail = async ({ to, subject, text, html, attachments = [], companyProfile = null }) => {
  const companyName = companyProfile?.companyName || 'Finance Team';
  const fromEmail = companyProfile?.email || process.env.SMTP_FROM_EMAIL || 'billing@digidara.com';
  const from = String(fromEmail).trim();
  const brandedSubject = String(subject || '').startsWith(`[${companyName}]`) ? subject : `[${companyName}] ${subject}`;
  const brandedText = `${text || ''}\n\nRegards,\n${companyName}`;
  const transporter = getTransporter();
  return transporter.sendMail({
    from: `"${companyName}" <${from}>`,
    to,
    subject: brandedSubject,
    text: brandedText,
    html: html || `<p>${brandedText.replace(/\n/g, '<br/>')}</p>`,
    attachments,
  });
};
