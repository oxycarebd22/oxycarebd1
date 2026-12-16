import { api } from "../api.js";
import { h, tt as t, button, pageHeader, badge, emptyState } from "../components.js";

export async function notifications(root) {
  const wrap = h("div", null, pageHeader("notifications.title"));
  const listHost = h("div", null);
  wrap.appendChild(h("div", { class: "u-flex-gap8" },
    button(t("notifications.mark_all_read"), { size: "sm", onClick: async () => { await api.post("/api/notifications/read-all", {}); load(); } })));
  wrap.appendChild(listHost);
  root.appendChild(wrap);

  async function load() {
    try {
      const data = await api.get("/api/notifications?page=1&page_size=50");
      const items = data.items || [];
      listHost.replaceChildren();
      if (!items.length) listHost.appendChild(emptyState("notifications.empty", "notifications.empty_text"));
      items.forEach((n) => {
        const labelKey = "notifications." + n.type;
        let text = t(labelKey, n.params || {});
        if (text === labelKey) text = n.type;
        listHost.appendChild(h("div", { class: "card card-gap u-flex-gap10" + (n.unread ? " unread" : "") },
          badge(n.type), h("span", { class: "u-grow", text }), h("span", { class: "muted", text: n.created_at ? window.I18N.formatDate(n.created_at) : "" }),
          n.unread ? button(t("notifications.mark_all_read").split(" ")[0] || "Read", { size: "sm", kind: "ghost", onClick: async () => { await api.post(`/api/notifications/${n.id}/read`, {}); load(); } }) : h("span", null)));
      });
    } catch (e) {
      listHost.replaceChildren(h("div", { class: "alert alert-error", text: e.message }));
    }
  }
  await load();
}
