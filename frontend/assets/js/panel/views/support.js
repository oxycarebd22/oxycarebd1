import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, toast, badge, emptyState } from "../components.js";
import { navigate } from "../router.js";

export async function support(root, params) {
  if (params && params.id) return ticketDetail(root, params.id);
  const wrap = h("div", null, pageHeader("tickets.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };

  const subjI = textInput({ id: "tk-subject", required: "" });
  const msgI = textInput({ id: "tk-message", required: "" });
  const catI = selectInput([{ value: "technical", label: t("tickets.category") + ": Technical" },
    { value: "billing", label: t("tickets.category") + ": Billing" }, { value: "other", label: t("tickets.category") + ": Other" }]);
  const priI = selectInput(["low", "normal", "high", "urgent"].map((x) => ({ value: x, label: x })));
  const form = h("form", { class: "card card-gap", novalidate: "" },
    h("h2", { text: t("tickets.title") }),
    field(t("tickets.title") + " — subject", subjI),
    field(t("tickets.category"), catI),
    field(t("tickets.priority"), priI),
    field(t("tickets.title") + " — message", msgI),
    h("div", { class: "alert alert-error", id: "tk-error", role: "alert", hidden: "" }),
    button(t("common.submit") || t("billing.submit"), { type: "submit" }));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = form.querySelector("#tk-error");
    errEl.hidden = true;
    try {
      const tk = await api.post("/api/tickets", { subject: subjI.value.trim(), message: msgI.value, category: catI.value, priority: priI.value });
      toast(t("notifications.ticket_replied"), "success");
      navigate(`#/support/${tk.id}`);
    } catch (err) { errEl.hidden = false; errEl.textContent = err.message; }
  });

  const filterRow = h("div", { class: "u-flex-gap8" });
  const listHost = h("div", null);
  wrap.append(errBox, form, filterRow, listHost);
  root.appendChild(wrap);

  async function load(filter = "") {
    try {
      const data = await api.get("/api/tickets" + (filter ? "?status=" + encodeURIComponent(filter) : ""));
      const items = Array.isArray(data) ? data : data.items || [];
      listHost.replaceChildren();
      if (!items.length) listHost.appendChild(emptyState("tickets.tickets_empty", "tickets.tickets_empty_text"));
      items.forEach((tk) => {
        listHost.appendChild(h("article", { class: "card card-gap u-flex-gap10" },
          h("div", { class: "u-grow" }, h("strong", { text: tk.subject }),
            h("p", { class: "muted" }, (tk.category || "") + " · " + (tk.priority || "") + (tk.assignee_id ? " · " + t("tickets.assignee") + ": #" + tk.assignee_id : ""))),
          statusPill(tk.status),
          button(t("common.view") || "View", { size: "sm", onClick: () => navigate(`#/support/${tk.id}`) })));
      });
    } catch (e) { showErr(e); }
  }
  ["", "open", "pending", "resolved", "closed"].forEach((s) => {
    filterRow.appendChild(button(s || t("common.all") || "All", { size: "sm", kind: "subtle", onClick: () => load(s) }));
  });
  await load();
}

async function ticketDetail(root, id) {
  const wrap = h("div", null, pageHeader("tickets.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  wrap.appendChild(errBox);
  const thread = h("section", { class: "card card-gap" }, h("p", { class: "muted", text: t("common.loading") }));
  const cannedSel = selectInput([{ value: "", label: "-" }]);
  const msgI = textInput({ id: "reply-message" });
  const internalCb = h("input", { type: "checkbox", id: "reply-internal" });
  const isStaff = store.isStaff();
  const composer = h("form", { class: "card" },
    isStaff ? h("div", { class: "field" }, field(t("tickets.canned_reply"), cannedSel)) : h("span", null),
    field(t("tickets.title") + " — reply", msgI),
    isStaff ? h("label", { class: "u-flex-gap8" }, internalCb, h("span", { text: t("tickets.internal_note") })) : h("span", null),
    h("div", { class: "u-flex-gap8 u-mt8" },
      button(t("common.reply") || "Reply", { type: "submit" }),
      button(t("tickets.resolve"), { kind: "subtle", onClick: async () => {
        try { await api.post(`/api/tickets/${id}/resolve`, {}); loadThread(); } catch (e) { showErr(e); }
      } }),
      button(t("tickets.reopen"), { kind: "ghost", onClick: async () => {
        try { await api.post(`/api/tickets/${id}/reopen`, {}); loadThread(); } catch (e) { showErr(e); }
      } }),
      button(t("tickets.assign" ) || t("tickets.assignee"), { kind: "ghost", onClick: async () => {
        try { await api.post(`/api/tickets/${id}/assign`, { assignee_id: store.me.id }); toast(t("editor.saved"), "success"); loadThread(); } catch (e) { showErr(e); }
      } })));
  composer.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.post(`/api/tickets/${id}/replies`, { message: msgI.value, is_internal: isStaff ? internalCb.checked : false });
      msgI.value = "";
      loadThread();
    } catch (err) { showErr(err); }
  });
  cannedSel.addEventListener("change", () => {
    const c = (cannedSel._list || []).find((x) => String(x.id) === cannedSel.value);
    if (c) msgI.value = c.body;
  });
  wrap.append(thread, composer);
  root.appendChild(wrap);

  async function loadThread() {
    try {
      const [replies, tickets] = await Promise.all([
        api.get(`/api/tickets/${id}/replies`),
        api.get("/api/tickets").catch(() => []),
      ]);
      const list = Array.isArray(tickets) ? tickets : tickets.items || [];
      const tk = list.find((x) => String(x.id) === String(id));
      thread.replaceChildren();
      if (tk) {
        thread.appendChild(h("div", { class: "u-flex-gap10" }, h("h2", { text: tk.subject }), statusPill(tk.status),
          badge(tk.category || ""), badge(tk.priority || ""),
          tk.first_response_at ? badge(t("tickets.first_response_label") + ": " + window.I18N.formatDate(tk.first_response_at), "info") : h("span", null)));
        if (tk.status === "pending") thread.appendChild(h("p", { class: "alert", text: t("tickets.pending_waiting") }));
      }
      (replies || []).forEach((r) => {
        thread.appendChild(h("div", { class: "reply" + (r.is_internal ? " reply-internal" : "") },
          h("strong", { text: r.author_role + (r.is_internal ? " · " + t("tickets.internal_note") : "") }),
          document.createTextNode(" "),
          h("span", { text: r.message })));
      });
      if (!(replies || []).length) thread.appendChild(emptyState("tickets.no_replies", "tickets.no_replies_text"));
    } catch (e) { showErr(e); }
  }
  if (isStaff) {
    try {
      const canned = await api.get("/api/canned-replies");
      cannedSel._list = canned;
      canned.forEach((c) => cannedSel.appendChild(h("option", { value: String(c.id), text: c.title })));
    } catch (e) { /* staff-only, best effort */ }
  }
  await loadThread();
}
