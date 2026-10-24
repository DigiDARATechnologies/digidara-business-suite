let sdkPromise;
export function loadMetaSdk(appId, version) {
  if (sdkPromise) return sdkPromise;
  sdkPromise = new Promise((resolve, reject) => {
    let timeout;
    const initialize = () => { clearTimeout(timeout); window.FB.init({appId, version, autoLogAppEvents:false, xfbml:false}); resolve(); };
    if (window.FB) { initialize(); return; }
    window.fbAsyncInit = initialize;
    const script = document.createElement("script");
    script.src = "https://connect.facebook.net/en_US/sdk.js";
    script.async = true;
    timeout = setTimeout(() => reject(new Error("Meta could not load. Please try again.")), 20000);
    script.onerror = () => { clearTimeout(timeout); reject(new Error("Meta could not load. Please check your connection.")); };
    document.head.appendChild(script);
  }).catch(error => { sdkPromise = undefined; throw error; });
  return sdkPromise;
}

export function launchWhatsAppSignup(configId, signal) {
  return new Promise((resolve, reject) => {
    let code, selected, done = false;
    const cleanup = () => { clearTimeout(timeout); window.removeEventListener("message", receive); signal?.removeEventListener("abort", cancel); };
    const finish = error => {
      if (done) return;
      if (error || (code && selected)) {
        done = true; cleanup();
        if (error) reject(error); else resolve({code, ...selected});
      }
    };
    const cancel = () => finish(new Error("WhatsApp setup was cancelled. You can try again."));
    const receive = event => {
      if (!["https://www.facebook.com", "https://web.facebook.com"].includes(event.origin)) return;
      let data;
      try { data = typeof event.data === "string" ? JSON.parse(event.data) : event.data; } catch { return; }
      if (data?.type !== "WA_EMBEDDED_SIGNUP") return;
      if (["CANCEL", "ERROR"].includes(data.event)) { cancel(); return; }
      if (["FINISH", "FINISH_ONBOARDING"].includes(data.event)) {
        const {phone_number_id, waba_id} = data.data || {};
        if (!/^[0-9]{1,64}$/.test(phone_number_id || "") || !/^[0-9]{1,64}$/.test(waba_id || "")) return;
        selected = {phone_number_id:String(phone_number_id), waba_id:String(waba_id)};
        finish();
      }
    };
    const timeout = setTimeout(() => finish(new Error("WhatsApp setup timed out. Please try again.")), 180000);
    window.addEventListener("message", receive);
    signal?.addEventListener("abort", cancel, {once:true});
    if (signal?.aborted) { cancel(); return; }
    try {
      window.FB.login(response => {
        code = response?.authResponse?.code;
        if (!code) { cancel(); return; }
        finish();
      }, {config_id:configId, response_type:"code", override_default_response_type:true, extras:{sessionInfoVersion:"3"}});
    } catch { finish(new Error("Meta could not open. Please allow popups and try again.")); }
  });
}
