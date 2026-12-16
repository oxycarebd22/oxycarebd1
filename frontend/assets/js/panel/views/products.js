/* Shop products (Shop-1/2): catalog CRUD, variants, collections. */
import { api } from "../api.js";
import { h, tt as t, field, textInput, selectInput, button, pageHeader, confirmDialog, toast, badge, emptyState } from "../components.js";

function numOrNull(v) {
  const s = String(v == null ? "" : v).trim();
  if (s === "") return null;
  const n = parseInt(s, 10);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export async function products(root, params) {
  const sid = params.id;
  const wrap = h("div", null, pageHeader("shop.products_title"));
  const errBox = h("div", { class: "alert alert-error", role: "alert", hidden: "" });
  wrap.appendChild(errBox);
  const showErr = (e) => { errBox.hidden = false; errBox.textContent = e.message || String(e); };
  root.appendChild(wrap);

  const sites = await api.get("/api/sites").catch(() => []);
  const site = (sites || []).find((s) => String(s.id) === String(sid));
  if (!site) { wrap.appendChild(h("div", { class: "alert alert-error", text: t("errors.site_not_found") })); return; }
  if (site.template !== "shop") {
    wrap.appendChild(h("div", { class: "alert alert-warning", text: t("shop.site_not_shop") }));
    return;
  }
  wrap.appendChild(h("p", { class: "muted", text: site.name + " · " + site.subdomain }));

  const mediaRes = await api.get("/api/media").catch(() => []);
  const mediaList = Array.isArray(mediaRes) ? mediaRes : mediaRes.items || [];

  // ---- product form ----
  let editingId = null;
  const nameI = textInput({ id: "sp-name" });
  const priceI = textInput({ id: "sp-price", type: "number", min: "0", value: "0" });
  const compareI = textInput({ id: "sp-compare", type: "number", min: "0", placeholder: "" });
  const stockI = textInput({ id: "sp-stock", type: "number", min: "0" });
  const statusI = selectInput(["draft", "active", "archived"].map((x) => ({ value: x, label: x })));
  const descI = h("textarea", { class: "input", id: "sp-desc", rows: "3" });
  const imgI = selectInput([{ value: "", label: t("editor.prop_none") }]
    .concat(mediaList.map((m) => ({ value: String(m.id), label: m.original_name }))));
  const saveBtn = button(t("shop.add_product"), { onClick: saveProduct });
  const cancelBtn = button(t("common.cancel") || "Cancel", { kind: "ghost", hidden: "", onClick: resetForm });
  const form = h("form", { class: "card card-gap", novalidate: "" },
    h("h2", { text: t("shop.product_form") }),
    field(t("shop.name"), nameI),
    field(t("shop.price"), priceI),
    field(t("shop.compare_at"), compareI),
    field(t("shop.stock"), stockI),
    field(t("shop.status"), statusI),
    field(t("editor.prop_image"), imgI),
    field(t("shop.description"), descI),
    h("div", { class: "u-flex-gap8" }, saveBtn, cancelBtn));
  form.addEventListener("submit", (e) => e.preventDefault());
  wrap.appendChild(form);

  function resetForm() {
    editingId = null;
    [nameI, priceI, compareI, stockI].forEach((el) => { el.value = el === priceI ? "0" : ""; });
    descI.value = ""; statusI.value = "draft"; imgI.value = "";
    saveBtn.textContent = t("shop.add_product");
    cancelBtn.hidden = true;
  }
  async function saveProduct() {
    const body = {
      name: nameI.value.trim(), price_bdt: numOrNull(priceI.value) || 0,
      compare_at_bdt: numOrNull(compareI.value), stock_qty: numOrNull(stockI.value),
      status: statusI.value, description: descI.value,
      image_media_id: imgI.value ? Number(imgI.value) : null,
    };
    if (!body.name) { showErr(new Error(t("shop.name_required"))); return; }
    try {
      if (editingId) await api.put(`/api/sites/${sid}/products/${editingId}`, body);
      else await api.post(`/api/sites/${sid}/products`, body);
      toast(t("editor.saved"), "success");
      resetForm();
      await load();
    } catch (e) { showErr(e); }
  }
  function fillForm(p) {
    editingId = p.id;
    nameI.value = p.name || "";
    priceI.value = String(p.price_bdt || 0);
    compareI.value = p.compare_at_bdt == null ? "" : String(p.compare_at_bdt);
    stockI.value = p.stock_qty == null ? "" : String(p.stock_qty);
    statusI.value = p.status || "draft";
    descI.value = p.description || "";
    imgI.value = p.image_media_id ? String(p.image_media_id) : "";
    saveBtn.textContent = t("shop.save_product");
    cancelBtn.hidden = false;
    nameI.focus();
  }

  // ---- collections ----
  const colHost = h("div", { class: "card card-gap" }, h("h3", { text: t("shop.collections") }));
  wrap.appendChild(colHost);

  // ---- discounts ----
  const discHost = h("div", { class: "card card-gap" }, h("h3", { text: t("discount.title") }));
  wrap.appendChild(discHost);

  // ---- product list ----
  const listHost = h("div", null);
  wrap.appendChild(listHost);

  let collections = [];
  let loadFailed = false;
  async function load() {
    loadFailed = false;
    listHost.replaceChildren(h("h2", { text: t("shop.products_title") }), h("p", { class: "muted", text: t("common.loading") }));
    collections = await api.get(`/api/sites/${sid}/collections`).catch(() => { loadFailed = true; return []; });
    renderCollections();
    await loadDiscounts();
    const prods = await api.get(`/api/sites/${sid}/products`).catch(() => { loadFailed = true; return []; });
    listHost.replaceChildren(h("h2", { text: t("shop.products_title") }));
    if (!prods.length) listHost.appendChild(emptyState("shop.no_products", "shop.no_products_text"));
    prods.forEach((p) => listHost.appendChild(productCard(p)));
    if (loadFailed) {
      errBox.hidden = false;
      errBox.replaceChildren(document.createTextNode(t("errors.generic") + " "),
        button(t("common.retry"), { size: "sm", kind: "ghost", onClick: () => { errBox.hidden = true; load(); } }));
    }
  }

  function renderCollections() {
    colHost.replaceChildren(h("h3", { text: t("shop.collections") }));
    if (!collections.length) colHost.appendChild(h("p", { class: "muted", text: t("shop.no_collections") }));
    collections.forEach((c) => {
      colHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        badge(c.name),
        h("span", { class: "muted", text: (c.product_ids || []).length + "" }),
        button(t("shop.delete_collection"), { size: "sm", kind: "danger", onClick: async () => {
          if (!(await confirmDialog(t("shop.delete_collection") + "?"))) return;
          try { await api.del(`/api/sites/${sid}/collections/${c.id}`); load(); } catch (e) { showErr(e); }
        } })));
    });
    const nameI2 = textInput({ placeholder: t("shop.collection_name") });
    colHost.appendChild(h("div", { class: "u-flex-gap8" }, nameI2,
      button(t("shop.add_collection"), { size: "sm", onClick: async () => {
        if (!nameI2.value.trim()) return;
        try { await api.post(`/api/sites/${sid}/collections`, { name: nameI2.value.trim() }); load(); }
        catch (e) { showErr(e); }
      } })));
  }

  async function loadDiscounts() {
    const rows = await api.get(`/api/sites/${sid}/discounts`).catch(() => { loadFailed = true; return []; });
    discHost.replaceChildren(h("h3", { text: t("discount.title") }));
    if (!rows.length) discHost.appendChild(h("p", { class: "muted", text: t("discount.no_codes") }));
    rows.forEach((d) => {
      discHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        h("strong", { text: d.code }),
        badge(d.kind === "percent" ? d.value + "%" : "৳" + Number(d.value || 0).toLocaleString()),
        h("span", { class: "muted", text: t("discount.used") + ": " + (d.used_count || 0) + (d.max_uses ? "/" + d.max_uses : "") }),
        badge(d.is_active ? t("discount.active") : t("discount.inactive"), d.is_active ? "success" : "warning"),
        button(t("discount.toggle"), { size: "sm", kind: "ghost", onClick: async () => {
          try { await api.put(`/api/sites/${sid}/discounts/${d.id}`, { is_active: !d.is_active }); load(); } catch (e) { showErr(e); }
        } }),
        button(t("common.delete") || "Delete", { size: "sm", kind: "danger", onClick: async () => {
          if (!(await confirmDialog(t("discount.delete") + "?"))) return;
          try { await api.del(`/api/sites/${sid}/discounts/${d.id}`); load(); } catch (e) { showErr(e); }
        } })));
    });
    const codeI = textInput({ placeholder: t("discount.code_placeholder") });
    const kindI = selectInput([{ value: "percent", label: t("discount.percent") }, { value: "fixed", label: t("discount.fixed") }]);
    const valI = textInput({ type: "number", min: "1", placeholder: t("discount.value") });
    const minI = textInput({ type: "number", min: "0", placeholder: t("discount.min_subtotal") });
    discHost.appendChild(h("div", { class: "u-flex-gap8" }, codeI, kindI, valI, minI,
      button(t("discount.add"), { size: "sm", onClick: async () => {
        if (!codeI.value.trim() || !valI.value) return;
        try {
          await api.post(`/api/sites/${sid}/discounts`, {
            code: codeI.value.trim(), kind: kindI.value, value: Number(valI.value),
            min_subtotal_bdt: minI.value === "" ? null : Number(minI.value),
          });
          toast(t("editor.saved"), "success");
          load();
        } catch (e) { showErr(e); }
      } })));
  }

  function productCard(p) {
    const statusKind = p.status === "active" ? "success" : p.status === "archived" ? "danger" : "warning";
    const card = h("article", { class: "card card-gap" },
      h("div", { class: "row" },
        h("div", { class: "grow" },
          h("h3", { class: "u-m0b4", text: p.name }),
          h("p", { class: "muted", text: "৳" + Number(p.price_from_bdt || 0).toLocaleString()
            + " · " + (p.in_stock ? t("shop.in_stock") : t("shop.out_of_stock")) })),
        badge(p.status, statusKind)),
      h("div", { class: "u-flex-gap8" },
        button(t("shop.edit"), { size: "sm", onClick: () => fillForm(p) }),
        p.status === "archived"
          ? button(t("shop.restore_product"), { size: "sm", onClick: async () => {
              try { await api.put(`/api/sites/${sid}/products/${p.id}`, { status: "draft" }); load(); } catch (e) { showErr(e); }
            } })
          : button(t("shop.archive"), { size: "sm", kind: "ghost", onClick: async () => {
              try { await api.del(`/api/sites/${sid}/products/${p.id}`); load(); } catch (e) { showErr(e); }
            } })));

    // variants
    const vHost = h("div", null);
    (p.variants || []).forEach((v) => {
      vHost.appendChild(h("div", { class: "u-flex-gap8 card-gap" },
        h("span", { text: v.name }),
        h("span", { class: "muted", text: "৳" + Number(v.price_bdt == null ? p.price_bdt : v.price_bdt).toLocaleString()
          + " · " + (v.stock_qty == null ? "∞" : v.stock_qty) }),
        button(t("shop.delete_variant"), { size: "sm", kind: "ghost", onClick: async () => {
          try { await api.del(`/api/sites/${sid}/products/${p.id}/variants/${v.id}`); load(); } catch (e) { showErr(e); }
        } })));
    });
    const vName = textInput({ placeholder: t("shop.variant_name") });
    const vPrice = textInput({ type: "number", min: "0", placeholder: t("shop.price") });
    const vStock = textInput({ type: "number", min: "0", placeholder: t("shop.stock") });
    vHost.appendChild(h("div", { class: "u-flex-gap8" },
      h("span", { class: "muted", text: t("shop.variants") + ":" }), vName, vPrice, vStock,
      button(t("shop.add_variant"), { size: "sm", kind: "subtle", onClick: async () => {
        if (!vName.value.trim()) return;
        try {
          await api.post(`/api/sites/${sid}/products/${p.id}/variants`, {
            name: vName.value.trim(), price_bdt: numOrNull(vPrice.value),
            stock_qty: numOrNull(vStock.value),
          });
          load();
        } catch (e) { showErr(e); }
      } })));
    card.appendChild(vHost);

    // collection assign
    if (collections.length) {
      const sel = selectInput(collections.map((c) => ({
        value: String(c.id), label: c.name,
        selected: (p.collection_ids || []).includes(c.id),
      })));
      card.appendChild(h("div", { class: "u-flex-gap8" },
        h("span", { class: "muted", text: t("shop.collections") + ":" }), sel,
        button(t("shop.assign"), { size: "sm", kind: "ghost", onClick: async () => {
          try {
            await api.post(`/api/sites/${sid}/collections/${sel.value}/products`, { product_id: p.id });
            toast(t("editor.saved"), "success"); load();
          } catch (e) { showErr(e); }
        } })));
    }
    return card;
  }

  await load();
}
