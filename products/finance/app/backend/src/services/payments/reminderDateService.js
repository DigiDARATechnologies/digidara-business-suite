export const BUSINESS_TIME_ZONE = 'Asia/Kolkata';
const DATE_ONLY = /^(\d{4})-(\d{2})-(\d{2})$/;
export const todayDateOnly = (now = new Date()) => new Intl.DateTimeFormat('en-CA', { timeZone: BUSINESS_TIME_ZONE, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
export const dateOnlyToEpochDay = (value) => { const match = DATE_ONLY.exec(String(value || '')); if (!match) throw new Error(`Invalid DATEONLY value: ${value}`); return Math.floor(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])) / 86400000); };
export const differenceInCalendarDays = (left, right) => dateOnlyToEpochDay(left) - dateOnlyToEpochDay(right);
