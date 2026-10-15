import { DataTypes } from 'sequelize';
import * as createSaaSPlans from '../../migrations/20260915000200-create-saas-plans.js';
import * as backfillTenantSubscriptions from '../../migrations/20260915001000-backfill-tenant-subscriptions.js';
import * as tenantSubscriptions from '../../migrations/20260915002000-create-tenant-subscriptions.js';
import * as addBillingFieldsAndWebhooks from '../migrations/20260916000000-add-billing-fields-and-webhooks.js';
import * as core from '../../migrations/20260601000100-create-core-operational-schema.js';
import * as ledger from '../../migrations/20260703000100-create-ledger-foundation.js';
import * as runtimeColumns from '../../migrations/20260811000000-migrate-runtime-columns.js';
import * as invoiceClient from '../../migrations/20260811000100-add-client-id-to-invoices.js';
import * as payments from '../../migrations/20260811000200-create-payments.js';
import * as paymentIdempotency from '../../migrations/20260811000300-add-payment-idempotency.js';
import * as financeConstraints from '../../migrations/20260811000400-align-finance-constraints-and-indexes.js';
import * as accountability from '../../migrations/20260811000500-add-accountability-foundation.js';
import * as projects from '../../migrations/20260813000100-create-projects.js';
import * as paymentMatches from '../../migrations/20260814000100-create-payment-matches.js';
import * as paymentReminders from '../../migrations/20260814000200-create-payment-reminders.js';
import * as expenseExpiry from '../../migrations/20260814000300-add-subscription-expiry-to-expenses.js';
import * as invoiceFoundation from '../../migrations/20260819000100-strengthen-invoice-foundation.js';
import * as invoiceItemOrder from '../../migrations/20260819000200-add-invoice-item-sort-order.js';
import * as upcomingReminderTier from '../../migrations/20260820000100-add-upcoming-payment-reminder-tier.js';
import * as invoiceCollectionAgent from '../../migrations/20260820000200-create-invoice-collection-agent.js';
import * as expenseExtractionAgent from '../../migrations/20260820000300-create-expense-extraction-agent.js';
import * as subscriptionTracker from '../../migrations/20260820000400-create-subscription-tracker.js';
import * as studentFeeReminders from '../../migrations/20260820000500-add-student-fee-reminders.js';
import * as studentInvoices from '../../migrations/20260820000600-link-students-to-invoices.js';
import * as studentInvoiceCategory from '../../migrations/20260820000700-add-student-invoice-category.js';
import * as contractsAndDocuments from '../../migrations/20260825000100-create-contracts-and-documents.js';
import * as customContractType from '../../migrations/20260825000200-add-custom-contract-type.js';
import * as contractManagementFoundation from '../../migrations/20260827000100-expand-contract-management-foundation.js';
import * as contractDocumentWorkflow from '../../migrations/20260827000200-add-contract-document-workflow.js';
import * as invoiceDeliveryHistory from '../../migrations/20260827000300-create-invoice-delivery-history.js';
import * as subscriptionResponsibleEmail from '../../migrations/20260828000100-add-subscription-responsible-email.js';
import * as subscriptionMobileContact from '../../migrations/20260828000200-add-subscription-mobile-contact.js';
import * as tenantIsolation from '../../migrations/20260912000100-create-tenant-and-isolate.js';
import * as isolateLedger from '../../migrations/20260912000200-isolate-ledger-and-fix-indexes.js';
import * as tenantInvitations from '../../migrations/20260915000100-create-tenant-invitations.js';
import * as createFeatureEntitlements from '../../migrations/20260920000100-create-feature-entitlements.js';
import * as seedFreePlanEntitlements from '../../migrations/20260920000200-seed-free-plan-entitlements.js';
import * as createUsageCounters from '../../migrations/20260921000100-create-usage-counters.js';
import * as addLockoutToUsers from '../migrations/20260923000000-add-lockout-to-users.js';
import * as scopeInvoiceContractNumbers from '../../migrations/20260924000100-scope-invoice-contract-numbers-to-tenant.js';
import * as addPhoneAndAddressToClients from '../migrations/20260924000000-add-phone-and-address-to-clients.js';
import * as enforceTenantId from '../../migrations/20261001000000-enforce-tenantid-not-null.js';
import * as fixInvoiceAmountPrecision from '../migrations/20260925000000-fix-invoice-amount-precision.js';
import * as fixTenantEmailUniqueIndexes from '../../migrations/20261002000000-fix-tenant-email-unique-indexes.js';
import * as alignMoneyPrecision from '../../migrations/20261003000000-align-money-precision.js';
import createInvoiceSettings from '../../migrations/20261004000100-create-invoice-settings.js';
import * as addGoogleIdToUsers from '../../migrations/20261005000000-add-googleid-to-users.js';
import * as addCompanyProfileLogo from '../../migrations/20261006000100-add-company-profile-logo.js';
import * as addStudentModuleToggle from '../../migrations/20261008000100-add-student-module-toggle.js';
import * as addLaunchPlans from '../../migrations/20261013000100-add-launch-plans.js';
import * as lowerPlanPrices from '../../migrations/20261015000100-lower-plan-prices.js';
import * as scopeReminderConfigurations from '../../migrations/20261008000200-scope-reminder-configurations-to-tenant.js';
import * as clearCrossTenantExpenseDuplicateLinks from '../../migrations/20261008000300-clear-cross-tenant-expense-duplicate-links.js';

