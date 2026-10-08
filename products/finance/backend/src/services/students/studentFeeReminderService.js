import Student from '../../models/Student.js'; import Tenant from '../../models/Tenant.js'; import User, { USER_ROLES, USER_STATUSES } from '../../models/User.js';
import { getReminderConfiguration } from '../settings/reminderConfigurationService.js';
import { calculateStudentBalance } from '../payments/paymentService.js'; import { differenceInCalendarDays, todayDateOnly } from '../payments/reminderDateService.js'; import { sendEmailNotification, sendInAppNotification } from '../notifications/notificationService.js'; import { recordAuditEvent } from '../audit/auditService.js';
import { buildBrandedReminderEmail } from '../email/reminderEmailTemplate.js';

export const evaluateStudentFeeReminder = (student, balance, config, today) => {
  if (student.status !== 'Active' || !student.feeRemindersEnabled || !student.feeDueDate || Number(balance.outstandingBalance) <= 0) return null;
  const days = differenceInCalendarDays(student.feeDueDate, today);
  if (days > 0 && days <= Number(config.daysBeforeDue)) return { type: `STUDENT_FEE_DUE_${days}_DAY`, title: `${student.name}'s fee is due in ${days} day${days === 1 ? '' : 's'}`, days };
  if (days === 0 && config.reminderOnDueDate) return { type: 'STUDENT_FEE_DUE_TODAY', title: `${student.name}'s fee is due today`, days };
  if (days < 0) { const overdue = -days; const initial = Number(config.initialOverdueDays); const interval = Number(config.repeatOverdueIntervalDays); const occurrence = overdue >= initial && (overdue - initial) % interval === 0 ? Math.floor((overdue - initial) / interval) + 1 : 0; if (occurrence && occurrence <= Number(config.maxOverdueReminders)) return { type: `STUDENT_FEE_OVERDUE_${occurrence}`, title: `${student.name}'s fee is overdue by ${overdue} days`, days }; }
  return null;
};

export const runStudentFeeReminderAgent = async (triggeredBy = 'agent', auditContext = {}, { studentId = null } = {}) => {
  const summary = { totalEvaluated: 0, sentCount: 0, skippedCount: 0, failedCount: 0, details: [] };
  const students = await Student.findAll({ where: { ...(studentId ? { id: studentId } : {}) }, include: [{ model: Tenant, as: 'tenant', attributes: ['studentsModuleEnabled'], required: true, where: { studentsModuleEnabled: true } }] }); const today = todayDateOnly();
  const configurations = new Map(); const admins = new Map();
  for (const student of students) { summary.totalEvaluated += 1; try { const balance = await calculateStudentBalance(student.id, student.tenantId);
      const config = configurations.get(student.tenantId) || await getReminderConfiguration(student.tenantId); configurations.set(student.tenantId, config);
      if (!config.invoiceRemindersEnabled) { summary.skippedCount += 1; continue; }
      const admin = admins.get(student.tenantId) || await User.findOne({ where: { tenantId: student.tenantId, role: USER_ROLES.ADMIN, status: USER_STATUSES.ACTIVE }, order: [['id', 'ASC']] }); admins.set(student.tenantId, admin);
      const candidate = evaluateStudentFeeReminder(student, balance, config, today); if (!candidate) { summary.skippedCount += 1; continue; }
      const { default: CompanyProfile } = await import('../../models/CompanyProfile.js');
      const companyProfile = await CompanyProfile.findOne({ where: { tenantId: student.tenantId } }).catch(() => null);
      const companyName = companyProfile?.companyName || 'Finance Team';
      const message = `This is a ${companyName} reminder for ${student.name}. Outstanding course fee balance: INR ${Number(balance.outstandingBalance).toLocaleString('en-IN')}. Due date: ${student.feeDueDate}.`; const outcomes = [];
      if (config.internalNotificationEnabled && admin) outcomes.push(await sendInAppNotification({ userId: admin.id, type: candidate.type, title: candidate.title, message, entityType: 'Student', entityId: student.id, scheduledDate: today }));
      if (config.customerEmailEnabled) { const html = buildBrandedReminderEmail({ companyProfile, badge: candidate.days < 0 ? 'Overdue' : candidate.days === 0 ? 'Due today' : 'Upcoming', badgeTone: candidate.days < 0 ? 'rose' : candidate.days === 0 ? 'amber' : 'green', heading: candidate.title, greeting: `Hi ${student.name},`, body: candidate.days < 0 ? `Our records show that your course fee payment is overdue. Please complete the payment at the earliest or contact the ${companyName} finance team if you need assistance.` : candidate.days === 0 ? 'Your course fee payment is due today. Please complete the payment to keep your account up to date.' : `Your course fee payment is due in ${candidate.days} day${candidate.days === 1 ? '' : 's'}. Please complete it on or before the due date.`, details: [{ label: 'Student', value: student.name }, { label: 'Course', value: student.course || 'Not specified' }, { label: 'Outstanding balance', value: `INR ${Number(balance.outstandingBalance).toLocaleString('en-IN')}` }, { label: 'Fee due date', value: student.feeDueDate }] }); outcomes.push(await sendEmailNotification({ destination: student.email, recipientType: 'student', type: candidate.type, title: candidate.title, message, html, entityType: 'Student', entityId: student.id, scheduledDate: today })); }
      const sent = outcomes.some((item) => item.status === 'sent'); const duplicate = outcomes.length && outcomes.every((item) => item.status === 'duplicate'); if (sent) summary.sentCount += 1; else if (duplicate) summary.skippedCount += 1; else summary.failedCount += 1; summary.details.push({ studentId: student.id, daysUntilDue: candidate.days, outcomes }); if (sent) await recordAuditEvent({ action: 'STUDENT_FEE_REMINDER_SENT', entityType: 'Student', entityId: student.id, description: candidate.title, metadata: { triggeredBy, daysUntilDue: candidate.days }, context: auditContext });
    } catch (error) { summary.failedCount += 1; summary.details.push({ studentId: student.id, error: String(error.message || error) }); } }
  return summary;
};
