import { api, download } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, badge, kpiCard, createDataTable, openModal, promptModal, confirmDialog, toast, emptyState } from "../components.js";
import { lineChart, barChart } from "../charts.js";
import { navigate } from "../router.js";

function errHost(root) {
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  root.appendChild(errBox);
  return (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
}

function controlPanel() {
  const roleCard = (titleKey, scopeKey, statusKey, kind, route) => {
    const card = h("button", { type: "button", class: "rbac-role rbac-role-" + kind },
      h("div", { class: "rbac-role-heading" },
        h("strong", { text: t(titleKey) }),
        h("span", { class: "rbac-scope", text: t(scopeKey) })),
      h("span", { class: "rbac-status", text: t(statusKey) }));
    card.addEventListener("click", () => { location.hash = route; });
    return card;
  };

  const moduleCard = (titleKey, icon, route, itemKeys) => {
    const card = h("article", { class: "control-module" },
      h("button", { type: "button", class: "control-module-head", text: icon + "  " + t(titleKey) }),
      h("div", { class: "control-module-list" },
        ...itemKeys.map((key) => h("span", { text: "• " + t(key) }))));
    card.querySelector("button").addEventListener("click", () => { location.hash = route; });
    return card;
  };

  const roles = h("section", { class: "control-panel-card rbac-card" },
    h("div", { class: "control-panel-heading" },
      h("div", null,
        h("p", { class: "control-kicker", text: t("admin_flow.roles_kicker") }),
        h("h2", { text: t("admin_flow.roles_title") })),
      h("span", { class: "secure-badge secure-badge-neutral", text: t("admin_flow.mfa_available") })),
    h("div", { class: "rbac-flow" },
      roleCard("admin_flow.super_title", "admin_flow.super_scope", "admin_flow.super_status", "super", "#/admin/system"),
      roleCard("admin_flow.admin_title", "admin_flow.admin_scope", "admin_flow.admin_status", "admin", "#/admin/users"),
      roleCard("admin_flow.regional_title", "admin_flow.regional_scope", "admin_flow.regional_status", "regional", "#/admin"),
      roleCard("admin_flow.editor_title", "admin_flow.editor_scope", "admin_flow.editor_status", "editor", "#/admin/messages"),
      roleCard("admin_flow.employee_title", "admin_flow.employee_scope", "admin_flow.employee_status", "employee", "#/staff")));

  const modules = h("section", { class: "control-panel-card" },
    h("div", { class: "control-panel-heading" },
      h("div", null,
        h("p", { class: "control-kicker", text: t("admin_flow.modules_kicker") }),
        h("h2", { text: t("admin_flow.modules_title") })),
      h("span", { class: "secure-badge secure-badge-neutral", text: t("admin_flow.live_routes") })),
    h("div", { class: "control-modules" },
      moduleCard("admin_flow.overview_title", "◉", "#/admin",
        ["admin_flow.overview_item1", "admin_flow.overview_item2", "admin_flow.overview_item3"]),
      moduleCard("admin_flow.accounts_title", "◎", "#/admin/users",
        ["admin_flow.accounts_item1", "admin_flow.accounts_item2", "admin_flow.accounts_item3"]),
      moduleCard("admin_flow.billing_title", "▰", "#/admin/plans",
        ["admin_flow.billing_item1", "admin_flow.billing_item2", "admin_flow.billing_item3"]),
      moduleCard("admin_flow.support_title", "▦", "#/admin/messages",
        ["admin_flow.support_item1", "admin_flow.support_item2", "admin_flow.support_item3"]),
      moduleCard("admin_flow.trust_title", "◇", "#/admin/audit",
        ["admin_flow.trust_item1", "admin_flow.trust_item2", "admin_flow.trust_item3"]),
      moduleCard("admin_flow.system_title", "▤", "#/admin/system",
        ["admin_flow.system_item1", "admin_flow.system_item2", "admin_flow.system_item3"]),
      moduleCard("admin_flow.staff_title", "□", "#/staff",
        ["admin_flow.staff_item1", "admin_flow.staff_item2", "admin_flow.staff_item3"])));

  return h("div", { class: "control-panel" }, roles, h("div", { class: "control-connector", "aria-hidden": "true" }), modules);
}

export async function adminOverview(root) {
  const wrap = h("div", null, pageHeader("dash.admin_overview"));
  const showErr = errHost(wrap);
  const hero = h("section", { class: "admin-command-hero" },
    h("div", { class: "admin-command-copy" },
      h("span", { class: "admin-command-kicker", text: "ADMIN CONTROL CENTER" }),
      h("h2", { text: "Operations overview" }),
      h("p", { class: "muted", text: "Manage users, payments, content and system access from one workspace." })),
    h("div", { class: "admin-command-actions" },
      button("Manage users", { size: "sm", onClick: () => navigate("#/admin/users") }),
      button("Review payments", { size: "sm", kind: "subtle", onClick: () => navigate("#/admin/payments") }),
      button("Open audit log", { size: "sm", kind: "ghost", onClick: () => navigate("#/admin/audit") })));
  wrap.appendChild(hero);

  const baseHost = h("div", { class: "stats-grid admin-summary-grid" });
  wrap.appendChild(baseHost);
  wrap.appendChild(controlPanel());

  const rangeSel = selectInput([{ value: "7d", label: t("dash.range_7d") },
    { value: "30d", label: t("dash.range_30d"), selected: true }, { value: "90d", label: t("dash.range_90d") }]);
  const host = h("div", null);
  wrap.append(field(t("charts.day") + " — range", rangeSel), host);
  root.appendChild(wrap);
  async function load() {
    host.replaceChildren(h("p", { class: "muted", text: t("common.loading") }));
    try {
      const [d, base] = await Promise.all([
        api.get("/api/admin/analytics/overview?range=" + rangeSel.value),
        api.get("/api/admin/dashboard").catch(() => null),
      ]);
      baseHost.replaceChildren();
      if (base) {
        baseHost.append(
          kpiCard("dash.new_users", base.users, { hint: "Total registered users" }),
          kpiCard("dash.active_sites", base.published_sites, { hint: `${base.sites} total sites` }),
          kpiCard("dash.open_tickets", base.open_tickets),
          kpiCard("dash.pending_payments", base.pending_payments),
          kpiCard("dash.conversion", "৳" + Number(base.verified_revenue_bdt || 0).toLocaleString("en-US"), { hint: "Verified revenue" }),
          kpiCard("admin.users_title", base.employees, { hint: "Employee accounts" }));
      }
      host.replaceChildren();
      const grid = h("div", { class: "stats-grid" });
      grid.append(
        kpiCard("dash.mrr", "৳" + d.mrr.BDT.value.toLocaleString("en-US"), { deltaPct: d.mrr.BDT.delta_pct, definitionKey: "dash.mrr", hint: "BDT" }),
        kpiCard("dash.mrr", window.I18N.formatMoney(d.mrr.USD.value, "USD"), { deltaPct: d.mrr.USD.delta_pct, definitionKey: "dash.mrr", hint: "USD" }),
        kpiCard("dash.new_users", d.new_users.value, { deltaPct: d.new_users.delta_pct }),
        kpiCard("dash.active_sites", d.active_sites.value, { deltaPct: d.active_sites.delta_pct }),
        kpiCard("dash.conversion", d.conversion.value + "%", { hint: d.conversion.paid_users + " / " + d.conversion.total_users }),
        kpiCard("dash.churn", d.churn.value + "%", { hint: d.churn.expired + " / " + d.churn.active_at_start }),
        kpiCard("dash.open_tickets", d.open_tickets),
        kpiCard("dash.pending_payments", d.pending_manual_payments),
        kpiCard("dash.new_messages", d.new_contact_messages));
      host.appendChild(grid);
      const funnelHost = h("div", null);
      barChart(funnelHost, Object.entries(d.funnel).map(([label, value]) => ({ label, value })), { label: t("dash.funnel") });
      host.appendChild(h("section", { class: "card" }, h("h2", { text: t("dash.funnel") }), funnelHost));
      const revBdt = h("div", null);
      lineChart(revBdt, [{ name: "BDT", values: (d.revenue_series || []).map((r) => r.BDT) }],
        { labels: (d.revenue_series || []).map((r) => r.day), label: t("charts.revenue_bdt") });
      host.appendChild(h("section", { class: "card" }, h("h2", { text: "Revenue (BDT)" }), revBdt));
      const revUsd = h("div", null);
      lineChart(revUsd, [{ name: "USD", values: (d.revenue_series || []).map((r) => r.USD) }],
        { labels: (d.revenue_series || []).map((r) => r.day), label: t("charts.revenue_usd") });
      host.appendChild(h("section", { class: "card" }, h("h2", { text: "Revenue (USD)" }), revUsd));
    } catch (e) { showErr(e); }
  }
  rangeSel.addEventListener("change", load);
  await load();
}

export async function adminUsers(root) {
  const wrap = h("div", null, pageHeader("admin.users_title"));
  const showErr = errHost(wrap);
  const qI = textInput({ placeholder: t("admin.search_users"), "aria-label": t("admin.search_users") });
  const roleSel = selectInput([{ value: "", label: t("common.all") || "All" }]
    .concat(["user", "employee", "regional_manager", "content_editor", "admin", "super_admin"].map((r) => ({ value: r, label: r }))));
  const statusSel = selectInput([{ value: "", label: t("common.all") || "All" },
    { value: "active", label: "active" }, { value: "suspended", label: "suspended" }]);
  const tableHost = h("div", null);
  wrap.append(h("div", { class: "u-flex-gap8 card card-gap" },
    field(t("admin.search_users"), qI), field(t("tickets.category") + " — role", roleSel), field("status", statusSel)),
    h("div", { class: "u-flex-gap8" },
      button(t("dash.export_users"), { kind: "ghost", size: "sm", onClick: () => download("/api/admin/exports/users.csv", "users.csv").catch(showErr) }),
      button(t("dash.export_invoices"), { kind: "ghost", size: "sm", onClick: () => download("/api/admin/exports/invoices.csv", "invoices.csv").catch(showErr) })),
    tableHost);
  root.appendChild(wrap);

  const table = createDataTable(tableHost, {
    selectable: true,
    columns: [
      { key: "id", label: "ID" }, { key: "name", label: "auth.name_label" },
      { key: "email", label: "auth.email_label" }, { key: "role", label: "admin.users_title" },
      { key: "status", label: "status", render: (u) => statusPill(u.status) },
      { key: "plan_id", label: "billing.current_plan" },
    ],
    load: async ({ page, pageSize, sort, order }) => {
      const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize), sort, order });
      if (qI.value.trim()) qs.set("q", qI.value.trim());
      if (roleSel.value) qs.set("role", roleSel.value);
      if (statusSel.value) qs.set("status", statusSel.value);
      return api.get("/api/admin/users?" + qs.toString());
    },
    rowActions: (u) => [
      button(t("common.view") || "View", { size: "sm", kind: "ghost", onClick: () => showDetail(u.id) }),
      button(u.status === "suspended" ? t("common.activate") || "Activate" : t("common.suspend") || "Suspend", { size: "sm", kind: "danger",
        onClick: () => patchUser(u, u.status === "suspended" ? { status: "active" } : { status: "suspended" }) }),
    ],
    bulkActions: [
      { label: t("admin.bulk_suspend"), kind: "danger", fn: async (ids) => bulkPatch(ids, "suspended") },
      { label: t("admin.bulk_activate"), fn: async (ids) => bulkPatch(ids, "active") },
    ],
  });

  async function bulkPatch(ids, status) {
    const reason = await promptModal(t("admin.bulk_suspend"), t("admin.suspend_reason"));
    if (reason == null || !reason.trim()) return;
    for (const id of ids) {
      try { await api.patch(`/api/admin/users/${id}`, { status, reason }); } catch (e) { showErr(e); }
    }
    table.reload();
  }
  async function patchUser(u, body) {
    if (body.status === "suspended") {
      const reason = await promptModal(t("admin.bulk_suspend"), t("admin.suspend_reason"));
      if (reason == null || !reason.trim()) return;
      body = Object.assign({}, body, { reason });
    }
    try { await api.patch(`/api/admin/users/${u.id}`, body); table.reload(); }
    catch (e) { showErr(e); }
  }
  async function showDetail(uid) {
    try {
      const d = await api.get(`/api/admin/users/${uid}`);
      const body = h("div", null,
        h("p", null, h("strong", { text: d.profile.name || "" }), document.createTextNode(" — " + d.profile.email)),
        h("h3", { text: t("panel.my_sites") }),
        ...d.sites.map((s) => h("p", { class: "u-rowline" }, h("span", { text: s.name }), badge(s.status))),
        h("h3", { text: t("billing.invoices_title") }),
        ...d.invoices.map((i) => h("p", { class: "u-rowline" }, h("span", { text: i.number + " " + i.amount_display }), statusPill(i.status))),
        h("h3", { text: t("security.sessions") }),
        ...d.sessions.map((s) => h("p", { class: "u-rowline" },
          h("span", { text: s.ip_prefix || "" }),
          button(t("security.revoke"), { size: "sm", kind: "danger", onClick: async () => {
            try { await api.del(`/api/admin/users/${uid}/sessions/${s.id}`); toast(t("security.session_revoked"), "success"); } catch (e) { showErr(e); }
          } }))),
        h("div", { class: "u-flex-gap8" },
          button(t("admin.force_reset"), { kind: "danger", onClick: async () => {
            if (!(await confirmDialog(t("admin.force_reset") + "?"))) return;
            try { await api.post(`/api/admin/users/${uid}/force-password-reset`, {}); toast(t("editor.saved"), "success"); } catch (e) { showErr(e); }
          } })));
      openModal({ title: t("admin.user_detail"), body, actions: [{ label: t("common.close") || "Close", value: false }] });
    } catch (e) { showErr(e); }
  }
  qI.addEventListener("input", () => table.reload());
  roleSel.addEventListener("change", () => table.reload());
  statusSel.addEventListener("change", () => table.reload());
}

