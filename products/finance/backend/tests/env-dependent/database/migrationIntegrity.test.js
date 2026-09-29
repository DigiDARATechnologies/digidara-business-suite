import assert from 'node:assert/strict';
import test from 'node:test';
import * as coreMigration from '../../../migrations/20260601000100-create-core-operational-schema.js';
import * as runtimeMigration from '../../../migrations/20260811000000-migrate-runtime-columns.js';
import * as idempotencyMigration from '../../../migrations/20260811000300-add-payment-idempotency.js';
import * as constraintsMigration from '../../../migrations/20260811000400-align-finance-constraints-and-indexes.js';
import * as upcomingReminderTierMigration from '../../../migrations/20260820000100-add-upcoming-payment-reminder-tier.js';
import { migrations, migrationStatus } from '../../../src/config/migrations.js';

const types = {
  INTEGER: 'INTEGER', STRING: Object.assign((length) => `STRING(${length})`, { toString: () => 'STRING' }), DATE: 'DATE', DATEONLY: 'DATEONLY', TEXT: 'TEXT', BOOLEAN: 'BOOLEAN',
  DECIMAL: (precision, scale) => `DECIMAL(${precision},${scale})`, ENUM: (...values) => `ENUM(${values.join(',')})`,
};

test('core migration creates and reverses every operational model table', async () => {
  const tables = new Set();
  const indexes = new Map();
  const queryInterface = {
    showAllTables: async () => [...tables],
    createTable: async (name) => { tables.add(name); },
    dropTable: async (name) => { tables.delete(name); },
    showIndex: async (name) => indexes.get(name) || [],
    addIndex: async (name, _columns, options) => indexes.set(name, [...(indexes.get(name) || []), { name: options.name }]),
  };
  await coreMigration.up(queryInterface, types);
  assert.deepEqual([...tables].sort(), ['Clients', 'CompanyProfiles', 'Expenses', 'Invoices', 'Students', 'Users']);
  assert.equal((indexes.get('Invoices') || []).length, 3);
  assert.equal((indexes.get('Expenses') || []).length, 2);
  await coreMigration.down(queryInterface);
  assert.equal(tables.size, 0);
});

test('runtime-column migration adopts former startup mutations with reversible up/down', async () => {
  const definitions = { Users: {}, Invoices: {}, Expenses: {} };
  const queryInterface = {
    describeTable: async (name) => definitions[name],
    addColumn: async (table, column) => { definitions[table][column] = {}; },
    removeColumn: async (table, column) => { delete definitions[table][column]; },
  };
  await runtimeMigration.up(queryInterface, types);
  assert.ok(definitions.Users.phone && definitions.Invoices.invoiceCategory && definitions.Expenses.expenseType);
  await runtimeMigration.down(queryInterface);
  assert.deepEqual(definitions, { Users: {}, Invoices: {}, Expenses: {} });
});

test('payment idempotency migration adds unique protection and has a reversible down', async () => {
  // Clean-database path: tenant isolation is introduced by a later migration, so the
  // composite unique index must not reference tenantId at this point in history.
  const cleanPayment = {};
  const cleanIndexes = [];
  const cleanInterface = {
    describeTable: async () => cleanPayment,
    addColumn: async (_table, column) => { cleanPayment[column] = {}; },
    removeColumn: async (_table, column) => { delete cleanPayment[column]; },
    showIndex: async () => cleanIndexes,
    addIndex: async (_table, _columns, options) => cleanIndexes.push(options),
    removeIndex: async () => cleanIndexes.splice(0),
  };
  await idempotencyMigration.up(cleanInterface, types);
  assert.ok(cleanPayment.idempotencyKey && cleanPayment.requestFingerprint);
  assert.equal(cleanIndexes.length, 0, 'clean database must not reference tenantId yet');
  await idempotencyMigration.down(cleanInterface);
  assert.deepEqual(cleanPayment, {});

  // Tenant-scoped path: the unique index is created exactly once and is reversible.
  const tenantPayment = { tenantId: {} };
  const tenantIndexes = [];
  const tenantInterface = {
    describeTable: async () => tenantPayment,
    addColumn: async (_table, column) => { tenantPayment[column] = {}; },
    removeColumn: async (_table, column) => { delete tenantPayment[column]; },
    showIndex: async () => tenantIndexes,
    addIndex: async (_table, _columns, options) => tenantIndexes.push(options),
    removeIndex: async () => tenantIndexes.splice(0),
  };
  await idempotencyMigration.up(tenantInterface, types);
  assert.ok(tenantPayment.idempotencyKey && tenantPayment.requestFingerprint);
  assert.equal(tenantIndexes.length, 1);
  assert.equal(tenantIndexes[0].name, 'payments_tenant_idempotency_key_uq');
  assert.equal(tenantIndexes[0].unique, true);
  await idempotencyMigration.up(tenantInterface, types);
  assert.equal(tenantIndexes.length, 1, 'existing unique index must not be recreated');
  await idempotencyMigration.down(tenantInterface);
  assert.deepEqual(tenantPayment, { tenantId: {} });
});

test('read-only startup migration status does not create schema metadata', async () => {
  let created = false;
  const sequelize = { getQueryInterface: () => ({ showAllTables: async () => [], createTable: async () => { created = true; } }) };
  const status = await migrationStatus(sequelize);
  assert.equal(created, false);
  assert.equal(status.length, migrations.length);
  assert.ok(status.every((entry) => entry.status === 'pending'));
});

test('finance constraint migration restricts payment targets and removes duplicate invoice indexes', async () => {
  let references = [{ columnName: 'invoiceId', constraintName: 'old_invoice_fk' }, { columnName: 'studentId', constraintName: 'old_student_fk' }];
  const indexes = [
    { name: 'invoiceNumber', unique: true, fields: [{ attribute: 'invoiceNumber' }] },
    { name: 'invoiceNumber_2', unique: true, fields: [{ attribute: 'invoiceNumber' }] },
  ];
  const added = [];
  const queryInterface = {
    getForeignKeyReferencesForTable: async () => references,
    removeConstraint: async (_table, name) => { references = references.filter((item) => item.constraintName !== name); },
    addConstraint: async (_table, options) => { added.push(options); references.push({ columnName: options.fields[0], constraintName: options.name }); },
    showIndex: async () => indexes,
    removeIndex: async (_table, name) => indexes.splice(indexes.findIndex((index) => index.name === name), 1),
  };
  await constraintsMigration.up(queryInterface);
  assert.ok(added.slice(0, 2).every((constraint) => constraint.onDelete === 'RESTRICT'));
  assert.deepEqual(indexes.map((index) => index.name), ['invoiceNumber']);
  await constraintsMigration.down(queryInterface);
  assert.ok(added.slice(-2).every((constraint) => constraint.onDelete === 'SET NULL'));
});

test('payment reminder tier migration adds upcoming reminders and has a safe downgrade', async () => {
  const changes = [];
  const queries = [];
  const queryInterface = {
    describeTable: async () => ({ tier: {} }),
    changeColumn: async (_table, column, definition) => changes.push({ column, definition }),
    sequelize: { query: async (sql) => queries.push(sql) },
  };
  await upcomingReminderTierMigration.up(queryInterface, types);
  assert.match(String(changes[0].definition.type), /upcoming/);
  await upcomingReminderTierMigration.down(queryInterface, types);
  assert.match(queries[0], /polite.*upcoming/i);
  assert.doesNotMatch(String(changes[1].definition.type), /upcoming/);
});
