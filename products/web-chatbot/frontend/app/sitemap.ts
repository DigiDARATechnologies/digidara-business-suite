import type { MetadataRoute } from "next";
import { FEATURES, USE_CASES } from "../lib/content";
import { SITE_URL } from "../lib/seo";

// Public marketing pages only. Dashboard, admin and auth pages are intentionally left out.
const PAGES: [string, number, MetadataRoute.Sitemap[number]["changeFrequency"]][] = [
  ["/", 1.0, "weekly"],
  ["/websiteai", 0.9, "monthly"],
  ["/whatsappai", 0.9, "monthly"],
  ["/instagramai", 0.9, "monthly"],
  ["/facebookai", 0.9, "monthly"],
  ["/pricing", 0.9, "weekly"],
  ["/features", 0.8, "monthly"],
  ["/use-cases", 0.8, "monthly"],
  ["/faq", 0.7, "monthly"],
  ["/platform/channels", 0.6, "monthly"],
  ["/platform/dashboard", 0.6, "monthly"],
  ["/platform/how-it-works", 0.6, "monthly"],
  ["/platform/security", 0.5, "monthly"],
  ["/help", 0.5, "monthly"],
  ["/contact", 0.5, "monthly"],
  ["/privacy", 0.2, "yearly"],
  ["/terms", 0.2, "yearly"],
  ["/refund", 0.2, "yearly"],
  ["/cookies", 0.2, "yearly"],
  ["/data-deletion", 0.2, "yearly"],
];

export default function sitemap(): MetadataRoute.Sitemap {
  const lastModified = new Date();
  const dynamic: [string, number][] = [
    ...FEATURES.map((f): [string, number] => [`/features/${f.id}`, 0.6]),
    ...USE_CASES.map((u): [string, number] => [`/use-cases/${u.id}`, 0.6]),
  ];
  return [
    ...PAGES.map(([path, priority, changeFrequency]) => ({ url: SITE_URL + path, lastModified, changeFrequency, priority })),
    ...dynamic.map(([path, priority]) => ({ url: SITE_URL + path, lastModified, changeFrequency: "monthly" as const, priority })),
  ];
}
