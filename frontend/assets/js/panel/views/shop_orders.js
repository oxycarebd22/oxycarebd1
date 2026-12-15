/* Shop-3 orders inbox: list + detail + status transitions. */
import { api } from "../api.js";
import { h, tt as t, selectInput, button, pageHeader, badge, emptyState, confirmDialog, toast } from "../components.js";

const TRANSITIONS = {
  pending: ["confirmed", "cancelled"],
  confirmed: ["delivered", "cancelled"],
  delivered: [],
  cancelled: [],
};
const STATUS_KIND = { pending: "warning", confirmed: "info", delivered: "success", cancelled: "danger" };

export async function shopOrders(root, params) {
  const sid = params.id;
  const wrap = h("div", null, pageHeader("shop.orders_title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  root.appendChild(wrap);

  const sites = await api.get("/api/sites").catch(() => []);
  const site = (sites || []).find((s) => String(s.id) === String(sid));
  if (!site) { wrap.appendChild(h("div", { class: "alert alert-error", text: t("errors.site_not_found") })); return; }
  wrap.appendChild(h("p", { class: "muted", text: site.name + " · " + site.subdomain }));

  const filterSel = selectInput([
    { value: "", label: t("shop.all_statuses") },
    ...["pending", "confirmed", "delivered", "cancelled"].map((s) => ({ value: s, label: t("shop.st_" + s) })),
  ]);
  const host = h("div", null);
  wrap.append(h("div", { class: "u-flex-gap8" }, filterSel), host);
  filterSel.addEventListener("change", () => load(false));

  async function load() {
    const q = filterSel.value ? `?status=${filterSel.value}` : "";
    const rows = await api.get(`/api/sites/${sid}/orders${q}`).catch((e) => { showErr(e); return []; });
    host.replaceChildren();
    if (!rows.length) { host.appendChild(emptyState("shop.orders_empty", "shop.orders_empty_text")); return; }
    rows.forEach((o) => host.appendChild(orderCard(o)));
  }

  function orderCard(o) {
    const detail = h("div", { hidden: "" });
    const actions = h("div", { class: "u-flex-gap8" },
      button(t("shop.view"), { size: "sm", onClick: async () => {
        if (!detail.hidden) { detail.hidden = true; return; }
        try {
          const full = await api.get(`/api/sites/${sid}/orders/${o.id}`);
          renderDetail(detail, full);
          detail.hidden = false;
        } catch (e) { showErr(e); }
      } }));
    (TRANSITIONS[o.status] || []).forEach((next) => {
      const key = next === "cancelled" ? "cancel_order" : next === "delivered" ? "deliver_order" : "confirm_order";
      actions.appendChild(button(t("shop." + key), { size: "sm", kind: next === "cancelled" ? "danger" : "subtle", onClick: async () => {
        if (next === "cancelled" && !(await confirmDialog(t("shop.cancel_order") + "?"))) return;
        try {
          await api.put(`/api/sites/${sid}/orders/${o.id}/status`, { status: next });
          toast(t("editor.saved"), "success");
          load();
        } catch (e) { showErr(e); }
      } }));
    });
    return h("article", { class: "card card-gap" },
      h("div", { class: "row" },
        h("div", { class: "grow" },
          h("h3", { class: "u-m0b4", text: "#" + o.public_code + " — " + o.customer_name }),
          h("p", { class: "muted", text: o.customer_phone + " · ৳" + Number(o.total_bdt || 0).toLocaleString()
            + " · " + (o.created_at ? window.I18N.formatDate(o.created_at) : "") })),
        badge(t("shop.st_" + o.status), STATUS_KIND[o.status] || "")),
      actions, detail);
  }

  function renderDetail(host2, o) {
    host2.replaceChildren(
      h("p", null, h("strong", { text: t("shop.customer") + ": " }), document.createTextNode(o.customer_name + " · " + o.customer_phone)),
      h("p", null, h("strong", { text: (o.delivery_type === "pickup" ? t("shop.pickup") : t("shop.delivery")) + ": " }),
        document.createTextNode(o.delivery_type === "pickup" ? t("shop.pickup") : (o.customer_address || ""))),
      h("p", null, h("strong", { text: t("shop.items") + ": " })),
      h("ul", null, ...(o.items || []).map((i) => h("li", {
        text: i.name + (i.variant_name ? " (" + i.variant_name + ")" : "")
          + " × " + i.qty + " — ৳" + Number(i.line_total_bdt || 0).toLocaleString(),
      }))),
      (o.discount_bdt ? h("p", null, h("strong", { text: t("discount.title") + ": " }), document.createTextNode((o.discount_code ? o.discount_code + " " : "") + "-৳" + Number(o.discount_bdt || 0).toLocaleString())) : h("span", null)),
      h("p", null, h("strong", { text: t("shop.total") + ": ৳" + Number(o.total_bdt || 0).toLocaleString() })),
      o.note ? h("p", { class: "muted", text: t("shop.note") + ": " + o.note }) : h("span", null));
  }

  await load(false);
}
