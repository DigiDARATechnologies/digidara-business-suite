import { useEffect, useState } from "react";

export default function Toast({ toast, duration = 3000 }) {
  const [visible, setVisible] = useState(false);

  useEffect(() => {
    if (!toast) {
      setVisible(false);
      return undefined;
    }

    setVisible(true);
    const visibleDuration = toast.type === "error" ? Math.max(duration, 6000) : duration;
    const timer = window.setTimeout(() => setVisible(false), visibleDuration);
    return () => window.clearTimeout(timer);
  }, [toast, duration]);

  if (!toast || !visible) return null;
  return <div className={`toast ${toast.type || "info"}`} role={toast.type === "error" ? "alert" : "status"} aria-live={toast.type === "error" ? "assertive" : "polite"}>{toast.message}</div>;
}
