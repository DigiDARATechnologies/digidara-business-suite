import Invoice from '../../models/Invoice.js';
import InvoiceItem from '../../models/InvoiceItem.js';

export const createInvoiceRecord = async (values, items, transaction) => {
  const invoice = await Invoice.create(values, { transaction });
  await InvoiceItem.bulkCreate(items.map((item) => ({ ...item, invoiceId: invoice.id })), { transaction });
  return invoice;
};

export const replaceInvoiceItems = async (invoiceId, items, transaction) => {
  await InvoiceItem.destroy({ where: { invoiceId }, transaction });
  await InvoiceItem.bulkCreate(items.map((item) => ({ ...item, invoiceId })), { transaction });
};