export const migrations = Object.freeze([
  ['20260601000100-create-core-operational-schema.js', core],
  ['20260703000100-create-ledger-foundation.js', ledger],
  ['20260811000000-migrate-runtime-columns.js', runtimeColumns],
  ['20260811000100-add-client-id-to-invoices.js', invoiceClient],
  ['20260811000200-create-payments.js', payments],
  ['20260811000300-add-payment-idempotency.js', paymentIdempotency],
  ['20260811000400-align-finance-constraints-and-indexes.js', financeConstraints],
  ['20260811000500-add-accountability-foundation.js', accountability],
  ['20260813000100-create-projects.js', projects],
  ['20260814000100-create-payment-matches.js', paymentMatches],
  ['20260814000200-create-payment-reminders.js', paymentReminders],
  ['20260814000300-add-subscription-expiry-to-expenses.js', expenseExpiry],
  ['20260819000100-strengthen-invoice-foundation.js', invoiceFoundation],
  ['20260819000200-add-invoice-item-sort-order.js', invoiceItemOrder],
  ['20260820000100-add-upcoming-payment-reminder-tier.js', upcomingReminderTier],
  ['20260820000200-create-invoice-collection-agent.js', invoiceCollectionAgent],
  ['20260820000300-create-expense-extraction-agent.js', expenseExtractionAgent],
  ['20260820000400-create-subscription-tracker.js', subscriptionTracker],
  ['20260820000500-add-student-fee-reminders.js', studentFeeReminders],
  ['20260820000600-link-students-to-invoices.js', studentInvoices],
  ['20260820000700-add-student-invoice-category.js', studentInvoiceCategory],
  ['20260825000100-create-contracts-and-documents.js', contractsAndDocuments],
  ['20260825000200-add-custom-contract-type.js', customContractType],
  ['20260827000100-expand-contract-management-foundation.js', contractManagementFoundation],
  ['20260827000200-add-contract-document-workflow.js', contractDocumentWorkflow],
  ['20260827000300-create-invoice-delivery-history.js', invoiceDeliveryHistory],
  ['20260828000100-add-subscription-responsible-email.js', subscriptionResponsibleEmail],
  ['20260828000200-add-subscription-mobile-contact.js', subscriptionMobileContact],
  ['20260912000100-create-tenant-and-isolate.js', tenantIsolation],
  ['20260912000200-isolate-ledger-and-fix-indexes.js', isolateLedger],
  ['20260915000100-create-tenant-invitations.js', tenantInvitations],
  ['20260915000200-create-saas-plans.js', createSaaSPlans],
  ['20260915002000-create-tenant-subscriptions.js', tenantSubscriptions],
  ['20260915001000-backfill-tenant-subscriptions.js', backfillTenantSubscriptions],
  ['20260916000000-add-billing-fields-and-webhooks.js', addBillingFieldsAndWebhooks],
  ['20260920000100-create-feature-entitlements.js', createFeatureEntitlements],
  ['20260920000200-seed-free-plan-entitlements.js', seedFreePlanEntitlements],
  ['20260921000100-create-usage-counters.js', createUsageCounters],
  ['20260923000000-add-lockout-to-users.js', addLockoutToUsers],
  ['20260924000100-scope-invoice-contract-numbers-to-tenant.js', scopeInvoiceContractNumbers],
  ['20260924000000-add-phone-and-address-to-clients.js', addPhoneAndAddressToClients],
  ['20261001000000-enforce-tenantid-not-null.js', enforceTenantId],
  ['20260925000000-fix-invoice-amount-precision.js', fixInvoiceAmountPrecision],
  ['20261002000000-fix-tenant-email-unique-indexes.js', fixTenantEmailUniqueIndexes],
  ['20261003000000-align-money-precision.js', alignMoneyPrecision],
  ['20261004000100-create-invoice-settings.js', createInvoiceSettings],
  ['20261005000000-add-googleid-to-users.js', addGoogleIdToUsers],
  ['20261006000100-add-company-profile-logo.js', addCompanyProfileLogo],
  ['20261008000100-add-student-module-toggle.js', addStudentModuleToggle],
  ['20261008000200-scope-reminder-configurations-to-tenant.js', scopeReminderConfigurations],
  ['20261008000300-clear-cross-tenant-expense-duplicate-links.js', clearCrossTenantExpenseDuplicateLinks],
  ['20261013000100-add-launch-plans.js', addLaunchPlans],
  ['20261015000100-lower-plan-prices.js', lowerPlanPrices],
]);

