# DigiDARA Finance database migration guide

Migrations in `backend/migrations` are the authoritative schema source. Sequelize models are runtime mappings only. Backend startup authenticates the MySQL connection and refuses to start when a migration is pending; it does not call `sequelize.sync()` or execute `ALTER TABLE` helpers.

## Before every migration

1. Stop application writes and record the deployed application version.
2. Take and verify a MySQL backup. Never rely on migration rollback as the only recovery mechanism.
3. From `backend`, run `npm run migrate:status` and review every pending filename.
4. Test the same migration and application build against a restored staging copy.

Do not put database credentials or backup contents in this repository.

## Development workflow

```bash
cd backend
npm run migrate:status
npm run migrate:up
npm test
```

Use migrations for local development too. A new empty database is built from the complete ordered migration list. Existing pre-migration databases are adopted by idempotent table/column checks and then recorded in `SequelizeMeta`.

## Production workflow

After a verified backup and maintenance window, deploy the code, run `npm run migrate:status`, then run `npm run migrate:up` once. Start the backend only after status shows every migration as `up`. Never run `sync({ alter: true })` or `sync({ force: true })`.

## Rollback

`npm run migrate:down` rolls back only the latest applied migration. Review its `down` implementation first. Core-schema rollback drops tables and is destructive; restore the verified backup instead of rolling core migrations down on a populated production database.

## Payment integrity rules

- New invoice and student payment requests require an `Idempotency-Key` header. The key is unique and stores a SHA-256 request fingerprint. An identical replay returns the existing payment; conflicting reuse returns `409`.
- The invoice or student row is locked inside the payment transaction before the outstanding balance is calculated, preventing concurrent overpayment.
- Invoice-payment `clientId` is derived from the invoice. Invoices with payment history cannot be reassigned, and clients with finance history cannot be deleted.
- `referenceNumber` is optional and intentionally not globally unique: cash can have no reference, and external systems can reuse reference formats. Idempotency is the duplicate-write control.
- Only `completed` payments count financially. Reversal changes status and never deletes the transaction.
- Transaction-backed collections use `Payment.paymentDate`. A legacy `Paid` invoice with no payment rows remains collected using its invoice record date, and is never double-counted with a transaction.

## Index rationale

- Invoice `clientId`, `paymentStatus`, `issueDate`, and `dueDate`: relationship, status, reporting-period, and ageing queries.
- Payment `invoiceId`, `studentId`, `clientId`, `paymentDate`, and `status`: balance, history, collection-period, and reversal-aware queries.
- Unique Payment `idempotencyKey`: authoritative retry/double-submission protection.
- Expense `expenseDate` and `category`: period totals and category analysis.

Foreign-key policy preserves finance history: payment targets use `RESTRICT`; payment recorder and denormalized client links use `SET NULL`; invoice client links use `SET NULL` for legacy compatibility while the API prevents deletion of a client with linked history.
