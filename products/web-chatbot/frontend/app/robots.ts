import type { MetadataRoute } from "next";
import { SITE_URL } from "../lib/seo";

// Search engines and AI assistants may read the public marketing pages; the signed-in app stays private.
const PRIVATE = ["/dashboard", "/admin", "/api/", "/login", "/signup", "/forgot-password", "/reset-password", "/auth/"];
const BOTS = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-User", "Claude-SearchBot", "anthropic-ai", "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "Bingbot", "Googlebot", "Amazonbot", "cohere-ai", "Meta-ExternalAgent", "DuckAssistBot"];

export default function robots(): MetadataRoute.Robots {
  return {
    rules: [{ userAgent: "*", allow: "/", disallow: PRIVATE }, ...BOTS.map((userAgent) => ({ userAgent, allow: "/", disallow: PRIVATE }))],
    sitemap: `${SITE_URL}/sitemap.xml`,
    host: SITE_URL,
  };
}
