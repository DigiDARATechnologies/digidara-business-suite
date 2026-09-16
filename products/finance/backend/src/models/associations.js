import Tenant from './Tenant.js';
import FeatureEntitlement from './FeatureEntitlement.js';
import SaaSPlan from './SaaSPlan.js';
import TenantSubscription from './TenantSubscription.js';
import UsageCounter from './UsageCounter.js';
import Client from './Client.js';
import Invoice from './Invoice.js';
import Student from './Student.js';
import User from './User.js';
import Payment from './Payment.js';
import Session from './Session.js';
import AuditLog from './AuditLog.js';
import Project from './Project.js';
import PaymentMatch from './PaymentMatch.js';
import PaymentReminder from './PaymentReminder.js';
import InvoiceItem from './InvoiceItem.js';
import Notification from './Notification.js';
import ReminderOccurrence from './ReminderOccurrence.js';
import ReminderConfiguration from './ReminderConfiguration.js';
import Expense from './Expense.js'; import ExpenseDocument from './ExpenseDocument.js'; import ExpenseExtraction from './ExpenseExtraction.js'; import ExpenseExtractionItem from './ExpenseExtractionItem.js';
import Subscription from './Subscription.js'; import SubscriptionPayment from './SubscriptionPayment.js'; import SubscriptionReminderConfiguration from './SubscriptionReminderConfiguration.js';
import Contract from './Contract.js'; import ContractDocument from './ContractDocument.js';
import ContractMilestone from './ContractMilestone.js'; import ContractVersion from './ContractVersion.js'; import ContractTemplate from './ContractTemplate.js'; import ContractSection from './ContractSection.js';
import ContractSendHistory from './ContractSendHistory.js';
import InvoiceDeliveryHistory from './InvoiceDeliveryHistory.js';
import TenantInvitation from './TenantInvitation.js';
import WebhookEvent from './WebhookEvent.js';

User.hasMany(TenantInvitation, { foreignKey: 'invitedBy', as: 'sentInvitations' });
TenantInvitation.belongsTo(User, { foreignKey: 'invitedBy', as: 'inviter' });

Client.hasMany(Invoice, { foreignKey: 'clientId', as: 'invoices' });
Invoice.belongsTo(Client, { foreignKey: 'clientId', as: 'client' });
Student.hasMany(Invoice, { foreignKey: 'studentId', as: 'invoices' });
Invoice.belongsTo(Student, { foreignKey: 'studentId', as: 'student' });
Invoice.hasMany(InvoiceDeliveryHistory, { foreignKey: 'invoiceId', as: 'deliveryHistory', onDelete: 'CASCADE' });
InvoiceDeliveryHistory.belongsTo(Invoice, { foreignKey: 'invoiceId', as: 'invoice' });
Invoice.hasMany(InvoiceItem, { foreignKey: 'invoiceId', as: 'items', onDelete: 'CASCADE' });
InvoiceItem.belongsTo(Invoice, { foreignKey: 'invoiceId', as: 'invoice' });
Invoice.hasMany(Payment, { foreignKey: 'invoiceId', as: 'payments' });
Payment.belongsTo(Invoice, { foreignKey: 'invoiceId', as: 'invoice' });
Student.hasMany(Payment, { foreignKey: 'studentId', as: 'payments' });
Payment.belongsTo(Student, { foreignKey: 'studentId', as: 'student' });
Client.hasMany(Payment, { foreignKey: 'clientId', as: 'payments' });
Payment.belongsTo(Client, { foreignKey: 'clientId', as: 'client' });
User.hasMany(Payment, { foreignKey: 'recordedBy', as: 'recordedPayments' });
Payment.belongsTo(User, { foreignKey: 'recordedBy', as: 'recorder' });
User.hasMany(Session, { foreignKey: 'userId', as: 'sessions' });
Session.belongsTo(User, { foreignKey: 'userId', as: 'user' });
User.hasMany(AuditLog, { foreignKey: 'actorUserId', as: 'auditEvents' });
AuditLog.belongsTo(User, { foreignKey: 'actorUserId', as: 'actor' });

