import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";

const uiRoot = path.resolve(path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "..");
const htmlPath = path.join(uiRoot, "index.html");
const cssPath = path.join(uiRoot, "css", "style.css");
const jsFiles = ["api.js", "charts.js", "trackpad.js", "gamepad.js", "app.js"].map((f) => path.join(uiRoot, "js", f));

assert.ok(fs.existsSync(htmlPath), "index.html missing");
assert.ok(fs.existsSync(cssPath), "style.css missing");

const html = fs.readFileSync(htmlPath, "utf8");
const requiredViews = ["home", "monitor", "remote", "gamepad", "clock", "processes", "network", "analytics", "media", "files", "system", "settings"];
for (const view of requiredViews) {
  assert.ok(html.includes(`data-view="${view}"`), `Missing screen data-view="${view}"`);
}

for (const jsPath of jsFiles) {
  const code = fs.readFileSync(jsPath, "utf8");
  // Verify ES syntax compiles cleanly without syntax errors
  new vm.Script(code, { filename: jsPath });
  // Ensure Android 8.1 WebView/Chrome compatibility (no optional chaining or nullish coalescing)
  assert.equal(/\?\./.test(code), false, `Found ES2020 optional chaining (?.) in ${jsPath}`);
  assert.equal(/\?\?/.test(code), false, `Found ES2020 nullish coalescing (??) in ${jsPath}`);
}

console.log(`UI smoke tests passed: ${requiredViews.length} screens present, ${jsFiles.length} JS scripts valid and Android 8.1-safe.`);
