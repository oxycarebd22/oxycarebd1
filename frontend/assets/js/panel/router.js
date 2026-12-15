/* Hash router driven by routes.json (single source of truth, also used
   by the link audit). Views load lazily with dynamic import(). */
import routes from "./routes.json" with { type: "json" };
import { store } from "./store.js";

const VIEW_LOADERS = {
  overview: () => import("./views/overview.js"),
  sites: () => import("./views/sites.js"),
  editor: () => import("./views/editor.js"),
  products: () => import("./views/products.js"),
  shopOrders: () => import("./views/shop_orders.js"),
  siteMessages: () => import("./views/site_messages.js"),
  posts: () => import("./views/posts.js"),
  media: () => import("./views/media.js"),
  billing: () => import("./views/billing.js"),
  invoiceDetail: () => import("./views/billing.js"),
  support: () => import("./views/support.js"),
  notifications: () => import("./views/notifications.js"),
  settings: () => import("./views/settings.js"),
  developer: () => import("./views/developer.js"),
  security: () => import("./views/security.js"),
  staff: () => import("./views/staff.js"),
  adminOverview: () => import("./views/admin.js"),
  adminUsers: () => import("./views/admin.js"),
  adminPlans: () => import("./views/admin.js"),
  adminPayments: () => import("./views/admin.js"),
  adminAudit: () => import("./views/admin.js"),
  adminMessages: () => import("./views/admin.js"),
  adminSystem: () => import("./views/admin.js"),
};

export { routes };

function matchRoute(hash) {
  const clean = (hash || "#/overview").split("?")[0];
  for (const route of routes) {
    const pattern = route.path.split("/").filter(Boolean);
    const parts = clean.replace(/^#\//, "").split("/").filter((x) => x !== "");
    const base = route.path.replace(/^#\//, "");
    const pat = base.split("/").filter(Boolean);
    if (pat.length !== parts.length) continue;
    const params = {};
    let ok = true;
    pat.forEach((seg, i) => {
      if (seg.startsWith(":")) params[seg.slice(1)] = decodeURIComponent(parts[i]);
      else if (seg !== parts[i]) ok = false;
    });
    if (ok) return { route, params };
  }
  return null;
}

export function navigate(path) {
  if (location.hash === path) render();
  else location.hash = path;
}

export async function render() {
  const root = document.getElementById("view-root");
  if (!root) return;
  const matched = matchRoute(location.hash);
  if (!matched) { navigate(store.isAdmin() ? "#/admin" : "#/overview"); return; }
  const { route, params } = matched;
  // Limited-scope (2FA enrol) sessions and forced password change are
  // confined to the Security view at the UI level (API enforces too).
  if (store.me && store.me.must_change_password && route.view !== "security") {
    navigate("#/security");
    return;
  }
  if (store.limited && route.view !== "security") {
    navigate("#/security");
    return;
  }
  const role = store.me ? store.me.role : null;
  if (role && !route.roles.includes(role)) {
    navigate(store.isAdmin() ? "#/admin" : "#/overview");
    return;
  }
  document.querySelectorAll("[data-route]").forEach((el) => {
    el.classList.toggle("active", el.getAttribute("data-route") === route.path || location.hash.startsWith(el.getAttribute("data-route")));
  });
  const titleEl = document.getElementById("view-title");
  if (titleEl) titleEl.textContent = window.t(route.title);
  root.replaceChildren(window.UI.h("div", { class: "muted", text: window.t("common.loading") }));
  try {
    const loader = VIEW_LOADERS[route.view];
    if (!loader) throw new Error("Unknown view: " + route.view);
    const mod = await loader();
    const fn = mod[route.view] || mod.default;
    root.replaceChildren();
    await fn(root, params);
    const mainH = document.getElementById("view-heading");
    if (mainH && mainH.focus) mainH.focus();
  } catch (e) {
    root.replaceChildren(window.UI.h("div", { class: "alert alert-error", role: "alert", text: e.message || String(e) }));
  }
}

export function startRouter() {
  window.addEventListener("hashchange", render);
  if (!location.hash || location.hash === "#" || location.hash === "#signup") {
    location.hash = store.isAdmin() ? "#/admin" : "#/overview";
  }
  render();
}
