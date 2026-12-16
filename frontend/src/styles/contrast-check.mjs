import fs from "node:fs";
import path from "node:path";

const tokensPath = path.resolve(import.meta.dirname, "tokens.css");
const css = fs.readFileSync(tokensPath, "utf8");

function extractVars(blockRegex) {
  const match = css.match(blockRegex);
  if (!match) return {};
  const vars = {};
  for (const line of match[1].split("\n")) {
    const m = line.match(/--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6});/);
    if (m) vars[m[1]] = m[2];
  }
  return vars;
}

function luminance(hex) {
  const rgb = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const lin = rgb.map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}

function contrastRatio(hex1, hex2) {
  const l1 = luminance(hex1);
  const l2 = luminance(hex2);
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

const light = extractVars(/:root\s*\{([\s\S]*?)\n\}/);
const dark = extractVars(/\[data-theme="dark"\]\s*\{([\s\S]*?)\n\}/);

const pairs = [
  ["text on surface", "text", "surface", 4.5],
  ["text on bg", "text", "bg", 4.5],
  ["text-muted on surface", "text-muted", "surface", 4.5],
  ["text-muted on surface-subtle", "text-muted", "surface-subtle", 4.5],
  ["on-primary on primary", "on-primary", "primary", 4.5],
  ["primary-text on surface", "primary-text", "surface", 4.5],
  ["primary-text on primary-soft", "primary-text", "primary-soft", 4.5],
  ["success-text on success-bg", "success-text", "success-bg", 4.5],
  ["warning-text on warning-bg", "warning-text", "warning-bg", 4.5],
  ["danger-text on danger-bg", "danger-text", "danger-bg", 4.5],
  ["on-danger on danger", "on-danger", "danger", 4.5],
  ["info-text on info-bg", "info-text", "info-bg", 4.5],
  ["border on surface (UI 3:1)", "border", "surface", 3.0],
];

let failed = false;
for (const [themeName, vars] of [["light", light], ["dark", dark]]) {
  console.log(`\nTheme: ${themeName}`);
  for (const [label, fg, bg, minRatio] of pairs) {
    const ratio = contrastRatio(vars[fg], vars[bg]);
    const ok = ratio >= minRatio;
    if (!ok) failed = true;
    console.log(`  ${ok ? "PASS" : "FAIL"} ${label}: ${ratio.toFixed(2)}:1 (min ${minRatio}:1)`);
  }
}

if (failed) {
  process.exit(1);
}
