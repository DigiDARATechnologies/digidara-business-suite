import { useEffect, useRef } from "react";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential: string }) => void;
          }) => void;
          renderButton: (
            parent: HTMLElement,
            options: {
              type?: "standard" | "icon";
              theme?: "outline" | "filled_blue" | "filled_black";
              size?: "small" | "medium" | "large";
              text?: "signin_with" | "signup_with" | "continue_with";
              shape?: "rectangular" | "pill" | "circle" | "square";
              width?: number;
            }
          ) => void;
        };
      };
    };
  }
}

interface GoogleSignInButtonProps {
  onCredential: (credential: string) => void;
  text?: "signin_with" | "signup_with" | "continue_with";
  dark?: boolean;
}

export function GoogleSignInButton({ onCredential, text = "signin_with", dark = false }: GoogleSignInButtonProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined;
    if (!clientId || !containerRef.current) return;

    let cancelled = false;
    let attempts = 0;
    let lastWidth = 0;
    let retryTimer: number | undefined;

    function render() {
      if (cancelled || !containerRef.current) return;
      if (!window.google?.accounts?.id) {
        // The GSI script loads async; retry briefly until it's ready.
        if (attempts++ < 40) retryTimer = window.setTimeout(render, 100);
        return;
      }
      const width = Math.min(320, Math.floor(containerRef.current.clientWidth));
      if (width < 200 || width === lastWidth) return;
      lastWidth = width;
      window.google.accounts.id.initialize({
        client_id: clientId as string,
        callback: (response) => onCredential(response.credential),
      });
      containerRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(containerRef.current, {
        theme: dark ? "filled_black" : "outline",
        size: "large",
        text,
        shape: "rectangular",
        width,
      });
    }

    const observer = new ResizeObserver(render);
    observer.observe(containerRef.current);
    render();
    return () => {
      cancelled = true;
      observer.disconnect();
      window.clearTimeout(retryTimer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dark, text]);

  const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined;
  if (!clientId) return null;

  return <div ref={containerRef} className="google-signin-button" />;
}

