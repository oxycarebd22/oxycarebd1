import { api } from "../api.js";
import { store } from "../store.js";
import { h, tt as t, button, pageHeader, confirmDialog, toast, meterBar, field, textInput } from "../components.js";

const ACCEPT = { "image/png": [".png"], "image/jpeg": [".jpg", ".jpeg"], "image/gif": [".gif"], "image/webp": [".webp"] };

function extOf(name) {
  const m = /\.([a-z0-9]+)$/i.exec(name || "");
  return m ? "." + m[1].toLowerCase() : "";
}

export async function media(root) {
  const wrap = h("div", null, pageHeader("media.title"));
  const usageHost = h("div", null);
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.append(usageHost, errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };

  const fileInput = h("input", { type: "file", accept: ".png,.jpg,.jpeg,.gif,.webp", multiple: "", class: "sr-only", id: "media-file-input", "aria-label": t("media.upload") });
  const drop = h("div", { class: "dropzone", tabindex: 0, role: "button", "aria-label": t("media.drag_drop") },
    h("p", { text: t("media.drag_drop") }), fileInput,
    button(t("media.upload"), { size: "sm", onClick: (e) => { e.stopPropagation(); fileInput.click(); } }));
  drop.addEventListener("click", () => fileInput.click());
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); fileInput.click(); } });
  ["dragenter", "dragover"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("dragging"); }));
  ["dragleave", "drop"].forEach((ev) => drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("dragging"); }));
  drop.addEventListener("drop", (e) => { handleFiles(e.dataTransfer.files); });
  fileInput.addEventListener("change", () => { handleFiles(fileInput.files); fileInput.value = ""; });

  const progressHost = h("div", null);
  const toolbar = h("div", { class: "u-flex-gap8 u-mt8" });
  let layout = localStorage.getItem("oxy_media_layout") || "grid";
  const gridBtn = button(t("media.grid_view"), { size: "sm", kind: layout === "grid" ? "" : "ghost" });
  const listBtn = button(t("media.list_view"), { size: "sm", kind: layout === "list" ? "" : "ghost" });
  gridBtn.addEventListener("click", () => { layout = "grid"; localStorage.setItem("oxy_media_layout", layout); renderList(); });
  listBtn.addEventListener("click", () => { layout = "list"; localStorage.setItem("oxy_media_layout", layout); renderList(); });
  const bulkBtn = button(t("media.bulk_delete"), { kind: "danger", size: "sm" });
  toolbar.append(gridBtn, listBtn, bulkBtn);
  const listHost = h("div", null);
  wrap.append(drop, progressHost, toolbar, listHost);
  root.appendChild(wrap);

  let items = [];
  let sites = [];
  const selected = new Set();

  async function loadUsage() {
    try {
      const u = await api.get("/api/me/usage");
      usageHost.replaceChildren(h("div", { class: "card card-gap" },
        h("strong", { text: t("media.usage") + ": " + u.storage_mb.used + " / " + u.storage_mb.limit + " MB" }),
        meterBar(u.storage_mb.used, u.storage_mb.limit),
        u.storage_mb.limit > 0 && u.storage_mb.used / u.storage_mb.limit >= 0.95
          ? h("p", { class: "alert alert-error", text: t("media.usage_95") })
          : u.storage_mb.limit > 0 && u.storage_mb.used / u.storage_mb.limit >= 0.8
            ? h("p", { class: "alert alert-warning", text: t("media.usage_80") }) : h("span", null)));
    } catch (e) { /* best effort */ }
  }

  async function load() {
    try {
      const [m, s] = await Promise.all([api.get("/api/media"), api.get("/api/sites").catch(() => [])]);
      items = Array.isArray(m) ? m : m.items || [];
      sites = Array.isArray(s) ? s : [];
      renderList();
      loadUsage();
    } catch (e) { showErr(e); }
  }

  function isHero(m) { return sites.some((s) => String(s.hero_image_id) === String(m.id)); }

  function renderList() {
    gridBtn.className = "btn btn-sm" + (layout === "grid" ? "" : " btn-ghost");
    listBtn.className = "btn btn-sm" + (layout === "list" ? "" : " btn-ghost");
    listHost.replaceChildren();
    if (!items.length) {
      listHost.appendChild(h("div", { class: "empty" }, h("h3", { text: t("media.title") }), h("p", { text: t("media.drag_drop") })));
      return;
    }
    const host = h("div", { class: layout === "grid" ? "media-grid" : "media-list" });
    items.forEach((m) => host.appendChild(mediaCard(m)));
    listHost.appendChild(host);
  }

  function mediaCard(m) {
    const hero = isHero(m);
    const img = h("img", { src: m.thumb_url || m.url, alt: m.alt_text || m.original_name, loading: "lazy" });
    const cb = h("input", { type: "checkbox", "aria-label": t("common.select_row") || m.original_name });
    if (selected.has(m.id)) cb.checked = true;
    cb.addEventListener("change", () => { if (cb.checked) selected.add(m.id); else selected.delete(m.id); });
    const altI = textInput({ value: m.alt_text || "", placeholder: t("media.alt_text"), "aria-label": t("media.alt_text") });
    const card = h("article", { class: "card media-item" },
      h("label", { class: "u-flex-gap8" }, cb, h("span", { text: m.original_name })),
      img,
      hero ? h("p", { class: "badge badge-warning", text: t("media.in_use_count") + ": " + t("media.hero_warning") }) : h("span", null),
      field(t("media.alt_text"), altI),
      h("div", { class: "u-flex-gap8" },
        button(t("media.save_alt"), { size: "sm", onClick: async () => {
          try { await api.put(`/api/media/${m.id}`, { alt_text: altI.value }); m.alt_text = altI.value; img.alt = altI.value; toast(t("editor.saved"), "success"); }
          catch (e) { showErr(e); }
        } }),
        button(t("common.delete"), { size: "sm", kind: "danger", onClick: async () => {
          if (hero && !(await confirmDialog(t("media.hero_warning")))) return;
          if (!hero && !(await confirmDialog(t("common.confirm_delete") || t("common.delete") + " " + m.original_name + "?"))) return;
          try { await api.del(`/api/media/${m.id}`); selected.delete(m.id); load(); } catch (e) { showErr(e); }
        } })));
    return card;
  }

  bulkBtn.addEventListener("click", async () => {
    if (!selected.size) return;
    const heroSel = items.filter((m) => selected.has(m.id) && isHero(m));
    if (heroSel.length && !(await confirmDialog(t("media.hero_warning")))) return;
    if (!(await confirmDialog(t("media.bulk_delete") + " (" + selected.size + ")?"))) return;
    try {
      for (const id of [...selected]) await api.del(`/api/media/${id}`);
      selected.clear();
      load();
    } catch (e) { showErr(e); }
  });

  function validateFile(f) {
    const ext = extOf(f.name);
    const ok = Object.values(ACCEPT).some((exts) => exts.includes(ext));
    if (!ok) return t("media.type_error");
    if (f.size === 0) return t("errors.empty_file");
    return null;
  }

  function uploadOne(f) {
    return new Promise((resolve, reject) => {
      const fd = new FormData();
      fd.append("file", f);
      const xhr = new XMLHttpRequest();
      const row = h("div", { class: "u-flex-gap10" }, h("span", { text: f.name }), h("progress", { max: 100, value: 0 }));
      progressHost.appendChild(row);
      const bar = row.querySelector("progress");
      xhr.upload.addEventListener("progress", (e) => { if (e.lengthComputable) bar.value = Math.round((e.loaded / e.total) * 100); });
      xhr.addEventListener("load", () => {
        row.remove();
        if (xhr.status >= 200 && xhr.status < 300) resolve();
        else {
          let msg = "Upload failed";
          try { msg = JSON.parse(xhr.responseText).detail || msg; } catch (e) { /* keep */ }
          reject(new Error(msg));
        }
      });
      xhr.addEventListener("error", () => { row.remove(); reject(new Error("Upload failed")); });
      xhr.open("POST", location.origin + "/api/media");
      xhr.withCredentials = true;
      if (store.tokenValue()) xhr.setRequestHeader("Authorization", "Bearer " + store.tokenValue());
      xhr.setRequestHeader("X-Alt-Text", "");
      xhr.send(fd);
    });
  }

  async function handleFiles(fileList) {
    errBox.hidden = true;
    const files = Array.from(fileList || []);
    for (const f of files) {
      const err = validateFile(f);
      if (err) { showErr(new Error(err + " (" + f.name + ")")); continue; }
      try { await uploadOne(f); } catch (e) { showErr(e); }
    }
    load();
  }

  await load();
}
