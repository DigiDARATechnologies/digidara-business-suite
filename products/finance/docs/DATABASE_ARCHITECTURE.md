# DigiDARA Finance database architecture

All models use integer auto-increment `id` primary keys and Sequelize `createdAt`/`updatedAt` timestamps. The ordered files in `backend/migrations` are the schema authority; models under `backend/src/models` are runtime mappings.

| Model / table | Required and unique fields | Nullable fields | Status / enum fields | Relationships and indexes |
| --- | --- | --- | --- | --- |
| User / Users | username, email (unique), password | phone | role: `User` or `Admin` at model validation | Payment.recordedBy → User, `SET NULL` |
| Student / Students | name, email (unique) | phone, course, fees | status string, default Active | Payment.studentId → Student, `RESTRICT` |
| Client / Clients | clientName, email (unique) | company, amount | status string, default Active | Invoice/Payment client links; API blocks deletion when history exists |
| Invoice / Invoices | invoiceNumber (unique), amount, invoiceCategory | clientId, issueDate, dueDate | category `BB/BC/BE`; paymentStatus contract | clientId FK `SET NULL`; indexes on client, status, issue date, due date |
| Expense / Expenses | category, amount, expenseType | expenseDate, description | type `Direct/Indirect` | indexes on expense date and category |
| Payment / Payments | paymentType, positive amount, paymentDate, paymentMethod, status | exactly one of invoiceId/studentId; clientId, reference, notes, recordedBy, idempotency fields | type `invoice/student_fee`; method enum; status `completed/reversed` | target FKs; date/status/target indexes; unique nullable idempotency key |
| CompanyProfile / CompanyProfiles | companyName, email | phone, gst, website, address | none | singleton-style application use |
| Account / Accounts | name and code (unique), type | none | accounting type enum | JournalLine.accountId `RESTRICT` |
| JournalEntry / JournalEntries | entryDate, sourceType, sourceId | memo | none | JournalLine entry parent |
| JournalLine / JournalLines | journalEntryId, accountId, debit, credit | memo | none | entry `CASCADE`; account `RESTRICT` |

Payment target validation requires an invoice payment to have only `invoiceId`, and a student-fee payment to have only `studentId`. Invoice-payment `clientId` is derived from the invoice rather than trusted from input.

## Migration coverage and drift resolution

- `20260601000100` creates the complete operational schema and reporting indexes for a clean database.
- `20260703000100` creates the ledger schema.
- `20260811000000` adopts the former runtime-added User phone, Invoice category, and Expense type columns.
- `20260811000100` adds nullable legacy-safe Invoice.clientId, its index, and FK.
- `20260811000200` creates Payments, FKs, and query indexes.
- `20260811000300` adds persisted payment idempotency and its unique index.
- `20260811000400` aligns payment-target FKs to `RESTRICT` and removes redundant legacy invoice-number indexes created by historical sync runs.

The former `sequelize.sync()` and three `ensure*Columns` startup calls were removed. Startup performs connection and pending-migration validation only. No model field intentionally remains outside migration coverage.

`referenceNumber` is not unique or indexed because it is optional, cash commonly has none, and external reference namespaces are not guaranteed global. Duplicate API writes are controlled by `idempotencyKey` and `requestFingerprint`.
