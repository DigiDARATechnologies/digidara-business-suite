import "./SubscriptionButtonCheckout.css";
import { useState } from "react";
import toast from "react-hot-toast";
import { api, getErrorMessage } from "../api/client";
import { Button } from "./ui/Button";

export function SubscriptionButtonCheckout({product, disabled = false}: {product: string; disabled?: boolean}) {
  const [checkout, setCheckout] = useState<{button_id:string; checkout_reference:string} | null>(null);
  const [loading, setLoading] = useState(false);
  async function open() {
    setLoading(true);
    try {
      const {data} = await api.post<{button_id:string; checkout_reference:string}>("/billing/subscription-button", {product});
      if (!/^pl_[a-zA-Z0-9]+$/.test(data.button_id) || !/^[a-zA-Z0-9_-]+$/.test(data.checkout_reference)) throw new Error("Invalid checkout response");
      setCheckout(data);
    } catch (error) {toast.error(getErrorMessage(error));}
    finally {setLoading(false);}
  }
  return <>
    <Button onClick={open} disabled={disabled || loading}>{loading ? "Opening checkout..." : product === "phone_number" ? "Add a number" : "Subscribe"}</Button>
    {checkout && <ButtonCheckoutDialog checkout={checkout} onClose={()=>{setCheckout(null); window.location.reload();}} />}
  </>;
}

export type ButtonCheckout = {button_id:string; checkout_reference:string};

/** Razorpay Subscription Button in a sandboxed frame. The button's own form
 * collects the optional GSTIN (13 Nov 2026), returned in the payment notes. */
export function ButtonCheckoutDialog({checkout, onClose}: {checkout: ButtonCheckout; onClose: () => void}) {
  return <>
    {<dialog ref={node=>{if(node && !node.open)node.showModal();}} onCancel={onClose} aria-label="Razorpay payment choices" className="subscription-checkout-dialog">
      <div className="subscription-checkout-body">
        <div className="subscription-checkout-header"><strong>Choose your payment option</strong>
          <Button variant="secondary" onClick={onClose}>Close</Button></div>
        <iframe title="Razorpay Subscription and OneTime checkout" className="subscription-checkout-frame"
          srcDoc={`<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>body{margin:0}.razorpay-subscription-button{min-width:0!important;max-width:100%!important}</style></head><body><form><input type="hidden" name="voice_checkout_reference" value="${checkout.checkout_reference}"><script src="https://cdn.razorpay.com/static/widget/subscription-button.js" data-subscription_button_id="${checkout.button_id}" data-button_theme="brand-color" async></script></form></body></html>`} />
        <p className="subscription-checkout-note">Access updates after a verified payment. Close this window to refresh billing. Recurring payments require your authorisation.</p>
      </div>
    </dialog>}
  </>;
}
