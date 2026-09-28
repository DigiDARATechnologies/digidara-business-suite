const DATE_ONLY_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;

export const isValidDateOnly = (value) => {
  if (typeof value !== 'string') return false;

  const match = DATE_ONLY_PATTERN.exec(value);
  if (!match) return false;

  const [, yearText, monthText, dayText] = match;
  const year = Number(yearText);
  const month = Number(monthText);
  const day = Number(dayText);
  const date = new Date(Date.UTC(year, month - 1, day));

  return date.getUTCFullYear() === year
    && date.getUTCMonth() === month - 1
    && date.getUTCDate() === day;
};

export const normalizeDateOnly = (value, fieldName) => {
  if (value === undefined || value === null || value === '') return null;

  let normalized = typeof value === 'string' ? value.trim() : value;
  
  if (typeof normalized === 'string' && normalized.includes('T')) {
    normalized = normalized.split('T')[0];
  }

  if (!isValidDateOnly(normalized)) {
    throw new Error(`${fieldName} must be a valid date in YYYY-MM-DD format.`);
  }

  return normalized;
};
