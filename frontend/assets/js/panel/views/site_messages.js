/* Site inbox (Phase 4.1/4.2): appointment + waitlist submissions from a
   published site's lead forms. List + kind filter + read/done + CSV export. */
import { api, download } from "../api.js";
import { h, tt as t, selectInput, button, pageHeader, badge, emptyState, toast } from "../components.js";

const STATUS_KIND = { new: "warning", read: "info", done: "success" };

export async function siteMessages(root, params) {
  const sid = params.id;
  const wrap = h("div", null, pageHeader("leads.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  root.appendChild(wrap);

  const sites = await api.get("/api/sites").catch(() => []);
  const site = (sites || []).find((s) => String(s.id) === String(sid));
  if (!site) { wrap.appendChild(h("div", { class: "alert alert-error", text: t("errors.site_not_found") })); return; }
  wrap.appendChild(h("p", { class: "muted", text: site.name + " · " + site.subdomain }));

  const kindSel = selectInput([
    { value: "", label: t("leads.all_kinds") },
    { value: "appointment", label: t("leads.kind_appointment") },
    { value: "waitlist", label: t("leads.kind_waitlist") },
  ]);
  const host = h("div", null);
  const exportBtn = button(t("leads.export_csv"), { size: "sm", kind: "ghost", onClick: async () => {
    try {
      const q = kindSel.value ? `?kind=${kindSel.value}` : "";
      await download(`/api/sites/${sid}/messages/export.csv${q}`, "site-messages.csv");
    } catch (e) { showErr(e); }
  } });
  wrap.append(h("div", { class: "u-flex-gap8" }, kindSel, exportBtn), host);
  kindSel.addEventListener("change", () => load());

  async function load() {
    const q = kindSel.value ? `?kind=${kindSel.value}` : "";
    const rows = await api.get(`/api/sites/${sid}/messages${q}`).catch((e) => { showErr(e); return []; });
    host.replaceChildren();
    if (!rows.length) { host.appendChild(emptyState("leads.empty", "leads.empty_text")); return; }
    rows.forEach((m) => host.appendChild(messageCard(m)));
  }

  function messageCard(m) {
    const actions = h("div", { class: "u-flex-gap8" });
    if (m.status !== "read") {
      actions.appendChild(button(t("leads.mark_read"), { size: "sm", kind: "subtle", onClick: async () => {
        try { await api.patch(`/api/sites/${sid}/messages/${m.id}`, { status: "read" }); toast(t("editor.saved"), "success"); load(); }
        catch (e) { showErr(e); }
      } }));
    }
    if (m.status !== "done") {
      actions.appendChild(button(t("leads.mark_done"), { size: "sm", kind: "subtle", onClick: async () => {
        try { await api.patch(`/api/sites/${sid}/messages/${m.id}`, { status: "done" }); toast(t("editor.saved"), "success"); load(); }
        catch (e) { showErr(e); }
      } }));
    }
    const meta = [m.email, m.phone, m.preferred_at,
      m.created_at ? window.I18N.formatDate(m.created_at) : ""].filter(Boolean).join(" · ");
    return h("article", { class: "card card-gap" },
      h("div", { class: "row" },
        h("div", { class: "grow" },
          h("h3", { class: "u-m0b4", text: t("leads.kind_" + m.kind) + " — " + (m.name || m.email) }),
          h("p", { class: "muted", text: meta })),
        badge(t("leads.st_" + m.status), STATUS_KIND[m.status] || "")),
      m.message ? h("p", { text: m.message }) : h("span", null),
      actions);
  }

  await load();
}
