import { api } from "../api.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, toast, badge, emptyState } from "../components.js";
import { navigate } from "../router.js";

function timelineEl(order) {
  const host = h("ol", { class: "timeline" });
  (order.timeline || []).forEach((step) => {
    const labelKey = step.status === "submitted" ? "billing.timeline_submitted"
      : step.status === "verified" ? "billing.timeline_verified"
      : step.status === "rejected" ? "billing.timeline_rejected" : "billing.timeline_submitted";
    host.appendChild(h("li", null,
      h("strong", { text: t(labelKey) }),
      step.at ? document.createTextNode(" — " + window.I18N.formatDate(step.at)) : document.createTextNode(""),
      step.reason ? document.createTextNode(" (" + step.reason + ")") : document.createTextNode("")));
  });
  return host;
}

export async function billing(root) {
  const wrap = h("div", null, pageHeader("panel.plans_billing"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  const [plans, usage, me] = await Promise.all([
    api.get("/api/plans").catch(() => []),
    api.get("/api/me/usage").catch(() => null),
    api.get("/api/auth/me").catch(() => ({})),
  ]);
  if (usage && usage.over_limit) wrap.appendChild(h("div", { class: "alert alert-warning", role: "alert", text: t("billing.over_limit_warning") }));

  const current = h("section", { class: "card card-gap" },
    h("h2", { text: t("billing.current_plan") }),
    h("p", null, h("strong", { text: (usage && usage.plan) || me.plan_name || "—" }),
      usage && usage.renews_at
        ? document.createTextNode(" · " + t("billing.renewal_in", { days: Math.max(0, Math.ceil((new Date(usage.renews_at) - Date.now()) / 86400000)) }))
        : document.createTextNode("")));
  wrap.appendChild(current);

  const compareHost = h("div", null);
  const table = h("table", { class: "tbl" });
  const tbody = h("tbody", null);
  const headRow = h("tr", null,
    h("th", { text: t("billing.plan_compare") }), h("th", { text: "BDT" }), h("th", { text: "USD" }),
    h("th", { text: t("panel.my_sites") }), h("th", { text: t("dash.storage_used") }), h("th", null));
  table.append(h("thead", null, headRow), tbody);
  const gatewaySel = selectInput([
    { value: "sslcommerz", label: "SSLCommerz (BDT)" },
    { value: "stripe", label: "Stripe (USD)" },
    { value: "manual", label: t("billing.manual_payment") },
  ]);
  // Phase 4.4: monthly (default) or yearly (10x monthly = 2 months free).
  const periodSel = selectInput([
    { value: "monthly", label: t("billing.period_monthly") },
    { value: "yearly", label: t("billing.period_yearly") },
  ]);
  periodSel.addEventListener("change", () => refreshPlanLabels());
  const priceCells = [];
  function bdtFor(p) { return periodSel.value === "yearly" ? (p.price_bdt_yearly || p.price_bdt * 10) : p.price_bdt; }
  function usdFor(p) { return periodSel.value === "yearly" ? (p.price_usd_yearly || p.price_usd * 10) : p.price_usd; }
  function refreshPlanLabels() {
    priceCells.forEach(({ p, bdtTd, usdTd }) => {
      bdtTd.textContent = window.I18N.formatMoney(bdtFor(p), "BDT");
      usdTd.textContent = usdFor(p) > 0 ? window.I18N.formatMoney(usdFor(p), "USD") : "—";
    });
    Array.from(planSel.options).forEach((opt) => {
      const p = (plans || []).find((x) => String(x.id) === opt.value);
      if (p) opt.textContent = p.name + " — " + window.I18N.formatMoney(bdtFor(p), "BDT");
    });
  }
  (plans || []).forEach((p) => {
    const bdtTd = h("td", { text: window.I18N.formatMoney(p.price_bdt, "BDT") });
    const usdTd = h("td", { text: p.price_usd > 0 ? window.I18N.formatMoney(p.price_usd, "USD") : "—" });
    priceCells.push({ p, bdtTd, usdTd });
    const row = h("tr", null,
      h("td", null, h("strong", { text: p.name })),
      bdtTd, usdTd,
      h("td", { text: String(p.max_sites) }),
      h("td", { text: p.storage_mb + " MB" }));
    const td = h("td", null);
    if (p.name !== "Free") {
      td.appendChild(button(t("common.upgrade") || t("dash.upgrade_plan"), { size: "sm", onClick: async () => {
        const gw = gatewaySel.value;
        try {
          if (gw === "manual") { manualHost.scrollIntoView({ behavior: "smooth" }); planSel.value = String(p.id); return; }
          const r = await api.post("/api/payments/checkout", { plan_id: p.id, gateway: gw, period: periodSel.value });
          if (r.session_url) location.href = r.session_url;
          else toast(t("common.success"), "success");
        } catch (e) { showErr(e); }
      } }));
    }
    row.appendChild(td);
    tbody.appendChild(row);
  });
  compareHost.appendChild(h("div", { class: "tblwrap card card-gap" }, table));
  wrap.appendChild(h("h2", { text: t("billing.plan_compare") }),
    field(t("billing.period_label"), periodSel),
    h("p", { class: "muted", text: t("billing.yearly_note") }), compareHost);

  const manualHost = h("section", { class: "card card-gap" }, h("h2", { text: t("billing.manual_payment") }));
  const planSel = selectInput((plans || []).filter((p) => p.name !== "Free").map((p) => ({ value: String(p.id), label: p.name + " — " + window.I18N.formatMoney(p.price_bdt, "BDT") })));
  const methodSel = selectInput([
    { value: "manual_bkash", label: "bKash" }, { value: "manual_nagad", label: "Nagad" },
    { value: "manual_bank", label: "Bank transfer" },
  ]);
  const txnI = textInput({ id: "manual-txn", required: "", autocomplete: "off" });
  const timelineHost = h("div", null);
  const manualErr = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const manualForm = h("form", { novalidate: "" },
    field(t("billing.choose_gateway"), gatewaySel),
    field(t("billing.plan_compare"), planSel),
    field(t("billing.manual_payment") + " — method", methodSel),
    field(t("billing.txn_id_label"), txnI),
    manualErr,
    button(t("billing.submit"), { type: "submit" }));
  manualForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    manualErr.hidden = true;
    try {
      const order = await api.post("/api/payments/manual-orders", {
        plan_id: Number(planSel.value), method: methodSel.value, txn_id: txnI.value.trim(),
        period: periodSel.value,
      });
      toast(t("billing.order_submitted"), "success");
      timelineHost.replaceChildren(timelineEl(order));
      txnI.value = "";
    } catch (err) { manualErr.hidden = false; manualErr.textContent = err.message; }
  });
  manualHost.append(manualForm, timelineHost);
  wrap.append(errBox, manualHost);
  const invHost = h("section", { class: "card" }, h("h2", { text: t("billing.invoices_title") }));
  wrap.appendChild(invHost);
  root.appendChild(wrap);
  try {
    const invs = await api.get("/api/invoices");
    const list = Array.isArray(invs) ? invs : invs.items || [];
    if (!list.length) invHost.appendChild(emptyState("billing.invoices_empty", "billing.invoices_empty_text"));
    list.forEach((inv) => {
      invHost.appendChild(h("div", { class: "u-rowline u-flex-gap10" },
        h("strong", { text: inv.number || ("#" + inv.id) }),
        h("span", { text: inv.plan_name || "" }),
        inv.period === "yearly" ? h("span", { class: "muted", text: t("billing.period_yearly") }) : h("span", null),
        h("span", { text: inv.amount_display || "" }),
        statusPill(inv.status),
        button(t("common.view") || "View", { size: "sm", kind: "ghost", onClick: () => navigate(`#/invoices/${inv.id}`) })));
    });
  } catch (e) { showErr(e); }
}