const ensureMetadata = async (queryInterface) => {
  const tables = (await queryInterface.showAllTables()).map(String).map((name) => name.toLowerCase());
  if (!tables.includes('sequelizemeta')) await queryInterface.createTable('SequelizeMeta', { name: { type: DataTypes.STRING, allowNull: false, primaryKey: true } });
};

export const migrationStatus = async (sequelize) => {
  const queryInterface = sequelize.getQueryInterface();
  const tables = (await queryInterface.showAllTables()).map(String).map((name) => name.toLowerCase());
  if (!tables.includes('sequelizemeta')) return migrations.map(([name]) => ({ name, status: 'pending' }));
  const [rows] = await sequelize.query('SELECT name FROM SequelizeMeta ORDER BY name');
  const applied = new Set(rows.map((row) => row.name));
  return migrations.map(([name]) => ({ name, status: applied.has(name) ? 'up' : 'pending' }));
};

export const migrateUp = async (sequelize) => {
  const queryInterface = sequelize.getQueryInterface();
  await ensureMetadata(queryInterface);
  const status = await migrationStatus(sequelize);
  for (const item of status.filter((entry) => entry.status === 'pending')) {
    const migration = migrations.find(([name]) => name === item.name)[1];
    await migration.up(queryInterface, DataTypes);
    await queryInterface.bulkInsert('SequelizeMeta', [{ name: item.name }]);
  }
  return migrationStatus(sequelize);
};

export const migrateDown = async (sequelize) => {
  const queryInterface = sequelize.getQueryInterface();
  const status = await migrationStatus(sequelize);
  const latest = [...status].reverse().find((entry) => entry.status === 'up');
  if (!latest) return status;
  const migration = migrations.find(([name]) => name === latest.name)[1];
  await migration.down(queryInterface, DataTypes);
  await queryInterface.bulkDelete('SequelizeMeta', { name: latest.name });
  return migrationStatus(sequelize);
};

export const assertNoPendingMigrations = async (sequelize) => {
  const pending = (await migrationStatus(sequelize)).filter((entry) => entry.status === 'pending');
  if (pending.length) throw new Error(`Database has ${pending.length} pending migration(s). Run npm run migrate:up after taking a backup.`);
};
