/* Panel app shell (Wave 4.2): auth screen, sidebar shell, command palette,
   keyboard shortcuts, announcement banner, notification bell polling. */
import { store } from "./store.js";
import { api, refreshOnce, translateError } from "./api.js";
import { h, button, openModal, toast, promptModal } from "./components.js";
import { routes, startRouter, navigate, render } from "./router.js";

const $ = (id) => document.getElementById(id);
const t = (k, v) => window.t(k, v);

function wantRegister() {
  return location.hash.includes("signup") || new URLSearchParams(location.search).get("mode") === "register";
}

function showAuth(mode) {
  $("panel-shell").hidden = true;
  $("auth-screen").hidden = false;
  $("login-card").hidden = mode !== "login";
  $("signup").hidden = mode !== "register";
  $("forgot-card").hidden = mode !== "forgot";
  const target = mode === "register" ? $("reg-name") : $("login-email");
  if (target) target.focus();
}

function showPanel() {
  $("auth-screen").hidden = true;
  $("panel-shell").hidden = false;
  const role = store.me ? store.me.role : "user";
  const staffGroup = $("staff-group");
  const adminGroup = $("admin-group");
  if (staffGroup) staffGroup.hidden = !["employee", "regional_manager", "admin", "super_admin"].includes(role);
  if (adminGroup) adminGroup.hidden = !["regional_manager", "admin", "super_admin"].includes(role);
  const chip = $("me-chip");
  if (chip && store.me) chip.textContent = store.me.name || store.me.email || "";
  const banner = $("password-banner");
  if (banner) banner.hidden = !(store.me && store.me.must_change_password);
  loadAnnouncements();
  pollBell();
}

async function loadMe() {
  store.me = await api.get("/api/auth/me");
  store.limited = false;
  return store.me;
}

async function completeLoginResponse(r) {
  if (r && r.mfa_token) {
    const code = await promptModal(t("security.mfa_required"), t("security.enter_code"));
    if (code == null || !code.trim()) throw new Error(t("errors.generic"));
    const r2 = await api.post("/api/auth/mfa", { code: code.trim(), mfa_token: r.mfa_token });
    store.setToken(r2.token);
    return r2;
  }
  if (r && r.mfa_enroll_required) {
    store.setToken(r.token);
    store.limited = true;
    store.me = r.user || null;
    showPanel();
    location.hash = "#/security";
    render();
    return r;
  }
  store.setToken(r.token);
  return r;
}

function bindAuth() {
  if (window.OXY_STATIC_PREVIEW) {
    ["login-form", "register-form", "forgot-form"].forEach((id) => {
      const form = $(id);
      if (form) Array.from(form.elements).forEach((control) => { control.disabled = true; });
    });
    return;
  }
  $("show-register").addEventListener("click", () => showAuth("register"));
  $("show-login").addEventListener("click", () => showAuth("login"));
  const forgotBtn = $("show-forgot");
  if (forgotBtn) forgotBtn.addEventListener("click", () => showAuth("forgot"));
  const forgotBack = $("forgot-back");
  if (forgotBack) forgotBack.addEventListener("click", () => showAuth("login"));

  $("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = $("login-error"); errEl.hidden = true;
    const btn = $("login-btn"); window.UI.setLoading(btn, true);
    try {
      const r = await api.post("/api/auth/login", { email: $("login-email").value.trim(), password: $("login-password").value });
      await completeLoginResponse(r);
      if (!store.limited) {
        await loadMe();
        showPanel();
        startRouter();
      }
    } catch (err) { errEl.hidden = false; errEl.textContent = err.message; }
    finally { window.UI.setLoading(btn, false); }
  });

  $("register-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = $("register-error"); errEl.hidden = true;
    const pw = $("reg-password").value;
    if (pw.length < 8) {
      $("reg-password-error").classList.add("show");
      $("reg-password").setAttribute("aria-invalid", "true");
      return;
    }
    $("reg-password-error").classList.remove("show");
    $("reg-password").removeAttribute("aria-invalid");
    const btn = $("register-btn"); window.UI.setLoading(btn, true);
    try {
      const r = await api.post("/api/auth/register", { name: $("reg-name").value.trim(), email: $("reg-email").value.trim(), password: pw });
      store.setToken(r.token);
      await loadMe();
      showPanel();
      startRouter();
    } catch (err) { errEl.hidden = false; errEl.textContent = err.message; }
    finally { window.UI.setLoading(btn, false); }
  });

  const forgotForm = $("forgot-form");
  if (forgotForm) {
    forgotForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = $("forgot-error"); errEl.hidden = true;
      try {
        const r = await api.post("/api/auth/forgot-password", { email: $("forgot-email").value.trim() });
        errEl.classList.remove("alert-error");
        errEl.classList.add("alert-success");
        errEl.hidden = false;
        errEl.textContent = r.detail || t("errors.generic");
      } catch (err) { errEl.hidden = false; errEl.textContent = err.message; }
    });
  }
}