export async function adminPlans(root) {
  const wrap = h("div", null, pageHeader("admin.plans_title"));
  const showErr = errHost(wrap);
  wrap.appendChild(h("p", { class: "alert alert-warning", text: t("admin.price_warning") }));
  const host = h("div", null);
  wrap.appendChild(host);
  root.appendChild(wrap);
  let plans = [];
  let users = [];
  try { [plans, users] = await Promise.all([api.get("/api/plans"), api.get("/api/admin/users").catch(() => [])]); } catch (e) { showErr(e); }
  const allPlans = await api.get("/api/admin/users").then(() => plans).catch(() => plans);
  const subs = {};
  (Array.isArray(users) ? users : []).forEach((u) => { if (u.plan_id) subs[u.plan_id] = (subs[u.plan_id] || 0) + 1; });
  host.replaceChildren();
  (allPlans || plans || []).forEach((p) => {
    const bdtI = textInput({ type: "number", value: String(p.price_bdt) });
    const usdI = textInput({ type: "number", value: String(p.price_usd) });
    const maxI = textInput({ type: "number", value: String(p.max_sites) });
    host.appendChild(h("article", { class: "card card-gap" },
      h("div", { class: "u-flex-gap10" }, h("strong", { text: p.name }),
        badge(t("admin.subscribers") + ": " + (subs[p.id] || 0))),
      field("BDT", bdtI), field("USD (cents)", usdI), field(t("panel.my_sites"), maxI),
      h("div", { class: "u-flex-gap8" },
        button(t("common.save") || "Save", { size: "sm", onClick: async () => {
          try { await api.put(`/api/admin/plans/${p.id}`, { price_bdt: Number(bdtI.value), price_usd: Number(usdI.value), max_sites: Number(maxI.value) }); toast(t("editor.saved"), "success"); }
          catch (e) { showErr(e); }
        } }),
        button(t("admin.archive_plan"), { size: "sm", kind: "danger", onClick: async () => {
          if (!(await confirmDialog(t("admin.archive_plan") + " " + p.name + "?"))) return;
          try { await api.post(`/api/admin/plans/${p.id}/archive`, {}); p.is_active = false; } catch (e) { showErr(e); }
        } }))));
  });
  const nameI = textInput({}); const bdtI = textInput({ type: "number", value: "0" }); const usdI = textInput({ type: "number", value: "0" });
  const createForm = h("form", { class: "card", novalidate: "" }, h("h2", { text: t("panel.create_site") + " — Plan" }),
    field("Name", nameI), field("BDT", bdtI), field("USD (cents)", usdI),
    button(t("common.create") || "Create", { type: "submit" }));
  createForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/admin/plans", { name: nameI.value.trim(), price_bdt: Number(bdtI.value), price_usd: Number(usdI.value), max_sites: 1, storage_mb: 100, custom_domain: "no" });
      toast(t("editor.saved"), "success");
      adminPlans(root);
    } catch (err) { showErr(err); }
  });
  wrap.appendChild(createForm);
}

