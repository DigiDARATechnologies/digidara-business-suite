import { useEffect, useRef, useState } from "react";

const RAZORPAY_SUBSCRIPTION_WIDGET = "https://cdn.razorpay.com/static/widget/subscription-button.js";

export default function RazorpaySubscriptionButton({ buttonId, planName }) {
  const formRef = useRef(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const form = formRef.current;
    if (!form) return undefined;

    const existingScript = form.querySelector("script[data-subscription_button_id]");
    if (existingScript?.dataset.subscription_button_id === buttonId) return undefined;

    setFailed(false);
    form.replaceChildren();

    const script = document.createElement("script");
    script.src = RAZORPAY_SUBSCRIPTION_WIDGET;
    script.dataset.subscription_button_id = buttonId;
    script.dataset.button_theme = "brand-color";
    script.async = true;
    script.onerror = () => setFailed(true);
    form.appendChild(script);
    return undefined;
  }, [buttonId]);

  return (
    <div className="razorpay-subscription-action">
      <form ref={formRef} aria-label={`Subscribe to the ${planName} plan`} />
      {failed && <span role="alert">Payment button could not load. Please refresh and try again.</span>}
    </div>
  );
}
