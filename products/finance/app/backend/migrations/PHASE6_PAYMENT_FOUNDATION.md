# Phase 6 migration and rollback strategy

## Existing state

- `Invoices.id`, `Clients.id`, `Students.id`, and `Users.id` are integer primary keys.
- Invoice amount, issue date, due date, and string payment status already exist.
- Invoice client details submitted by the UI were not persisted by the Invoice model.
- Existing paid invoices have no trustworthy payment-received date.

## Additive migration

1. Add nullable `Invoices.clientId`, indexed and constrained to `Clients.id` with `ON DELETE SET NULL`.
2. Create `Payments` with nullable invoice, student, client, and recorder references plus indexed payment date and status.
3. Preserve every existing row. No automatic client matching or historical payment creation is performed.

## Compatibility

An invoice marked Paid with no Payment rows remains a legacy-paid invoice and contributes its full amount to collected revenue using its issue date (or created date) only as a documented fallback. Once transactional payments exist, completed Payment rows are the source of paid amount and collection date.

## Rollback

Rollback drops `Payments` first, then removes the invoice client foreign key, index, and nullable column. This does not delete invoices or clients, but Payment history would be lost; production rollback therefore requires a Payment-table backup and an explicit operator decision.