export async function adminPayments(root) {
  const wrap = h("div", null, pageHeader("admin.payments_title"));
  const showErr = errHost(wrap);
  const tabHost = h("div", { class: "u-flex-gap8" });
  const bodyHost = h("div", null);
  wrap.append(tabHost, bodyHost);
  root.appendChild(wrap);
  const queueBtn = button(t("billing.payments_queue"), { size: "sm" });
  const recBtn = button(t("billing.reconciliation"), { size: "sm", kind: "ghost" });
  tabHost.append(queueBtn, recBtn);
  queueBtn.addEventListener("click", () => { queueBtn.classList.remove("btn-ghost"); recBtn.classList.add("btn-ghost"); loadQueue(); });
  recBtn.addEventListener("click", () => { recBtn.classList.remove("btn-ghost"); queueBtn.classList.add("btn-ghost"); loadRec(); });

  async function loadQueue() {
    bodyHost.replaceChildren(h("p", { class: "muted", text: t("common.loading") }));
    try {
      const rows = await api.get("/api/admin/payments");
      const seenTxn = {};
      rows.forEach((r) => { if (r.txn_id) seenTxn[r.txn_id] = (seenTxn[r.txn_id] || 0) + 1; });
      bodyHost.replaceChildren();
      if (!rows.length) bodyHost.appendChild(emptyState("billing.payments_queue_empty", "billing.payments_queue_empty_text"));
      rows.forEach((o) => {
        const dup = o.txn_id && seenTxn[o.txn_id] > 1;
        bodyHost.appendChild(h("article", { class: "card card-gap" },
          h("div", { class: "u-flex-gap10" },
            h("strong", { text: o.user_email || ("#" + o.user_id) }),
            h("span", { text: (o.plan || "") + " · ৳" + o.amount_bdt + " · " + (o.method || "") + " · " + (o.txn_id || "") }),
            statusPill(o.status),
            dup ? badge("Duplicate txn_id", "danger") : h("span", null)),
          o.reject_reason ? h("p", { class: "muted", text: o.reject_reason }) : h("span", null),
          h("div", { class: "u-flex-gap8" },
            button(t("billing.verify"), { size: "sm", onClick: async () => {
              try { await api.post(`/api/admin/payments/${o.id}/verify`, {}); loadQueue(); } catch (e) { showErr(e); }
            } }),
            button(t("billing.reject"), { size: "sm", kind: "danger", onClick: async () => {
              const reason = await promptModal(t("billing.reject"), t("billing.reject_reason"));
              if (reason == null || !reason.trim()) return;
              try { await api.post(`/api/admin/payments/${o.id}/reject`, { reason }); loadQueue(); } catch (e) { showErr(e); }
            } }))));
      });
    } catch (e) { showErr(e); }
  }

  function recSection(titleKey, rows, renderRow) {
    const sec = h("section", { class: "card card-gap" }, h("h3", { text: t(titleKey) }));
    if (!rows.length) sec.appendChild(emptyState("billing.reconciliation_empty", "billing.reconciliation_empty_text"));
    rows.forEach((r) => sec.appendChild(renderRow(r)));
    return sec;
  }

  async function loadRec() {
    bodyHost.replaceChildren(h("p", { class: "muted", text: t("common.loading") }));
    try {
      const d = await api.get("/api/admin/reconciliation");
      bodyHost.replaceChildren(
        recSection("billing.stale_sessions", d.stale_initiated_sessions || [], (r) => h("p", { class: "u-rowline", text: "#" + r.id + " · user #" + r.user_id + " · " + (r.gateway || "") })),
        recSection("billing.paid_no_sub", d.paid_without_subscription || [], (r) => h("p", { class: "u-rowline", text: "session #" + r.session_id + " · user #" + r.user_id })),
        recSection("billing.sub_no_invoice", d.subscriptions_without_invoice || [], (r) => h("p", { class: "u-rowline", text: "subscription #" + r.subscription_id + " · user #" + r.user_id })),
        recSection("billing.webhook_problems", d.webhook_problems || [], (r) => h("p", { class: "u-rowline", text: r.gateway + " " + r.event_id + " " + (r.error || "") })));
      bodyHost.appendChild(button(t("common.add_note") || "Add resolution note", { size: "sm", kind: "ghost", onClick: async () => {
        const note = await promptModal(t("billing.reconciliation"), t("common.note") || "Note");
        if (note == null || !note.trim()) return;
        try { await api.post("/api/admin/reconciliation/note", { note, ref: "reconciliation" }); toast(t("editor.saved"), "success"); } catch (e) { showErr(e); }
      } }));
    } catch (e) { showErr(e); }
  }
  await loadQueue();
}