Client.hasMany(Project, { foreignKey: 'clientId', as: 'projects' });
Project.belongsTo(Client, { foreignKey: 'clientId', as: 'client' });
Student.hasMany(Project, { foreignKey: 'studentId', as: 'projects' });
Project.belongsTo(Student, { foreignKey: 'studentId', as: 'student' });
Project.hasMany(Contract, { foreignKey: 'projectId', as: 'contracts' });
Contract.belongsTo(Project, { foreignKey: 'projectId', as: 'project' });
Client.hasMany(Contract, { foreignKey: 'clientId', as: 'contracts' });
Contract.belongsTo(Client, { foreignKey: 'clientId', as: 'client' });
Contract.hasMany(ContractDocument, { foreignKey: 'contractId', as: 'documents' });
ContractDocument.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
Contract.hasMany(ContractMilestone, { foreignKey: 'contractId', as: 'milestones', onDelete: 'CASCADE' });
ContractMilestone.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
Contract.hasMany(ContractVersion, { foreignKey: 'contractId', as: 'versions', onDelete: 'CASCADE' });
ContractVersion.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
Contract.hasMany(ContractSection, { foreignKey: 'contractId', as: 'sections', onDelete: 'CASCADE' });
ContractSection.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
ContractTemplate.hasMany(ContractSection, { foreignKey: 'templateId', as: 'sections', onDelete: 'CASCADE' });
ContractSection.belongsTo(ContractTemplate, { foreignKey: 'templateId', as: 'template' });
Contract.hasMany(Invoice, { foreignKey: 'contractId', as: 'invoices' });
Invoice.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
ContractMilestone.hasMany(Invoice, { foreignKey: 'milestoneId', as: 'invoices' });
Invoice.belongsTo(ContractMilestone, { foreignKey: 'milestoneId', as: 'milestone' });
User.hasMany(Contract, { foreignKey: 'createdBy', as: 'createdContracts' });
Contract.belongsTo(User, { foreignKey: 'createdBy', as: 'creator' });
User.hasMany(Contract, { foreignKey: 'approvedBy', as: 'approvedContracts' });
Contract.belongsTo(User, { foreignKey: 'approvedBy', as: 'approver' });
User.hasMany(ContractDocument, { foreignKey: 'uploadedBy', as: 'uploadedContractDocuments' });
ContractDocument.belongsTo(User, { foreignKey: 'uploadedBy', as: 'uploader' });
Contract.hasMany(ContractSendHistory, { foreignKey: 'contractId', as: 'sendHistory', onDelete: 'CASCADE' });
ContractSendHistory.belongsTo(Contract, { foreignKey: 'contractId', as: 'contract' });
ContractDocument.hasMany(ContractSendHistory, { foreignKey: 'contractDocumentId', as: 'sendHistory' });
ContractSendHistory.belongsTo(ContractDocument, { foreignKey: 'contractDocumentId', as: 'document' });
User.hasMany(ContractSendHistory, { foreignKey: 'sentBy', as: 'contractSends' });
ContractSendHistory.belongsTo(User, { foreignKey: 'sentBy', as: 'sender' });

// PaymentMatch associations
Payment.hasOne(PaymentMatch, { foreignKey: 'paymentId', as: 'matchResult' });
PaymentMatch.belongsTo(Payment, { foreignKey: 'paymentId', as: 'payment' });
PaymentMatch.belongsTo(Invoice, { foreignKey: 'matchedInvoiceId', as: 'invoice' });
PaymentMatch.belongsTo(User, { foreignKey: 'reviewedBy', as: 'reviewer' });