async function handleTokenLinks() {
  const hash = location.hash || "";
  const m = /#(?:verify-email|reset-password)\?token=([A-Za-z0-9_\-]+)/.exec(hash);
  if (!m) return false;
  const token = m[1];
  try {
    if (hash.startsWith("#verify-email")) {
      await api.post("/api/auth/verify-email", { token });
      toast(t("security.verified"), "success");
    } else {
      const pw = await promptModal(t("security.new_password"), t("security.new_password"), { type: "password" });
      if (pw) {
        await api.post("/api/auth/reset-password", { token, password: pw });
        toast(t("security.password_changed"), "success");
      }
    }
  } catch (e) { toast(e.message, "error"); }
  history.replaceState(null, "", location.pathname + location.search);
  return true;
}

async function loadAnnouncements() {
  try {
    const active = await api.get("/api/announcements/active");
    const banner = $("announcement-banner");
    if (banner && active && active.length) {
      banner.hidden = false;
      banner.replaceChildren(h("span", { text: active[0].text }),
        button(t("common.close") || "×", { size: "sm", kind: "ghost", onClick: () => { banner.hidden = true; } }));
    }
  } catch (e) { /* banner is best-effort */ }
}

let bellTimer = null;
async function pollBell() {
  if (window.OXY_STATIC_PREVIEW) return;
  async function once() {
    if (document.hidden) return; // pause polling when tab is hidden (Wave 4.10)
    try {
      const r = await fetch(location.origin + "/api/notifications/unread-count", {
        credentials: "same-origin",
        headers: store.tokenValue() ? { Authorization: "Bearer " + store.tokenValue() } : {},
        cache: "no-cache",
      });
      if (!r.ok) return;
      const d = await r.json();
      const badgeEl = $("bell-count");
      if (badgeEl) {
        badgeEl.textContent = String(d.count || 0);
        badgeEl.hidden = !d.count;
      }
    } catch (e) { /* ignore */ }
  }
  await once();
  if (bellTimer) clearInterval(bellTimer);
  bellTimer = setInterval(once, 60000);
}

/* ---------- command palette + shortcuts ---------- */
function openPalette() {
  const input = h("input", { class: "input", id: "palette-input", placeholder: t("settings.search_placeholder"), "aria-label": t("settings.command_palette") });
  const results = h("div", { class: "palette-results" });
  const body = h("div", null, input, results);
  const p = openModal({ title: t("settings.command_palette"), body, actions: [{ label: t("common.close") || "Close", value: false }] });
  let items = [];
  async function refresh() {
    const q = input.value.trim().toLowerCase();
    items = [];
    routes.forEach((r) => {
      if (store.me && !r.roles.includes(store.me.role)) return;
      const label = t(r.title);
      if (!q || label.toLowerCase().includes(q)) items.push({ label, fn: () => navigate(r.path) });
    });
    items.push({ label: t("panel.create_site"), fn: () => { navigate("#/sites"); setTimeout(() => { const el = $("cs-name"); if (el) el.focus(); }, 300); } });
    if (q) {
      try {
        const sites = await api.get("/api/sites");
        (sites || []).filter((s) => s.name.toLowerCase().includes(q) || s.subdomain.includes(q))
          .slice(0, 5).forEach((s) => items.push({ label: s.name + " (" + s.subdomain + ")", fn: () => navigate(`#/sites/${s.id}/editor`) }));
      } catch (e) { /* ignore */ }
      if (store.isAdmin()) {
        try {
          const users = await api.get("/api/admin/users?q=" + encodeURIComponent(q));
          const list = Array.isArray(users) ? users : users.items || [];
          list.slice(0, 5).forEach((u) => items.push({ label: u.email + " — " + u.role, fn: () => navigate("#/admin/users") }));
        } catch (e) { /* ignore */ }
      }
    }
    results.replaceChildren();
    items.slice(0, 12).forEach((it, i) => {
      const b = button(it.label, { kind: "ghost", size: "sm", onClick: () => { p.close(true); it.fn(); } });
      b.className = "btn btn-ghost btn-sm btn-block palette-item";
      if (i === 0) b.classList.add("palette-active");
      results.appendChild(b);
    });
  }
  let deb = null;
  input.addEventListener("input", () => { clearTimeout(deb); deb = setTimeout(refresh, 200); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      const first = results.querySelector(".palette-item");
      if (first) first.click();
    }
  });
  refresh();
  setTimeout(() => input.focus(), 50);
}