export async function adminAudit(root) {
  const wrap = h("div", null, pageHeader("audit.title"));
  const showErr = errHost(wrap);
  const actionI = textInput({ placeholder: t("audit.filter_action"), "aria-label": t("audit.filter_action") });
  const tableHost = h("div", null);
  wrap.append(h("div", { class: "u-flex-gap8 card card-gap" },
    field(t("audit.filter_action"), actionI),
    button(t("audit.export_csv"), { size: "sm", kind: "ghost", onClick: () => download("/api/admin/audit/export.csv", "audit.csv").catch(showErr) })),
    tableHost);
  root.appendChild(wrap);
  const table = createDataTable(tableHost, {
    columns: [
      { key: "id", label: "ID" },
      { key: "created_at", label: "audit.when", render: (r) => h("span", { text: r.created_at ? window.I18N.formatDate(r.created_at) : "" }) },
      { key: "actor_id", label: "audit.actor" },
      { key: "action", label: "audit.action", render: (r) => badge(r.action, r.action && r.action.startsWith("security.") ? "danger" : "") },
      { key: "target_type", label: "audit.target" },
      { key: "target_id", label: "ID" },
    ],
    load: async ({ page, pageSize }) => {
      const qs = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
      if (actionI.value.trim()) qs.set("action", actionI.value.trim());
      return api.get("/api/admin/audit?" + qs.toString());
    },
  });
  actionI.addEventListener("input", () => table.reload());
}