export async function invoiceDetail(root, params) {
  const wrap = h("div", null, pageHeader("billing.invoice_detail"));
  try {
    const inv = await api.get(`/api/invoices/${params.id}`);
    const company = inv.company || {};
    const sheet = h("article", { class: "card invoice-sheet" },
      h("p", { class: "u-center" }, h("img", { src: window.UI.assetUrl("assets/brand/logo-light.svg"), alt: "OxyCare BD", width: "160", height: "40", style: "max-width:160px;height:auto" })),
      h("h2", { text: company.name || "OxyCare BD" }),
      company.address ? h("p", { text: company.address }) : h("span", null),
      h("p", null, h("strong", { text: inv.number }), document.createTextNode(" · " + (inv.issued_at ? window.I18N.formatDate(inv.issued_at) : ""))),
      h("p", null, h("span", { text: inv.plan_name || "" }), document.createTextNode(" — " + inv.amount_display),
        inv.period === "yearly" ? document.createTextNode(" · " + t("billing.period_yearly")) : document.createTextNode("")),
      h("p", null, statusPill(inv.status), document.createTextNode(" " + (inv.method || inv.gateway || ""))));
    wrap.append(sheet, h("div", { class: "u-flex-gap8" },
      button(t("billing.print_invoice"), { onClick: () => window.print() }),
      button(t("common.back") || "Back", { kind: "ghost", onClick: () => navigate("#/billing") })));
  } catch (e) {
    wrap.appendChild(h("div", { class: "alert alert-error", role: "alert", text: e.message }));
  }
  root.appendChild(wrap);
}
