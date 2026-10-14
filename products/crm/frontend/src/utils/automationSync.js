export async function pollAutomationSync(initial, fetchStatus, onProgress, {
  signal, wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms)), maxErrors = 5,
} = {}) {
  let data = initial;
  let errors = 0;
  while (data.status === "queued" || data.status === "running") {
    if (signal?.aborted) return null;
    onProgress(data, errors > 0);
    await wait(1500);
    if (signal?.aborted) return null;
    try {
      data = await fetchStatus();
      errors = 0;
    } catch (error) {
      if (signal?.aborted) return null;
      const status = error?.response?.status;
      if ((status && status < 500 && status !== 429) || ++errors >= maxErrors) throw error;
    }
  }
  return data;
}