function shortcutHelp() {
  const body = h("div", null,
    h("p", null, h("strong", { text: "Ctrl/Cmd+K" }), document.createTextNode(" — " + t("settings.command_palette"))),
    h("p", null, h("strong", { text: "g then o / s / b / t" }), document.createTextNode(" — overview / sites / billing / tickets")),
    h("p", null, h("strong", { text: "?" }), document.createTextNode(" — " + t("settings.shortcuts"))));
  openModal({ title: t("settings.shortcuts"), body, actions: [{ label: t("common.close") || "Close", value: false }] });
}

function bindShortcuts() {
  let gPending = false;
  document.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = ["INPUT", "TEXTAREA", "SELECT"].includes(tag);
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openPalette(); return; }
    if (typing) return;
    if (e.key === "?" && !$("panel-shell").hidden) { shortcutHelp(); return; }
    if (e.key.toLowerCase() === "g") { gPending = true; setTimeout(() => { gPending = false; }, 800); return; }
    if (gPending) {
      gPending = false;
      const map = { o: "#/overview", s: "#/sites", b: "#/billing", t: "#/support" };
      if (map[e.key.toLowerCase()]) { e.preventDefault(); navigate(map[e.key.toLowerCase()]); }
    }
  });
}

function bindShell() {
  document.querySelectorAll("[data-route]").forEach((el) => {
    el.addEventListener("click", () => navigate(el.getAttribute("data-route")));
  });
  const logout = $("logout-btn");
  if (logout) logout.addEventListener("click", async () => {
    try { await api.post("/api/auth/logout", {}); } catch (e) { /* clear anyway */ }
    store.setToken("");
    store.me = null;
    location.hash = "#/overview";
    showAuth("login");
  });
  const themeBtn = $("theme-toggle");
  if (themeBtn) themeBtn.addEventListener("click", () => { store.toggleTheme(); });
  const densityBtn = $("density-toggle");
  if (densityBtn) densityBtn.addEventListener("click", () => { store.toggleDensity(); });
  const paletteBtn = $("palette-open");
  if (paletteBtn) paletteBtn.addEventListener("click", openPalette);
  const bellBtn = $("bell-btn");
  if (bellBtn) bellBtn.addEventListener("click", () => navigate("#/notifications"));
  const menuBtn = $("menu-btn");
  if (menuBtn) menuBtn.addEventListener("click", () => document.body.classList.toggle("nav-open"));
}

/* ---------- boot ---------- */
(async function boot() {
  store.applyPrefs();
  bindAuth();
  bindShell();
  bindShortcuts();
  window.I18N.apply(document);
  const hadTokenLink = await handleTokenLinks();
  if (hadTokenLink) { showAuth("login"); return; }
  const ok = await refreshOnce();
  if (ok) {
    try {
      await loadMe();
      showPanel();
      // M7: accepting a site invite (?invite=<token>&site=<id>) right after login.
      const qp = new URLSearchParams(location.search);
      const inviteToken = qp.get("invite");
      const inviteSite = qp.get("site");
      if (inviteToken && inviteSite) {
        try {
          await api.post(`/api/sites/${inviteSite}/members/accept`, { token: inviteToken });
          toast(t("members.accepted"), "success");
        } catch (e) { toast(e.message, "error"); }
        history.replaceState(null, "", location.pathname + location.hash);
        location.hash = `#/sites/${inviteSite}/editor`;
      }
      window.addEventListener("hashchange", () => { /* router handles */ });
      startRouter();
      return;
    } catch (e) {
      store.setToken("");
    }
  }
  showAuth(wantRegister() ? "register" : "login");
  if (wantRegister()) {
    const target = $("signup");
    if (target) target.scrollIntoView();
    const first = $("reg-name");
    if (first) first.focus();
  }
})();