export async function adminMessages(root) {
  const wrap = h("div", null, pageHeader("settings.contact_inbox"));
  const showErr = errHost(wrap);
  const contactHost = h("div", null);
  const annHost = h("div", null);
  wrap.append(contactHost, annHost);
  root.appendChild(wrap);
  try {
    const msgs = await api.get("/api/admin/contact-messages");
    contactHost.appendChild(h("h2", { text: t("settings.contact_inbox") }));
    (msgs || []).forEach((m) => {
      const sel = selectInput(["new", "read", "replied", "archived"].map((s) => ({ value: s, label: s, selected: s === m.status })));
      sel.addEventListener("change", async () => {
        try { await api.post(`/api/admin/contact-messages/${m.id}/status`, { status: sel.value }); }
        catch (e) { showErr(e); }
      });
      contactHost.appendChild(h("article", { class: "card card-gap" },
        h("strong", { text: m.subject || "(no subject)" }),
        h("p", { text: m.message || "" }),
        h("p", { class: "muted", text: (m.name || "") + " · " + (m.email || "") }),
        field("status", sel)));
    });
    if (!(msgs || []).length) contactHost.appendChild(emptyState("settings.contact_empty", "settings.contact_empty_text"));
  } catch (e) { showErr(e); }

  const textI = textInput({});
  const sevI = selectInput([{ value: "info", label: "info" }, { value: "warning", label: "warning" }]);
  const preview = h("div", { class: "alert", hidden: "" });
  const form = h("form", { class: "card", novalidate: "" }, h("h2", { text: t("settings.announcements") }),
    field(t("settings.announcement_text"), textI), field("severity", sevI),
    button(t("settings.create_announcement"), { type: "submit" }));
  textI.addEventListener("input", () => {
    if (textI.value.trim()) { preview.hidden = false; preview.textContent = textI.value; }
    else preview.hidden = true;
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post("/api/admin/announcements", { text: textI.value, severity: sevI.value, is_active: true });
      toast(t("editor.saved"), "success");
      textI.value = ""; preview.hidden = true;
    } catch (err) { showErr(err); }
  });
  annHost.append(form, preview);
}

