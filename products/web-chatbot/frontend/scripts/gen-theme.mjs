#!/usr/bin/env node
/**
 * Generates app/theme-overrides.css — run with `npm run gen:theme` whenever
 * you add new slate/white/colour utility classes to a page.
 *
 * Two jobs, both driven by scanning the source for the Tailwind classes that
 * are actually used:
 *
 *  1. DARK theme for the light-native app (dashboard, auth, forms, ui.tsx):
 *     re-maps bg-white / bg-slate-* / text-slate-* / border-slate-* and the
 *     light colour tints (bg-red-50, text-emerald-700 …) so surfaces go dark
 *     and text goes light. Applied under  [data-theme="dark"].
 *
 *  2. LIGHT theme for the dark-native pages (landing, privacy, terms,
 *     data-deletion), which mark their root with `tn-dark`: re-maps
 *     text-white / bg-white/5 / border-white/10 … so they read on a light
 *     canvas. Anything inside `.keep-dark` (product mock-ups, banners with
 *     their own dark backdrop) and any text on a gradient is left alone.
 *
 * Selectors use :where() for the theme prefix so specificity stays equal to
 * Tailwind's own, and this file loads after it, so hover/focus variants keep
 * working. Classes not covered are listed at the end so nothing is silently
 * left unthemed.
 */
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = join(ROOT, "app", "theme-overrides.css");

const HUE = {
  red: [239, 68, 68], orange: [249, 115, 22], amber: [245, 158, 11], yellow: [234, 179, 8],
  lime: [132, 204, 22], green: [34, 197, 94], emerald: [16, 185, 129], teal: [20, 184, 166],
  cyan: [6, 182, 212], sky: [14, 165, 233], blue: [59, 130, 246], indigo: [99, 102, 241],
  violet: [139, 92, 246], purple: [168, 85, 247], fuchsia: [217, 70, 239], pink: [236, 72, 153],
  rose: [244, 63, 94],
};
// Tailwind -300 / -400 / -700 / -800 for each hue (text colours).
const SHADE = {
  300: { red: "#fca5a5", orange: "#fdba74", amber: "#fcd34d", yellow: "#fde047", lime: "#bef264", green: "#86efac", emerald: "#6ee7b7", teal: "#5eead4", cyan: "#67e8f9", sky: "#7dd3fc", blue: "#93c5fd", indigo: "#a5b4fc", violet: "#c4b5fd", purple: "#d8b4fe", fuchsia: "#f0abfc", pink: "#f9a8d4", rose: "#fda4af" },
  700: { red: "#b91c1c", orange: "#c2410c", amber: "#b45309", yellow: "#a16207", lime: "#4d7c0f", green: "#15803d", emerald: "#047857", teal: "#0f766e", cyan: "#0e7490", sky: "#0369a1", blue: "#1d4ed8", indigo: "#4338ca", violet: "#6d28d9", purple: "#7e22ce", fuchsia: "#a21caf", pink: "#be185d", rose: "#be123c" },
  800: { red: "#991b1b", orange: "#9a3412", amber: "#92400e", yellow: "#854d0e", lime: "#3f6212", green: "#166534", emerald: "#065f46", teal: "#115e59", cyan: "#155e75", sky: "#075985", blue: "#1e40af", indigo: "#3730a3", violet: "#5b21b6", purple: "#6b21a8", fuchsia: "#86198f", pink: "#9d174d", rose: "#9f1239" },
};

const rgb = ([r, g, b], a) => `rgb(${r} ${g} ${b} / ${+a.toFixed(3)})`;
const WHITE = [255, 255, 255];
const INK = [15, 23, 42];
const DARK_CARD = "#10102b";

/* ── scanning ─────────────────────────────────────────────────────── */

function walk(dir, out = []) {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p, out);
    else if (/\.(tsx|ts)$/.test(name)) out.push(p);
  }
  return out;
}

