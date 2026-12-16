import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, badge, emptyState } from "../components.js";
import { navigate } from "../router.js";

function ageLabel(iso) {
  if (!iso) return "—";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  if (days >= 1) return days + "d";
  const hrs = Math.floor((Date.now() - new Date(iso).getTime()) / 3600000);
  return hrs + "h";
}

export async function staff(root) {
  const wrap = h("div", null, pageHeader("dash.staff_dashboard"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  const statusSel = selectInput([{ value: "", label: t("common.all") || "All" },
    { value: "open", label: "Open" }, { value: "pending", label: "Pending" },
    { value: "resolved", label: "Resolved" }, { value: "closed", label: "Closed" }]);
  const priSel = selectInput([{ value: "", label: t("common.all") || "All" },
    { value: "urgent", label: "Urgent" }, { value: "high", label: "High" },
    { value: "normal", label: "Normal" }, { value: "low", label: "Low" }]);
  const catSel = selectInput([{ value: "", label: t("common.all") || "All" },
    { value: "billing", label: "Billing" }, { value: "technical", label: "Technical" }, { value: "other", label: "Other" }]);
  const mineCb = h("input", { type: "checkbox" });
  const lookupI = textInput({ placeholder: t("dash.user_lookup"), "aria-label": t("dash.user_lookup") });
  const filters = h("div", { class: "u-flex-gap8 card card-gap" },
    field(t("tickets.title") + " — status", statusSel),
    field(t("tickets.priority"), priSel),
    field(t("tickets.category"), catSel),
    h("label", { class: "u-flex-gap8" }, mineCb, h("span", { text: t("dash.assign_to_me") })),
    field(t("dash.user_lookup"), lookupI));
  const slaHost = h("div", null);
  const listHost = h("div", null);
  wrap.append(errBox, filters, slaHost, listHost);
  root.appendChild(wrap);

  async function load() {
    try {
      const qs = new URLSearchParams();
      if (statusSel.value) qs.set("status", statusSel.value);
      if (priSel.value) qs.set("priority", priSel.value);
      if (catSel.value) qs.set("category", catSel.value);
      if (mineCb.checked && store.me) qs.set("assignee_id", String(store.me.id));
      const suffix = qs.toString() ? "?" + qs.toString() : "";
      const [data, usersRes] = await Promise.all([
        api.get("/api/tickets" + suffix),
        lookupI.value.trim() ? api.get("/api/employee/users").catch(() => []) : Promise.resolve([]),
      ]);
      const items = Array.isArray(data) ? data : data.items || [];
      const q = lookupI.value.trim().toLowerCase();
      const matchedUsers = (usersRes || []).filter((u) => !q || (u.name + " " + u.email).toLowerCase().includes(q));
      const open = items.filter((x) => x.status === "open" || x.status === "pending");
      const oldest = open.slice().sort((a, b) => new Date(a.created_at) - new Date(b.created_at))[0];
      const withResp = items.filter((x) => x.first_response_at);
      const avgMin = withResp.length
        ? Math.round(withResp.reduce((a, x) => a + (new Date(x.first_response_at) - new Date(x.created_at)), 0) / withResp.length / 60000)
        : null;
      slaHost.replaceChildren(h("div", { class: "u-flex-gap8" },
        badge(t("dash.oldest_open") + ": " + (oldest ? ageLabel(oldest.created_at) : "—"), "warning"),
        badge(t("dash.first_response") + ": " + (avgMin != null ? avgMin + "m" : "—"), "info")));
      listHost.replaceChildren();
      if (q && matchedUsers.length) {
        listHost.appendChild(h("section", { class: "card card-gap" }, h("h3", { text: t("dash.user_lookup") + " (" + matchedUsers.length + ")" }),
          ...matchedUsers.slice(0, 8).map((u) => h("p", { class: "u-rowline" },
            h("strong", { text: u.name }), document.createTextNode(" — " + u.email + " · " + u.role + " · plan #" + (u.plan_id ?? "—"))))));
      }
      if (!items.length) listHost.appendChild(emptyState("dash.queue_empty", "dash.queue_empty_text"));
      items.forEach((tk) => {
        const row = h("article", { class: "card card-gap u-flex-gap10" },
          h("div", { class: "u-grow" },
            h("strong", { text: tk.subject }),
            h("p", { class: "muted" }, (tk.category || "") + " · " + (tk.priority || "") + " · " + t("dash.oldest_open") + ": " + ageLabel(tk.created_at) +
              (tk.first_response_at ? " · " + t("tickets.first_response_label") + ": " + ageLabel(tk.created_at) : ""))),
          statusPill(tk.status),
          button(t("dash.assign_to_me"), { size: "sm", kind: "ghost", onClick: async () => {
            try { await api.post(`/api/tickets/${tk.id}/assign`, { assignee_id: store.me.id }); load(); } catch (e) { showErr(e); }
          } }),
          button(t("common.view") || "View", { size: "sm", onClick: () => navigate(`#/support/${tk.id}`) }));
        listHost.appendChild(row);
      });
    } catch (e) { showErr(e); }
  }
  [statusSel, priSel, catSel].forEach((el) => el.addEventListener("change", load));
  mineCb.addEventListener("change", load);
  lookupI.addEventListener("input", () => load());
  await load();
}
