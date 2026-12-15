/* Developer view (M8a): API keys + outbound webhooks. */
import { api } from "../api.js";
import { h, tt as t, field, textInput, button, pageHeader, confirmDialog, toast, badge, openModal } from "../components.js";

const EVENTS = ["*", "site.published", "order.created", "order.status_changed",
  "product.created", "product.updated", "product.archived"];

export async function developer(root) {
  const wrap = h("div", null, pageHeader("api.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  root.appendChild(wrap);

  const keysHost = h("div", { class: "card card-gap" }, h("h2", { text: t("api.keys_title") }));
  const whHost = h("div", { class: "card card-gap" }, h("h2", { text: t("api.webhooks_title") }));
  const delHost = h("div", null);
  wrap.append(keysHost, whHost, delHost);

  function checkbox(label, checked) {
    const input = h("input", { type: "checkbox" });
    input.checked = !!checked;
    const lab = h("label", { class: "u-flex-gap8" }, input, document.createTextNode(label));
    return { input, lab };
  }

  async function loadKeys() {
    const rows = await api.get("/api/api-keys").catch(() => []);
    keysHost.replaceChildren(h("h2", { text: t("api.keys_title") }));
    rows.forEach((k) => {
      keysHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        h("strong", { text: k.name || k.key_prefix }),
        badge((k.scopes || []).join(", ")),
        h("span", { class: "muted", text: k.key_prefix + "… · " + (k.last_used_at ? window.I18N.formatDate(k.last_used_at) : "—") }),
        k.revoked ? badge(t("api.revoked"), "danger")
          : button(t("api.revoke"), { size: "sm", kind: "danger", onClick: async () => {
              if (!(await confirmDialog(t("api.revoke") + "?"))) return;
              try { await api.del(`/api/api-keys/${k.id}`); loadKeys(); } catch (e) { showErr(e); }
            } })));
    });
    const nameI = textInput({ placeholder: t("api.key_name") });
    const readCb = checkbox("read", true);
    const writeCb = checkbox("write", false);
    keysHost.appendChild(h("div", { class: "u-flex-gap8" }, nameI, readCb.lab, writeCb.lab,
      button(t("api.create_key"), { size: "sm", onClick: async () => {
        const scopes = [];
        if (readCb.input.checked) scopes.push("read");
        if (writeCb.input.checked) scopes.push("write");
        try {
          const r = await api.post("/api/api-keys", { name: nameI.value.trim(), scopes });
          openModal({
            title: t("api.key_created"),
            body: h("div", null,
              h("p", { class: "muted", text: t("api.key_once") }),
              field(t("api.api_key"), textInput({ value: r.api_key, readonly: "" }))),
            actions: [{ label: t("common.close") || "Close", value: true }],
          });
          loadKeys();
        } catch (e) { showErr(e); }
      } })));
  }

  async function loadWebhooks() {
    const rows = await api.get("/api/webhooks").catch(() => []);
    whHost.replaceChildren(h("h2", { text: t("api.webhooks_title") }));
    rows.forEach((w) => {
      whHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        h("span", { class: "grow", text: w.url }),
        badge((w.events || []).join(", "), w.is_active ? "success" : "warning"),
        button(t("api.test_send"), { size: "sm", kind: "subtle", onClick: async () => {
          try {
            const d = await api.post(`/api/webhooks/${w.id}/test`, {});
            toast(d.status === "sent" ? t("api.test_sent") : t("api.test_failed") + (d.error ? " — " + d.error : ""), d.status === "sent" ? "success" : "error");
            loadDeliveries();
          } catch (e) { showErr(e); }
        } }),
        button(t("api.toggle_active"), { size: "sm", kind: "ghost", onClick: async () => {
          try { await api.put(`/api/webhooks/${w.id}`, { is_active: !w.is_active }); loadWebhooks(); } catch (e) { showErr(e); }
        } }),
        button(t("common.delete") || "Delete", { size: "sm", kind: "danger", onClick: async () => {
          if (!(await confirmDialog(t("common.delete") + "?"))) return;
          try { await api.del(`/api/webhooks/${w.id}`); loadWebhooks(); loadDeliveries(); } catch (e) { showErr(e); }
        } })));
    });
    const urlI = textInput({ placeholder: "https://example.com/webhook" });
    const evHost = h("div", { class: "u-flex-gap8" });
    const evChecks = EVENTS.map((ev) => {
      const cb = checkbox(ev, ev === "*");
      evHost.appendChild(cb.lab);
      return { ev, input: cb.input };
    });
    whHost.appendChild(h("div", null,
      field(t("api.webhook_url"), urlI),
      h("p", { class: "muted", text: t("api.events") }), evHost,
      button(t("api.create_webhook"), { size: "sm", onClick: async () => {
        const events = evChecks.filter((c) => c.input.checked).map((c) => c.ev);
        try {
          const r = await api.post("/api/webhooks", { url: urlI.value.trim(), events });
          openModal({
            title: t("api.webhook_created"),
            body: h("div", null,
              h("p", { class: "muted", text: t("api.secret_once") }),
              field(t("api.secret"), textInput({ value: r.secret, readonly: "" }))),
            actions: [{ label: t("common.close") || "Close", value: true }],
          });
          loadWebhooks();
        } catch (e) { showErr(e); }
      } })));
  }

  async function loadDeliveries() {
    const rows = await api.get("/api/webhooks/deliveries?limit=10").catch(() => []);
    delHost.replaceChildren(h("h3", { text: t("api.recent_deliveries") }));
    if (!rows.length) { delHost.appendChild(h("p", { class: "muted", text: t("api.no_deliveries") })); return; }
    rows.forEach((d) => {
      delHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        badge(d.event_type),
        badge(d.status, d.status === "sent" ? "success" : "danger"),
        h("span", { class: "muted", text: (d.response_code || "—") + (d.error ? " · " + d.error : "") })));
    });
  }

  await loadKeys();
  await loadWebhooks();
  await loadDeliveries();
}