// PaymentReminder associations
Invoice.hasMany(PaymentReminder, { foreignKey: 'invoiceId', as: 'reminders' });
PaymentReminder.belongsTo(Invoice, { foreignKey: 'invoiceId', as: 'invoice' });
User.hasMany(Invoice, { foreignKey: 'createdBy', as: 'createdInvoices' });
Invoice.belongsTo(User, { foreignKey: 'createdBy', as: 'creator' });
User.hasMany(Notification, { foreignKey: 'userId', as: 'notifications', onDelete: 'CASCADE' });
Notification.belongsTo(User, { foreignKey: 'userId', as: 'user' });
User.hasMany(ExpenseDocument, { foreignKey: 'uploadedBy', as: 'expenseDocuments' }); ExpenseDocument.belongsTo(User, { foreignKey: 'uploadedBy', as: 'uploader' });
ExpenseDocument.hasOne(ExpenseExtraction, { foreignKey: 'expenseDocumentId', as: 'extraction', onDelete: 'CASCADE' }); ExpenseExtraction.belongsTo(ExpenseDocument, { foreignKey: 'expenseDocumentId', as: 'document' });
ExpenseExtraction.hasMany(ExpenseExtractionItem, { foreignKey: 'expenseExtractionId', as: 'items', onDelete: 'CASCADE' }); ExpenseExtractionItem.belongsTo(ExpenseExtraction, { foreignKey: 'expenseExtractionId', as: 'extraction' });
ExpenseExtraction.belongsTo(User, { foreignKey: 'reviewedBy', as: 'reviewer' }); ExpenseExtraction.belongsTo(Expense, { foreignKey: 'approvedExpenseId', as: 'approvedExpense' });
User.hasMany(Subscription, { foreignKey: 'responsibleUserId', as: 'responsibleSubscriptions' }); Subscription.belongsTo(User, { foreignKey: 'responsibleUserId', as: 'responsibleUser' });
User.hasMany(Subscription, { foreignKey: 'createdBy', as: 'createdSubscriptions' }); Subscription.belongsTo(User, { foreignKey: 'createdBy', as: 'creator' });
Subscription.hasMany(SubscriptionPayment, { foreignKey: 'subscriptionId', as: 'payments' }); SubscriptionPayment.belongsTo(Subscription, { foreignKey: 'subscriptionId', as: 'subscription' });
Subscription.hasMany(Expense, { foreignKey: 'subscriptionId', as: 'expenses' }); Expense.belongsTo(Subscription, { foreignKey: 'subscriptionId', as: 'subscription' });
SubscriptionPayment.belongsTo(Expense, { foreignKey: 'expenseId', as: 'expense' });


// Tenant Associations
const tenantModels = [
  User, Client, Student, Project, Contract, Invoice, Payment, Expense,
  Subscription, AuditLog, ReminderConfiguration, ContractTemplate, TenantInvitation,
  TenantSubscription, UsageCounter
];

// Note: CompanyProfile should be added here too, I'll assume we'll just import it if needed.
// Wait, CompanyProfile is not exported/imported here. Let's explicitly define associations for the imported models.

tenantModels.forEach(model => {
  Tenant.hasMany(model, { foreignKey: 'tenantId', as: model.name.toLowerCase() + 's' });
  model.belongsTo(Tenant, { foreignKey: 'tenantId', as: 'tenant' });
});

// SaaSPlan association for TenantSubscription
TenantSubscription.belongsTo(SaaSPlan, { foreignKey: 'planId', as: 'plan' });
SaaSPlan.hasMany(FeatureEntitlement, { foreignKey: 'planId', as: 'entitlements' });

export { Tenant, Client, Invoice, InvoiceItem, InvoiceDeliveryHistory, Student, User, Payment, Project, PaymentMatch, PaymentReminder, Notification, ReminderOccurrence, ReminderConfiguration, ExpenseDocument, ExpenseExtraction, ExpenseExtractionItem, Subscription, SubscriptionPayment, SubscriptionReminderConfiguration, Contract, ContractDocument, ContractMilestone, ContractVersion, ContractTemplate, ContractSection, ContractSendHistory, TenantInvitation, SaaSPlan, TenantSubscription, FeatureEntitlement, UsageCounter, WebhookEvent };