const HUES = Object.keys(HUE).join("|");
const COLOR = `(?:white|black|slate-\\d{2,3}|(?:${HUES})-\\d{2,3})`;
const TOKEN = new RegExp(
  `(?<![\\w\\-\\[\\]/.:#])((?:(?:hover|focus|focus-within|group-hover|disabled|placeholder|active):)*)((bg|text|border|ring|divide|from|to|via)-(${COLOR}))(\\/\\d+)?(?![\\w\\-\\[/])`,
  "g",
);
const ARBITRARY = /(?<![\w\-\[\]/.:#])((?:(?:hover|focus):)*)((?:bg|border)-\[#[0-9a-fA-F]{3,8}\])(?![\w\-/])/g;

const VALID_ALPHA = new Set([0,5,10,15,20,25,30,35,40,45,50,55,60,65,70,75,80,85,90,95,100]);

const files = [...walk(join(ROOT, "app")), ...walk(join(ROOT, "components"))];
const darkNative = []; // contain the tn-dark marker
const lightNative = [];
for (const f of files) {
  const text = readFileSync(f, "utf8");
  (text.includes("tn-dark") ? darkNative : lightNative).push({ f, text });
}

function collect(list) {
  const set = new Map();
  for (const { text } of list) {
    for (const m of text.matchAll(TOKEN)) {
      const [, prefix, , kind, color, alpha] = m;
      // Tailwind's default opacity scale only; anything else (bg-white/3 …)
      // never produced CSS in the first place, so don't invent a style for it.
      if (alpha && !VALID_ALPHA.has(Number(alpha.slice(1)))) continue;
      const cls = `${prefix}${kind}-${color}${alpha ?? ""}`;
      set.set(cls, { prefix, kind, color, alpha: alpha ? Number(alpha.slice(1)) : null });
    }
    for (const m of text.matchAll(ARBITRARY)) {
      const cls = `${m[1]}${m[2]}`;
      set.set(cls, { prefix: m[1], arbitrary: m[2], kind: m[2].split("-")[0], alpha: null });
    }
  }
  return set;
}

/* ── selector building ────────────────────────────────────────────── */

const esc = (s) => s.replace(/([:/.[\]#%])/g, "\\$1");

function selectorsFor(cls, prefix, { divide = false } = {}) {
  const parts = prefix.split(":").filter(Boolean);
  let group = false;
  let pseudo = "";
  for (const p of parts) {
    if (p === "group-hover") group = true;
    else if (p === "hover") pseudo += ":hover";
    else if (p === "focus") pseudo += ":focus";
    else if (p === "focus-within") pseudo += ":focus-within";
    else if (p === "active") pseudo += ":active";
    else if (p === "disabled") pseudo += ":disabled";
    else if (p === "placeholder") pseudo += "::placeholder";
  }
  const self = `.${esc(cls)}`;
  const tail = divide ? " > :not([hidden]) ~ :not([hidden])" : "";
  // joiner "" targets the scope element itself (.tn-dark.bg-x), " " its descendants.
  return {
    group,
    build: (scope, joiner = " ") =>
      group ? `${scope} .group:hover ${self}${pseudo}${tail}` : `${scope}${joiner}${self}${pseudo}${tail}`,
  };
}

/* ── 1. dark theme for light-native files ─────────────────────────── */

const hueOf = (color) => {
  const m = color.match(new RegExp(`^(${HUES})-(\\d+)$`));
  return m ? { hue: m[1], shade: Number(m[2]) } : null;
};

function darkValue({ kind, color, alpha }) {
  const h = hueOf(color);
  const slate = color.startsWith("slate-") ? Number(color.slice(6)) : null;
  const a = alpha == null ? null : alpha / 100;

  if (kind === "bg") {
    if (color === "white") return a == null ? DARK_CARD : a >= 0.6 ? rgb([16, 16, 43], a) : null;
    if (slate !== null) {
      const base = { 50: 0.04, 100: 0.07, 200: 0.12, 300: 0.18 }[slate];
      return base ? rgb(WHITE, a == null ? base : Math.min(base, 0.04)) : null;
    }
    if (h) {
      const base = { 50: 0.1, 100: 0.16, 200: 0.22 }[h.shade];
      return base ? rgb(HUE[h.hue], a == null ? base : Math.min(base, 0.1)) : null;
    }
    return null;
  }
  if (kind === "text") {
    if (slate !== null) {
      return { 950: "#f8fafc", 900: "#f8fafc", 800: "#f1f5f9", 700: "#e2e8f0", 600: "#cbd5e1", 500: "#a3b1c6" }[slate] ?? null;
    }
    if (h && h.shade >= 500) return SHADE[300][h.hue];
    return null;
  }
  if (kind === "border" || kind === "ring" || kind === "divide") {
    if (slate !== null) {
      const base = { 50: 0.08, 100: 0.08, 200: 0.12, 300: 0.18 }[slate];
      return base ? rgb(WHITE, base) : null;
    }
    if (h && h.shade <= 300) return rgb(HUE[h.hue], 0.3);
    return null;
  }
  if (kind === "from" || kind === "to" || kind === "via") {
    if (color === "white") return DARK_CARD;
    if (slate !== null) return slate <= 100 ? rgb(WHITE, 0.05) : null;
    if (h && h.shade <= 200) return rgb(HUE[h.hue], 0.14);
    return null;
  }
  return null;
}

function declarations(kind, value) {
  switch (kind) {
    case "bg": return `background-color:${value}`;
    case "text": return `color:${value}`;
    case "border": case "divide": return `border-color:${value}`;
    case "ring": return `--tw-ring-color:${value}`;
    case "from": return `--tw-gradient-from:${value} var(--tw-gradient-from-position);--tw-gradient-to:rgb(0 0 0 / 0) var(--tw-gradient-to-position);--tw-gradient-stops:var(--tw-gradient-from),var(--tw-gradient-to)`;
    case "via": return `--tw-gradient-to:rgb(0 0 0 / 0) var(--tw-gradient-to-position);--tw-gradient-stops:var(--tw-gradient-from),${value} var(--tw-gradient-via-position),var(--tw-gradient-to)`;
    case "to": return `--tw-gradient-to:${value} var(--tw-gradient-to-position)`;
    default: return null;
  }
}

/* ── 2. light theme for dark-native files ─────────────────────────── */

const WHITE_ALPHA_BG = (n) => (n <= 8 ? 0.04 : n <= 15 ? 0.07 : 0.1);
const WHITE_ALPHA_LINE = (n) => (n <= 5 ? 0.08 : n <= 10 ? 0.12 : n <= 20 ? 0.16 : 0.2);

function lightValue({ kind, color, alpha, arbitrary }) {
  const h = hueOf(color ?? "");
  const slate = color?.startsWith("slate-") ? Number(color.slice(6)) : null;
  if (arbitrary) {
    if (arbitrary === "bg-[#080818]") return { kind: "bg", value: "#f8fafc" };
    if (arbitrary === "border-[#080818]") return { kind: "border", value: "#ffffff" };
    return null;
  }
  if (kind === "bg") {
    if (color === "white" && alpha != null) return rgb(INK, WHITE_ALPHA_BG(alpha));
    if (color === "black" && alpha != null) return rgb(WHITE, 0.78);
    if (h && h.shade === 950 && alpha != null) return rgb(HUE[h.hue], 0.08);
    return null;
  }
  if (kind === "border" || kind === "ring" || kind === "divide") {
    if (color === "white" && alpha != null) return rgb(INK, WHITE_ALPHA_LINE(alpha));
    return null;
  }
  if (kind === "text") {
    if (color === "white") return alpha == null ? "#0f172a" : rgb(INK, Math.min(0.9, alpha / 100 + 0.3));
    if (slate !== null) return { 200: "#1e293b", 300: "#334155", 400: "#475569", 500: "#64748b", 600: "#64748b" }[slate] ?? null;
    if (h && (h.shade === 300 || h.shade === 400)) return SHADE[800][h.hue];
    if (h && h.shade === 200) return SHADE[800][h.hue];
    return null;
  }
  return null;
}

/* ── emit ─────────────────────────────────────────────────────────── */

const DARK = ':where([data-theme="dark"])';
const LIGHT = ':where([data-theme="light"])';
const TEXT_WHITE_GUARD =
  ':not([class*="bg-gradient"]):not([class*="from-"]):not(.keep-dark *):not([class*="bg-gradient"] *)';

const css = [];
const unmappedDark = new Set();
const unmappedLight = new Set();

css.push(`/* AUTO-GENERATED by scripts/gen-theme.mjs — do not edit. Run: npm run gen:theme */`);
css.push(`/* ── Dark theme for the light-native app ─────────────────────────── */`);
const darkSet = collect(lightNative);
for (const [cls, info] of [...darkSet].sort(([a], [b]) => a.localeCompare(b))) {
  if (info.arbitrary) continue;
  const value = darkValue(info);
  if (!value) { unmappedDark.add(cls); continue; }
  const { build } = selectorsFor(cls, info.prefix, { divide: info.kind === "divide" });
  css.push(`${build(DARK)}{${declarations(info.kind, value)}}`);
}

css.push(`/* ── Light theme: legibility floor for muted text on light surfaces ─ */`);
// text-slate-400 (#94a3b8) is only ~2.5:1 on white. Darken it (and the other
// grey/colour captions) in the light theme, except inside always-dark panels.
const LIGHT_FIX = {
  "text-slate-400": "#5b6b81",
  "text-slate-500": "#4b5a70",
};
for (const hue of ["emerald", "green", "amber", "sky", "blue", "red", "rose", "indigo", "violet", "purple", "pink", "orange", "teal", "cyan"]) {
  LIGHT_FIX[`text-${hue}-500`] = SHADE[700][hue];
  LIGHT_FIX[`text-${hue}-600`] = SHADE[700][hue];
}
for (const [cls, value] of Object.entries(LIGHT_FIX)) {
  if (!darkSet.has(cls)) continue;
  for (const pre of ["", "hover:", "group-hover:"]) {
    const name = pre + cls;
    if (pre && !darkSet.has(name)) continue;
    const { build } = selectorsFor(name, pre);
    css.push(`${build(LIGHT)}:not(.keep-dark *){color:${value}}`);
  }
}

css.push(`/* ── Light theme for the dark-native pages (.tn-dark) ───────────── */`);
const lightSet = collect(darkNative);
for (const [cls, info] of [...lightSet].sort(([a], [b]) => a.localeCompare(b))) {
  const res = lightValue(info);
  if (!res) { unmappedLight.add(cls); continue; }
  const kind = typeof res === "object" ? res.kind : info.kind;
  const value = typeof res === "object" ? res.value : res;
  const { build } = selectorsFor(cls, info.prefix);
  const guard = info.kind === "text" && info.color === "white" && info.alpha == null ? TEXT_WHITE_GUARD : ":not(.keep-dark *)";
  const decl = declarations(kind, value);
  // The page root carries `tn-dark` itself; everything else sits below it.
  css.push(`${build(`${LIGHT} .tn-dark`)}${guard}{${decl}}`);
  if (!selectorsFor(cls, info.prefix).group) css.push(`${build(`${LIGHT} .tn-dark`, "")}${guard}{${decl}}`);
}

// Gradient text (bg-clip-text) is built from the pale -400 stops, which wash
// out on a light canvas; use the deep -700 stops there.
for (const [cls, info] of lightSet) {
  const h = hueOf(info.color ?? "");
  if (!["from", "via", "to"].includes(info.kind) || !h || h.shade !== 400) continue;
  const { build } = selectorsFor(cls, info.prefix);
  const sel = build(`${LIGHT} .tn-dark`).replace(`.${esc(cls)}`, `.bg-clip-text.${esc(cls)}`);
  css.push(`${sel}{${declarations(info.kind, SHADE[700][h.hue])}}`);
}

writeFileSync(OUT, css.join("\n") + "\n");
console.log(`wrote ${OUT}`);
console.log(`  dark overrides:  ${darkSet.size - unmappedDark.size} classes`);
console.log(`  light overrides: ${lightSet.size - unmappedLight.size} classes`);
if (unmappedDark.size) console.log(`\nleft as-is in DARK (already fine on dark, or accents):\n  ${[...unmappedDark].sort().join(" ")}`);
if (unmappedLight.size) console.log(`\nleft as-is in LIGHT (native dark panels/accents):\n  ${[...unmappedLight].sort().join(" ")}`);
