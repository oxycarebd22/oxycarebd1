import { api } from "../api.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, statusPill, emptyState, confirmDialog, toast, badge } from "../components.js";
import { navigate } from "../router.js";

const TEMPLATES = ["business", "portfolio", "shop", "landing"];

export async function sites(root) {
  const wrap = h("div", null, pageHeader("panel.my_sites"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  function showErr(e) {
    errBox.hidden = false;
    errBox.replaceChildren(document.createTextNode(e.message || String(e)), document.createTextNode(" "),
      button(t("common.retry"), { size: "sm", kind: "ghost", onClick: () => { errBox.hidden = true; loadList(); } }));
  }

  const [mediaRes, exportRes] = await Promise.all([
    api.get("/api/media").catch(() => []),
    api.get("/api/me/export").catch(() => ({ sites: [] })),
  ]);
  const mediaList = Array.isArray(mediaRes) ? mediaRes : mediaRes.items || [];

  const nameI = textInput({ id: "cs-name", required: "", autocomplete: "off" });
  const subI = textInput({ id: "cs-subdomain", required: "" });
  const tplI = selectInput(TEMPLATES.map((x) => ({ value: x, label: t("templates." + x + "_name") })));
  tplI.id = "cs-template";
  const tplPreview = h("iframe", { class: "preview-frame tpl-thumb card-gap", src: "/templates/business/preview", title: t("editor.preview"), loading: "lazy", sandbox: "allow-same-origin" });
  tplI.addEventListener("change", () => { tplPreview.setAttribute("src", "/templates/" + tplI.value + "/preview"); });
  const titleI = textInput({ id: "cs-title" });
  const heroI = textInput({ id: "cs-hero" });
  const colorI = textInput({ id: "cs-color", type: "color", value: "#2563eb" });
  const langI = selectInput([{ value: "en", label: "English" }, { value: "bn-mix", label: "বাংলা (Banglish)" }]);
  langI.id = "cs-lang";
  const imgI = selectInput([{ value: "", label: t("editor.no_hero_image") }]
    .concat(mediaList.map((m) => ({ value: String(m.id), label: m.original_name }))));
  imgI.id = "cs-image";

  const form = h("form", { id: "create-site-form", class: "card card-gap", novalidate: "" },
    h("h2", { text: t("panel.create_site") }),
    field(t("auth.name_label"), nameI),
    field(t("editor.title"), subI),
    field(t("editor.templates_gallery"), tplI),
    tplPreview,
    field(t("editor.title"), titleI),
    field(t("editor.tab_editor") + " — hero_text", heroI),
    field(t("editor.hero_image"), imgI),
    field("Color", colorI),
    field(t("settings.language"), langI),
    h("div", { class: "alert alert-error", id: "create-site-error", role: "alert", hidden: "" }),
    button(t("panel.create_site"), { type: "submit", id: "create-site-btn" }));
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = form.querySelector("#create-site-error");
    errEl.hidden = true;
    try {
      await api.post("/api/sites", {
        name: nameI.value.trim(), subdomain: subI.value.trim(), template: tplI.value,
        title: titleI.value, hero_text: heroI.value, color: colorI.value,
        hero_image_id: imgI.value ? Number(imgI.value) : null, source_lang: langI.value,
      });
      toast(t("editor.saved"), "success");
      form.reset();
      tplPreview.setAttribute("src", "/templates/" + tplI.value + "/preview");
      colorI.value = "#2563eb";
      loadList();
    } catch (err) { errEl.hidden = false; errEl.textContent = err.message; }
  });
  wrap.appendChild(form);

  const listHost = h("div", null, h("h2", { text: t("panel.my_sites") }));
  const deletedHost = h("div", null);
  wrap.append(listHost, deletedHost);
  root.appendChild(wrap);

  async function loadList() {
    listHost.replaceChildren(h("h2", { text: t("panel.my_sites") }), h("p", { class: "muted", text: t("common.loading") }));
    try {
      const items = await api.get("/api/sites");
      listHost.replaceChildren(h("h2", { text: t("panel.my_sites") }));
      if (!items.length) listHost.appendChild(emptyState("panel.no_sites_yet", "panel.empty_sites_text"));
      items.forEach((s) => listHost.appendChild(siteCard(s)));
    } catch (e) { showErr(e); }
    try {
      const exp = await api.get("/api/me/export");
      const deleted = (exp.sites || []).filter((s) => s.deleted_at);
      deletedHost.replaceChildren();
      if (deleted.length) {
        deletedHost.appendChild(h("h2", { text: t("editor.delete_site") }));
        deleted.forEach((s) => {
          deletedHost.appendChild(h("div", { class: "card card-gap u-flex-gap10" },
            h("strong", { text: s.name }), statusPill("deleted"),
            button(t("editor.restore_site"), { size: "sm", onClick: async () => {
              try { await api.post(`/api/sites/${s.id}/restore`, {}); toast(t("editor.saved"), "success"); loadList(); }
              catch (err) { showErr(err); }
            } })));
        });
      }
    } catch (e) { /* export is best-effort for trash list */ }
  }

  function siteCard(s) {
    const actions = h("div", { class: "u-flex-gap8" },
      button(t("editor.tab_editor"), { size: "sm", onClick: () => navigate(`#/sites/${s.id}/editor`) }));
    if (s.template === "shop") {
      actions.appendChild(button(t("shop.products_title"), { size: "sm", kind: "subtle", onClick: () => navigate(`#/sites/${s.id}/products`) }));
      actions.appendChild(button(t("shop.orders_title"), { size: "sm", kind: "subtle", onClick: () => navigate(`#/sites/${s.id}/orders`) }));
    }
    actions.appendChild(button(t("blog.title"), { size: "sm", kind: "subtle", onClick: () => navigate(`#/sites/${s.id}/posts`) }));
    actions.appendChild(button(t("leads.title"), { size: "sm", kind: "subtle", onClick: () => navigate(`#/sites/${s.id}/messages`) }));
    if (s.has_unpublished_changes) actions.appendChild(h("span", { class: "badge badge-warning", text: t("editor.unpublished_changes") }));
    if (s.status === "published") {
      const live = h("a", { class: "btn btn-ghost btn-sm", href: s.url, target: "_blank", rel: "noopener", text: t("common.view_site") || "View site" });
      actions.appendChild(live);
      actions.appendChild(button(t("common.unpublish") || "Unpublish", { size: "sm", kind: "subtle", onClick: async () => {
        try { await api.post(`/api/sites/${s.id}/unpublish`, {}); loadList(); } catch (err) { showErr(err); }
      } }));
    } else if (s.status !== "suspended") {
      actions.appendChild(button(t("editor.publish_changes"), { size: "sm", onClick: async () => {
        try { await api.post(`/api/sites/${s.id}/publish`, {}); toast(t("notifications.site_published"), "success"); loadList(); }
        catch (err) { showErr(err); }
      } }));
    }
    actions.appendChild(button(t("common.delete"), { size: "sm", kind: "danger", onClick: async () => {
      if (!(await confirmDialog(t("editor.delete_site") + "? " + s.subdomain))) return;
      try { await api.del(`/api/sites/${s.id}`); loadList(); } catch (err) { showErr(err); }
    } }));
    return h("article", { class: "card site-card", dataset: { tpl: s.template || "business" } },
      h("div", { class: "row" },
        h("div", { class: "grow" },
          h("h3", { class: "u-m0b4", text: s.name }),
          h("p", { class: "muted" }, s.subdomain + " · " + (s.title || ""))),
        badge(t("templates." + (s.template || "business") + "_name")),
        statusPill(s.status)),
      actions);
  }

  await loadList();
}
