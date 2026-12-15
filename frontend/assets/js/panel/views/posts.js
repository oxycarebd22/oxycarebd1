/* Blog posts (CMS-lite): CRUD for site posts. */
import { api } from "../api.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, confirmDialog, toast, badge, emptyState } from "../components.js";

export async function posts(root, params) {
  const sid = params.id;
  const wrap = h("div", null, pageHeader("blog.title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  root.appendChild(wrap);

  const sites = await api.get("/api/sites").catch(() => []);
  const site = (sites || []).find((s) => String(s.id) === String(sid));
  if (!site) { wrap.appendChild(h("div", { class: "alert alert-error", text: t("errors.site_not_found") })); return; }
  wrap.appendChild(h("p", { class: "muted", text: site.name + " · " + site.subdomain }));

  const mediaRes = await api.get("/api/media").catch(() => []);
  const mediaList = Array.isArray(mediaRes) ? mediaRes : mediaRes.items || [];

  let editingId = null;
  const titleI = textInput({ id: "bp-title" });
  const slugI = textInput({ id: "bp-slug", placeholder: t("blog.slug_placeholder") });
  const bodyI = h("textarea", { class: "input", id: "bp-body", rows: "8" });
  const coverI = selectInput([{ value: "", label: t("editor.prop_none") }]
    .concat(mediaList.map((m) => ({ value: String(m.id), label: m.original_name }))));
  const statusI = selectInput(["draft", "published"].map((x) => ({ value: x, label: t("blog.st_" + x) })));
  const saveBtn = button(t("blog.add_post"), { onClick: savePost });
  const cancelBtn = button(t("common.cancel") || "Cancel", { kind: "ghost", hidden: "", onClick: resetForm });
  const form = h("form", { class: "card card-gap", novalidate: "" },
    h("h2", { text: t("blog.form_title") }),
    field(t("blog.post_title"), titleI),
    field(t("blog.slug"), slugI),
    field(t("blog.body"), bodyI),
    field(t("blog.cover"), coverI),
    field(t("shop.status"), statusI),
    h("div", { class: "u-flex-gap8" }, saveBtn, cancelBtn));
  form.addEventListener("submit", (e) => e.preventDefault());
  wrap.appendChild(form);

  const listHost = h("div", null);
  wrap.appendChild(listHost);

  function resetForm() {
    editingId = null;
    titleI.value = ""; slugI.value = ""; bodyI.value = "";
    coverI.value = ""; statusI.value = "draft";
    saveBtn.textContent = t("blog.add_post");
    cancelBtn.hidden = true;
  }

  async function savePost() {
    const body = {
      title: titleI.value.trim(),
      slug: slugI.value.trim() || null,
      body: bodyI.value,
      cover_media_id: coverI.value ? Number(coverI.value) : null,
      status: statusI.value,
    };
    if (!body.title) { showErr(new Error(t("blog.title_required"))); return; }
    try {
      if (editingId) await api.put(`/api/sites/${sid}/posts/${editingId}`, body);
      else await api.post(`/api/sites/${sid}/posts`, body);
      toast(t("editor.saved"), "success");
      resetForm();
      await load();
    } catch (e) { showErr(e); }
  }

  function fillForm(p) {
    editingId = p.id;
    titleI.value = p.title || "";
    slugI.value = p.slug || "";
    bodyI.value = p.body || "";
    coverI.value = p.cover_media_id ? String(p.cover_media_id) : "";
    statusI.value = p.status || "draft";
    saveBtn.textContent = t("blog.save_post");
    cancelBtn.hidden = false;
    titleI.focus();
  }

  async function load() {
    const rows = await api.get(`/api/sites/${sid}/posts`).catch((e) => { showErr(e); return []; });
    listHost.replaceChildren(h("h2", { text: t("blog.posts") }));
    if (!rows.length) { listHost.appendChild(emptyState("blog.no_posts", "blog.no_posts_text")); return; }
    rows.forEach((p) => listHost.appendChild(postCard(p)));
  }

  function postCard(p) {
    const statusKind = p.status === "published" ? "success" : "warning";
    const actions = h("div", { class: "u-flex-gap8" },
      button(t("shop.edit"), { size: "sm", onClick: () => fillForm(p) }),
      button(t("common.delete") || "Delete", { size: "sm", kind: "danger", onClick: async () => {
        if (!(await confirmDialog(t("blog.delete_post") + "?"))) return;
        try { await api.del(`/api/sites/${sid}/posts/${p.id}`); toast(t("editor.saved"), "success"); load(); }
        catch (e) { showErr(e); }
      } }));
    if (p.url && site.status === "published") {
      actions.appendChild(h("a", { class: "btn btn-ghost btn-sm", href: `/site/${site.subdomain}/${p.url}`, target: "_blank", rel: "noopener", text: t("common.view_site") || "View" }));
    }
    return h("article", { class: "card card-gap" },
      h("div", { class: "row" },
        h("div", { class: "grow" },
          h("h3", { class: "u-m0b4", text: p.title }),
          h("p", { class: "muted", text: (p.slug || "") + (p.excerpt ? " · " + p.excerpt : "") })),
        badge(t("blog.st_" + p.status), statusKind)),
      actions);
  }

  await load();
}