export async function adminSystem(root) {
  const wrap = h("div", null, pageHeader("system.title"));
  const showErr = errHost(wrap);
  const host = h("div", null);
  wrap.appendChild(host);
  root.appendChild(wrap);
  try {
    const d = await api.get("/api/admin/system");
    const rows = [
      ["system.health", d.database.connected ? "ok" : "FAIL"],
      ["system.database_latency", d.database.latency_ms != null ? d.database.latency_ms + " ms" : "—"],
      ["system.disk", d.disk.free_bytes != null ? Math.round(d.disk.free_bytes / 1048576) + " MB free" : "—"],
      ["system.published_size", Math.round((d.published_sites.size_bytes || 0) / 1024) + " KB (" + d.published_sites.count + ")"],
      ["system.scheduler", d.scheduler.enabled ? "on" : "off"],
      ["system.smtp", d.smtp_configured ? "yes" : "no"],
      ["system.gateways", Object.entries(d.gateways_configured).map(([k, v]) => k + "=" + v).join(", ")],
      ["system.translation_status", d.translation.provider + " (" + (d.translation.configured ? "configured" : "not configured") + ")"],
      ["system.app_version", d.app_version || "—"],
      ["system.git_commit", d.git_commit || "—"],
      ["system.environment", d.app_env || "—"],
      ["system.production_guard", d.production_guard.defaults_in_use ? "defaults in use!" : "ok"],
    ];
    const table = h("table", { class: "tbl" });
    const tbody = h("tbody", null);
    rows.forEach(([k, v]) => tbody.appendChild(h("tr", null, h("th", { text: t(k) }), h("td", { text: String(v) }))));
    table.appendChild(tbody);
    const runs = h("div", null);
    Object.entries(d.scheduler.last_runs || {}).forEach(([name, r]) => {
      runs.appendChild(h("p", { class: "u-rowline" }, h("strong", { text: name }), document.createTextNode(" — " + r.status + (r.error ? " (" + r.error + ")" : ""))));
    });
    host.append(
      h("div", { class: "tblwrap card card-gap" }, table),
      h("section", { class: "card card-gap" }, h("h3", { text: t("system.last_runs") }), runs),
      button(t("system.send_test_email"), { onClick: async () => {
        try { const r = await api.post("/api/admin/system/test-email", {}); toast(t("system.test_sent") + " (" + r.sent_to + ")", "success"); }
        catch (e) { showErr(e); }
      } }));
  } catch (e) { showErr(e); }
}
