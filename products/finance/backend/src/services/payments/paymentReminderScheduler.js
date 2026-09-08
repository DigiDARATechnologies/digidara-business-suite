/**
 * Payment Reminder Agent Scheduler (Locked to Indian Standard Time - IST / Asia/Kolkata)
 *
 * Runs automatically every morning at 09:00 AM IST (Indian Standard Time, UTC+5:30)
 * and 10 seconds after server startup.
 */

import { runInvoiceCollectionAgent as runPaymentReminderAgent } from './invoiceCollectionService.js';
import { runSubscriptionReminderAgent } from '../subscriptions/subscriptionReminderService.js';
import { runStudentFeeReminderAgent } from '../students/studentFeeReminderService.js';
import { runContractStatusAgent } from '../contracts/contractStatusAgent.js';

let intervalTimer = null;
let subscriptionIntervalTimer = null;
let initialTimeout = null;
let morningTimeout = null;

// Target morning run hour: 09:00 AM IST
const TARGET_HOUR_IST = 9;
const TARGET_MINUTE_IST = 0;
const DAILY_INTERVAL_MS = 24 * 60 * 60 * 1000;
const TIMEZONE_IST = 'Asia/Kolkata';

/**
 * Calculate milliseconds remaining until next 09:00 AM IST
 */
const getMsUntilNextMorningIST = () => {
  const now = new Date();
  
  // Current date & time in IST timezone
  const istNowStr = now.toLocaleString('en-US', { timeZone: TIMEZONE_IST });
  const istNow = new Date(istNowStr);

  // Target 09:00 AM IST today
  const targetIST = new Date(istNow);
  targetIST.setHours(TARGET_HOUR_IST, TARGET_MINUTE_IST, 0, 0);

  // If 09:00 AM IST has already passed today, schedule for 09:00 AM IST tomorrow
  if (istNow.getTime() >= targetIST.getTime()) {
    targetIST.setDate(targetIST.getDate() + 1);
  }

  return targetIST.getTime() - istNow.getTime();
};

export const initPaymentReminderScheduler = () => {
  if (intervalTimer) return;

  console.log('[PaymentReminderScheduler] Initializing daily payment reminder agent job (Timezone: IST Asia/Kolkata)...');

  // 1. Initial check 10 seconds after server startup
  initialTimeout = setTimeout(async () => {
    try {
      console.log('[PaymentReminderScheduler] Running startup payment reminder check...');
      const summary = await runPaymentReminderAgent('agent');
      console.log(`[PaymentReminderScheduler] Startup payment run complete: ${summary.sentCount} sent, ${summary.failedCount} failed, ${summary.skippedCount} skipped.`);

      const subSummary = await runSubscriptionReminderAgent('agent');
      console.log(`[SubscriptionExpiryScheduler] Startup subscription check complete: ${subSummary.sentCount} sent, ${subSummary.failedCount} failed.`);
      const studentSummary = await runStudentFeeReminderAgent('agent');
      console.log(`[StudentFeeReminderScheduler] Startup student check complete: ${studentSummary.sentCount} sent, ${studentSummary.failedCount} failed.`);
      const contractSummary = await runContractStatusAgent('agent');
      console.log(`[ContractStatusAgent] Startup check complete: ${contractSummary.completedCount} expired contracts auto-completed.`);
    } catch (err) {
      console.error('[PaymentReminderScheduler] Startup run error:', err);
    }
  }, 10_000);

  if (!subscriptionIntervalTimer) {
    subscriptionIntervalTimer = setInterval(async () => {
      try {
        const subSummary = await runSubscriptionReminderAgent('agent');
        console.log(`[SubscriptionExpiryScheduler] Periodic subscription check complete: ${subSummary.sentCount} sent, ${subSummary.failedCount} failed.`);
      } catch (err) {
        console.error('[SubscriptionExpiryScheduler] Periodic subscription run error:', err);
      }
    }, 60 * 60 * 1000);
  }

  // 2. Schedule recurring run at 09:00 AM IST every morning
  const msUntilMorningIST = getMsUntilNextMorningIST();
  const nextRunISTDate = new Date(Date.now() + msUntilMorningIST);
  const nextRunISTStr = nextRunISTDate.toLocaleString('en-IN', {
    timeZone: TIMEZONE_IST,
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: true,
  });

  console.log(`[PaymentReminderScheduler] Next scheduled daily run: 09:00 AM IST on ${nextRunISTStr} (in ~${Math.round(msUntilMorningIST / 60000)} minutes).`);

  morningTimeout = setTimeout(() => {
    // First 09:00 AM IST morning run
    (async () => {
      try {
        console.log('[PaymentReminderScheduler] Executing scheduled 09:00 AM IST morning payment reminder check...');
        const summary = await runPaymentReminderAgent('agent');
        console.log(`[PaymentReminderScheduler] Morning IST payment run complete: ${summary.sentCount} sent, ${summary.failedCount} failed.`);

        const subSummary = await runSubscriptionReminderAgent('agent');
        console.log(`[SubscriptionExpiryScheduler] Morning IST subscription check complete: ${subSummary.sentCount} sent, ${subSummary.failedCount} failed.`);
        const studentSummary = await runStudentFeeReminderAgent('agent');
        console.log(`[StudentFeeReminderScheduler] Morning student check complete: ${studentSummary.sentCount} sent, ${studentSummary.failedCount} failed.`);
        const contractSummary = await runContractStatusAgent('agent');
        console.log(`[ContractStatusAgent] Morning check complete: ${contractSummary.completedCount} expired contracts auto-completed.`);
      } catch (err) {
        console.error('[PaymentReminderScheduler] Morning IST run error:', err);
      }
    })();

    // Set 24-hour interval for 09:00 AM IST every subsequent morning
    intervalTimer = setInterval(async () => {
      try {
        console.log('[PaymentReminderScheduler] Executing scheduled 09:00 AM IST morning payment reminder check...');
        const summary = await runPaymentReminderAgent('agent');
        console.log(`[PaymentReminderScheduler] Daily morning IST payment run complete: ${summary.sentCount} sent, ${summary.failedCount} failed.`);

        const subSummary = await runSubscriptionReminderAgent('agent');
        console.log(`[SubscriptionExpiryScheduler] Daily morning IST subscription check complete: ${subSummary.sentCount} sent, ${subSummary.failedCount} failed.`);
        const studentSummary = await runStudentFeeReminderAgent('agent');
        console.log(`[StudentFeeReminderScheduler] Daily student check complete: ${studentSummary.sentCount} sent, ${studentSummary.failedCount} failed.`);
        const contractSummary = await runContractStatusAgent('agent');
        console.log(`[ContractStatusAgent] Daily check complete: ${contractSummary.completedCount} expired contracts auto-completed.`);
      } catch (err) {
        console.error('[PaymentReminderScheduler] Daily morning IST run error:', err);
      }
    }, DAILY_INTERVAL_MS);
  }, msUntilMorningIST);
};

export const stopPaymentReminderScheduler = () => {
  if (initialTimeout) clearTimeout(initialTimeout);
  if (morningTimeout) clearTimeout(morningTimeout);
  if (intervalTimer) clearInterval(intervalTimer);
  if (subscriptionIntervalTimer) clearInterval(subscriptionIntervalTimer);
  initialTimeout = null;
  morningTimeout = null;
  intervalTimer = null;
  subscriptionIntervalTimer = null;
};
