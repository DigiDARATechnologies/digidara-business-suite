const serviceError = (message) => Object.assign(new Error(message), { statusCode: 400 });

const parseUnits = (value, scale, field) => {
  const normalized = String(value ?? '').trim();
  if (!/^\d+(\.\d+)?$/.test(normalized)) throw serviceError(`${field} must be a valid non-negative number.`);
  const [whole, fraction = ''] = normalized.split('.');
  let units = BigInt(whole) * (10n ** BigInt(scale)) + BigInt(fraction.slice(0, scale).padEnd(scale, '0') || '0');
  if (Number(fraction[scale] || 0) >= 5) units += 1n;
  return units;
};

const roundedDivide = (numerator, denominator) => (numerator + denominator / 2n) / denominator;
const decimal = (units, scale = 2) => {
  const base = 10n ** BigInt(scale);
  return `${units / base}.${String(units % base).padStart(scale, '0')}`;
};

export const calculateInvoiceItems = (inputItems) => {
  if (!Array.isArray(inputItems) || inputItems.length === 0) throw serviceError('At least one invoice item is required.');
  if (inputItems.length > 200) throw serviceError('An invoice cannot contain more than 200 items.');
  let subtotal = 0n; let discountAmount = 0n; let taxAmount = 0n;

  const items = inputItems.map((item, index) => {
    const description = String(item?.description || '').trim();
    if (!description) throw serviceError(`Invoice item ${index + 1} requires a description.`);
    if (description.length > 500) throw serviceError(`Invoice item ${index + 1} description is too long.`);
    const quantity = parseUnits(item.qty ?? item.quantity, 3, `Invoice item ${index + 1} quantity`);
    const unitPrice = parseUnits(item.unitPrice, 2, `Invoice item ${index + 1} unit price`);
    const taxRate = parseUnits(item.tax ?? item.taxRate ?? 0, 2, `Invoice item ${index + 1} tax rate`);
    const discountRate = parseUnits(item.discount ?? item.discountRate ?? 0, 2, `Invoice item ${index + 1} discount rate`);
    if (quantity <= 0n || unitPrice <= 0n) throw serviceError(`Invoice item ${index + 1} quantity and unit price must be greater than zero.`);
    if (taxRate > 10000n || discountRate > 10000n) throw serviceError(`Invoice item ${index + 1} tax and discount rates cannot exceed 100%.`);
    const lineSubtotal = roundedDivide(unitPrice * quantity, 1000n);
    const lineDiscount = roundedDivide(lineSubtotal * discountRate, 10000n);
    const taxable = lineSubtotal - lineDiscount;
    const lineTax = roundedDivide(taxable * taxRate, 10000n);
    const lineTotal = taxable + lineTax;
    subtotal += lineSubtotal; discountAmount += lineDiscount; taxAmount += lineTax;
    return { sortOrder: index, description, quantity: decimal(quantity, 3), unitPrice: decimal(unitPrice), taxRate: decimal(taxRate), taxAmount: decimal(lineTax), discountRate: decimal(discountRate), discountAmount: decimal(lineDiscount), lineSubtotal: decimal(lineSubtotal), lineTotal: decimal(lineTotal) };
  });
  const total = subtotal - discountAmount + taxAmount;
  return { items, subtotal: decimal(subtotal), discountAmount: decimal(discountAmount), taxAmount: decimal(taxAmount), totalAmount: decimal(total), amount: decimal(total) };
};
