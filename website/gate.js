"use strict";
/* Disclaimer gate and display theme, carried over from the v7 site (app.js). */

/* ================= Gate logic ================= */
const AGREEMENT_KEY = "outflowExplorerAgreement.v1";
function gateState(storage) {
  try { return storage.getItem(AGREEMENT_KEY) === "agreed" ? "agreed" : "pending"; }
  catch (e) { return "pending"; }
}
function recordAgreement(storage) {
  try { storage.setItem(AGREEMENT_KEY, "agreed"); } catch (e) { /* session-only by design */ }
}

/* ================= Theme (dark mode) ================= */
/* A local display preference only: kept on this device, never sent
   anywhere. Defaults to light; the toggle is manual and does not
   follow the operating-system preference. */
const THEME_KEY = "outflowExplorerTheme";
function storedTheme(storage) {
  try { return storage.getItem(THEME_KEY) === "dark" ? "dark" : "light"; }
  catch (e) { return "light"; }
}
function nextTheme(current) { return current === "dark" ? "light" : "dark"; }
function recordTheme(storage, theme) {
  try { storage.setItem(THEME_KEY, theme); } catch (e) { /* display still switches for this page view */ }
}
/* Reading the storage property itself fails when a browser blocks site data.
   The gate and the toggle then work for the current page view only. */
function browserStorage(name) {
  try { return window[name]; } catch (e) { return null; }
}
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  const btn = document.getElementById("themeToggle");
  if (btn) {
    btn.textContent = theme === "dark" ? "Light mode" : "Dark mode";
    btn.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
  }
}
function initTheme() {
  const storage = browserStorage("localStorage");
  let theme = storedTheme(storage);
  applyTheme(theme);
  const btn = document.getElementById("themeToggle");
  if (btn) {
    btn.addEventListener("click", () => {
      theme = nextTheme(theme);
      recordTheme(storage, theme);
      applyTheme(theme);
    });
  }
}

/* ================= Browser wiring ================= */
function initGate() {
  const gate = document.getElementById("gate");
  const declined = document.getElementById("declined");
  const tool = document.getElementById("tool");
  const storage = browserStorage("sessionStorage");
  function show(el) {
    [gate, declined, tool].forEach(x => { x.hidden = x !== el; });
    window.scrollTo(0, 0);
  }
  if (gateState(storage) === "agreed") show(tool); else show(gate);
  document.getElementById("agreeBtn").addEventListener("click", () => {
    recordAgreement(storage);
    show(tool);
  });
  document.getElementById("declineBtn").addEventListener("click", () => show(declined));
  document.getElementById("reconsiderBtn").addEventListener("click", () => show(gate));
  document.getElementById("reviewBtn").addEventListener("click", () => show(gate));
}
function initPage() { initTheme(); initGate(); }
if (typeof document !== "undefined") {
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", initPage);
  else initPage();
}
if (typeof module !== "undefined" && module.exports) {
  module.exports = { AGREEMENT_KEY, THEME_KEY, gateState, recordAgreement, storedTheme, nextTheme, recordTheme };
}
