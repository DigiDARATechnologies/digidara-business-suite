import type { NextConfig } from "next";

// The FastAPI backend the dashboard/widget calls -- included in CSP connect-src
// so fetches aren't blocked. Baked in at build time same as NEXT_PUBLIC_API_URL.
const API_ORIGIN = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");

// A per-request nonce would be the stronger script-src, but several routes
// (this app statically prerenders public pages -- x-nextjs-prerender in
// production) serve the same cached HTML to every visitor, so a random
// per-request nonce could never match what's baked into that HTML: verified
// in a real browser that Next's own hydration scripts render with no nonce
// attribute here, which would make a nonce-only policy block the app outright
// on every load. 'unsafe-inline' is a deliberate, scoped tradeoff for that
// constraint -- script-src otherwise stays a closed allowlist (no wildcard
// hosts, no 'unsafe-eval').
const CSP = [
  "default-src 'self'",
  // connect.facebook.net serves Meta's JS SDK, used by the WhatsApp/Messenger
  // Embedded Signup flow on the dashboard (see lib/whatsapp.ts, lib/messenger.ts).
  // checkout.razorpay.com serves Razorpay Checkout (Billing top-ups, see lib/billing.ts).
  "script-src 'self' 'unsafe-inline' https://connect.facebook.net https://checkout.razorpay.com",
  "style-src 'self' 'unsafe-inline'",
  // blob: lets the Conversations page show customers' pictures, which it fetches with the login token.
  // cdninstagram.com / fbcdn.net serve the reel and post thumbnails in Comment Automation's reel picker.
  "img-src 'self' data: blob: https://*.razorpay.com https://*.cdninstagram.com https://*.fbcdn.net",
  "font-src 'self' data:",
  `connect-src 'self' ${API_ORIGIN} https://graph.facebook.com https://*.facebook.com https://api.razorpay.com https://lumberjack.razorpay.com https://checkout.razorpay.com`,
  "frame-src https://api.razorpay.com https://checkout.razorpay.com",
  "base-uri 'self'",
  "form-action 'self' https://api.razorpay.com",
  "frame-ancestors 'none'",
].join("; ");

const SECURITY_HEADERS = [
  { key: "Content-Security-Policy", value: CSP },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  // Browsers ignore this over plain HTTP, so it's safe to always send.
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains; preload" },
];

const nextConfig: NextConfig = {
  output: "standalone",
  // Old long landing-page URLs now redirect (308) to the short ones, so existing
  // links, bookmarks and Meta app-review URLs keep working.
  async redirects() {
    return [
      { source: "/website-ai-chatbot", destination: "/websiteai", permanent: true },
      { source: "/whatsapp-ai-automation", destination: "/whatsappai", permanent: true },
      { source: "/instagram-ai-automation", destination: "/instagramai", permanent: true },
      { source: "/facebook-messenger-ai-automation", destination: "/facebookai", permanent: true },
    ];
  },
  async headers() {
    return [{ source: "/:path*", headers: SECURITY_HEADERS }];
  },
};

export default nextConfig;
