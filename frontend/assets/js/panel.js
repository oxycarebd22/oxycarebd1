/* OxyCare BD control panel. All dynamic strings via t() + textContent. */
(function () {
  "use strict";
  var h = window.UI.h;
  var t = window.t;
  var MEM_TOKEN = "";  // access token in memory only (Wave 2, D4)
  var state = { me: null, sites: [], media: [], plans: [], tickets: [], view: "overview", editorOther: null };

  var VIEW_TITLES = {
    overview: "panel.overview", sites: "panel.my_sites", media: "panel.media",
    billing: "panel.plans_billing", invoices: "panel.invoices",
    support: "panel.support", admin: "admin.admin_title", staff: "admin.employees_title"
  };
  var TEMPLATES = ["business", "portfolio", "shop", "landing"];
  var LOADERS = {};

  function $(id) { return document.getElementById(id); }
  function token() { return MEM_TOKEN; }
  function setToken(v) { MEM_TOKEN = v || ""; }
  function isStaff() { return state.me && ["employee", "admin", "super_admin"].indexOf(state.me.role) >= 0; }
  function isAdmin() { return state.me && ["admin", "super_admin"].indexOf(state.me.role) >= 0; }

  function detailText(data) {
    if (!data) return "";
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail.map(function (d) { return (d && (d.msg || d.loc)) || ""; }).filter(Boolean).join("; ");
    }
    return data.error || data.message || "";
  }

  function refreshOnce() {
    return fetch(location.origin + "/api/auth/refresh", { method: "POST", credentials: "same-origin" })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (data) { if (data && data.token) { setToken(data.token); return true; } return false; })
      .catch(function () { return false; });
  }
  function api(path, opts) {
    opts = opts || {};
    var headers = {};
    if (!opts.form) headers["Content-Type"] = "application/json";
    if (token()) headers["Authorization"] = "Bearer " + token();
    return fetch(location.origin + path, {
      method: opts.method || "GET",
      credentials: "same-origin",
      headers: headers,
      body: opts.form ? opts.body : (opts.body != null ? JSON.stringify(opts.body) : undefined)
    }).then(function (r) {
      return r.text().then(function (txt) {
        var data = null;
        try { data = txt ? JSON.parse(txt) : null; } catch (e) { data = null; }
        if (!r.ok) {
          if (r.status === 401 && !opts._retried && path.indexOf("/api/auth/") !== 0) {
            return refreshOnce().then(function (ok) {
              if (ok) return api(path, Object.assign({}, opts, { _retried: true }));
              var err = new Error(window.I18N.translateServerError(detailText(data)));
              err.status = r.status;
              throw err;
            });
          }
          var err = new Error(window.I18N.translateServerError(detailText(data)));
          err.status = r.status;
          err.code = data && data.code;
          throw err;
        }
        return data;
      });
    });
  }
  function completeLogin(r) {
    if (r && r.mfa_token) {
      var code = window.prompt(t("security.enter_code"));  // interim (Wave 4: dedicated MFA view)
      if (!code) return Promise.reject(new Error(t("errors.generic")));
      return api("/api/auth/mfa", { method: "POST", body: { code: code, mfa_token: r.mfa_token } })
        .then(function (r2) { setToken(r2.token); return afterLogin(); });
    }
    if (r && r.mfa_enroll_required) {
      setToken(r.token);
      return afterLogin();  // limited token reaches only 2FA enrol endpoints (Wave 4 UI)
    }
    setToken(r.token);
    return afterLogin();
  }

  function showFormError(boxId, err) {
    var box = $(boxId);
    if (!box) return;
    box.textContent = err && err.message ? err.message : t("errors.generic");
    box.hidden = false;
  }
  function hideFormError(boxId) { var b = $(boxId); if (b) { b.hidden = true; b.textContent = ""; } }

  function storageLabel(mb) {
    if (mb == null) return "—";
    if (mb >= 1024) return (Math.round((mb / 1024) * 10) / 10) + " GB";
    return mb + " MB";
  }
  function pct(used, limit) {
    if (!limit) return 0;
    return Math.min(100, Math.round((used / limit) * 100));
  }
  function statusBadge(status) {
    var key = { draft: "editor.status_draft", published: "editor.status_published", suspended: "editor.status_suspended" }[status];
    var cls = status === "published" ? "badge-success" : (status === "suspended" ? "badge-danger" : "badge-warning");
    return h("span", { class: "badge " + cls, text: key ? t(key) : status });
  }
  function emptyState(titleKey, textKey, btnText, btnId) {
    var kids = [h("h3", { text: t(titleKey) })];
    if (textKey) kids.push(h("p", { text: t(textKey) }));
    if (btnText) kids.push(h("button", { type: "button", class: "btn", id: btnId || "", text: btnText }));
    return h("div", { class: "empty card" }, kids);
  }
  function statCard(label, big, extra) {
    return h("div", { class: "card stat" }, h("div", { class: "big", text: String(big) }), h("div", { text: label }), extra || null);
  }
  function meter(used, limit) {
    return h("div", { class: "meter" }, h("i", { class: "meter-w" + Math.round(pct(used, limit) / 10) * 10 }));
  }

  /* ---------- auth ---------- */
  function showAuth(mode) {
    $("auth-screen").hidden = false;
    $("panel-shell").hidden = true;
    $("bottom-nav").hidden = true;
    var login = $("login-card"), signup = $("signup");
    if (mode === "register") { login.hidden = true; signup.hidden = false; }
    else { login.hidden = false; signup.hidden = true; }
  }
  function showPanel() {
    $("auth-screen").hidden = true;
    $("panel-shell").hidden = false;
    $("bottom-nav").hidden = false;
  }
  function wantRegister() {
    var q = new URLSearchParams(location.search);
    return q.get("mode") === "register" || location.hash === "#signup";
  }
  function afterLogin() {
    showPanel();
    return api("/api/auth/me").then(function (me) {
      state.me = me;
      $("me-chip").textContent = me.email + " · " + (me.plan_name || "");
      $("admin-group").hidden = !isAdmin();
      $("staff-group").hidden = !isStaff();
      showView(state.view || "overview");
      return me;
    });
  }
  function doLogout() {
    setToken("");
    state.me = null;
    fetch(location.origin + "/api/auth/logout", { method: "POST", credentials: "same-origin" }).catch(function () {});
    showAuth("login");
  }

  /* ---------- navigation ---------- */
  function showView(name) {
    state.view = name;
    document.querySelectorAll(".view").forEach(function (el) { el.classList.remove("active"); });
    var view = $("view-" + name);
    if (view) view.classList.add("active");
    document.querySelectorAll("[data-view]").forEach(function (b) {
      b.classList.toggle("active", b.getAttribute("data-view") === name);
    });
    $("view-title").textContent = t(VIEW_TITLES[name] || "panel.overview");
    window.I18N.apply(document);
    var loader = LOADERS[name];
    if (loader) loader().catch(function (e) { window.UI.toast(e.message, "error"); });
  }

  /* ---------- overview ---------- */
  LOADERS.overview = function () {
    return api("/api/auth/me").then(function (me) {
      state.me = me;
      $("overview-welcome").textContent = t("panel.welcome_back", { name: me.name });
      var wrap = $("overview-stats");
      wrap.replaceChildren();
      var planKids = [
        h("div", { class: "big", text: me.plan_name || "—" }),
        h("div", { text: t("panel.your_plan") }),
        meter(me.sites_used, me.max_sites),
        h("div", { text: t("panel.sites_used", { used: me.sites_used, limit: me.max_sites == null ? "—" : me.max_sites }) }),
        meter(me.storage_used_mb, me.storage_mb),
        h("div", { text: t("panel.storage_used", { used: storageLabel(me.storage_used_mb), limit: storageLabel(me.storage_mb) }) })
      ];
      wrap.appendChild(h("div", { class: "card stat" }, planKids));
      wrap.appendChild(statCard(t("panel.my_sites"), me.sites_used));
      wrap.appendChild(statCard(t("panel.media"), me.media_count || 0));
    });
  };

  /* ---------- sites ---------- */
  function fillTemplateSelect(select) {
    select.replaceChildren();
    TEMPLATES.forEach(function (k) {
      select.appendChild(h("option", { value: k, text: t("templates." + k + "_name") }));
    });
  }
  function fillImageSelect(select, selectedId) {
    select.replaceChildren();
    select.appendChild(h("option", { value: "", text: t("editor.no_image") }));
    state.media.forEach(function (m) {
      var opt = h("option", { value: String(m.id), text: m.original_name || ("#" + m.id) });
      if (selectedId && String(m.id) === String(selectedId)) opt.selected = true;
      select.appendChild(opt);
    });
  }
  function parseTranslations(site) {
    try { var d = JSON.parse(site.translations || "{}"); return d && typeof d === "object" ? d : {}; }
    catch (e) { return {}; }
  }
  function otherEntry(site) {
    var src = site.source_lang === "bn-mix" || site.source_lang === "bn" ? "bn-mix" : "en";
    var other = src === "en" ? "bn-mix" : "en";
    var trans = parseTranslations(site);
    return { src: src, other: other, entry: trans[other] || trans[other === "bn-mix" ? "bn" : other] || {} };
  }

  LOADERS.sites = function () {
    var list = $("sites-list");
    window.UI.skeletonInto(list, 3);
    return Promise.all([api("/api/sites"), api("/api/media")]).then(function (res) {
      state.sites = res[0]; state.media = res[1];
      fillImageSelect($("cs-image"), null);
      renderSites();
    });
  };

  function renderSites() {
    var list = $("sites-list");
    list.replaceChildren();
    if (!state.sites.length) {
      var empty = emptyState("panel.no_sites_yet", "panel.empty_sites_text", t("panel.create_site"), "empty-create-btn");
      var b = empty.querySelector("button");
      if (b) b.addEventListener("click", function () { $("cs-name").focus(); });
      list.appendChild(empty);
      return;
    }
    state.sites.forEach(function (s) {
      var rowBtns = [];
      var editBtn = h("button", { type: "button", class: "btn btn-subtle btn-sm", text: t("editor.edit_site") });
      editBtn.addEventListener("click", function () { openEditor(s); });
      rowBtns.push(editBtn);
      if (s.status === "published") {
        rowBtns.push(h("a", { class: "btn btn-ghost btn-sm", href: s.url, target: "_blank", rel: "noopener", text: t("editor.view_site") }));
        var unBtn = h("button", { type: "button", class: "btn btn-ghost btn-sm", text: t("editor.unpublish_button") });
        unBtn.addEventListener("click", function () {
          window.UI.confirm(t("editor.unpublish_confirm"), t("editor.unpublish_button")).then(function (ok) {
            if (!ok) return;
            window.UI.setLoading(unBtn, true);
            api("/api/sites/" + s.id + "/unpublish", { method: "POST", body: {} })
              .then(function () { window.UI.toast(t("editor.unpublish_success"), "success"); return LOADERS.sites(); })
              .catch(function (e) { window.UI.toast(e.message, "error"); })
              .then(function () { window.UI.setLoading(unBtn, false); });
          });
        });
        rowBtns.push(unBtn);
      } else if (s.status !== "suspended") {
        var pubBtn = h("button", { type: "button", class: "btn btn-sm", text: t("editor.publish_button") });
        pubBtn.addEventListener("click", function () {
          window.UI.setLoading(pubBtn, true);
          api("/api/sites/" + s.id + "/publish", { method: "POST", body: {} })
            .then(function () { window.UI.toast(t("editor.publish_success"), "success"); return LOADERS.sites(); })
            .catch(function (e) { window.UI.toast(e.message, "error"); })
            .then(function () { window.UI.setLoading(pubBtn, false); });
        });
        rowBtns.push(pubBtn);
      }
      var card = h("article", { class: "card site-card" },
        h("div", { class: "row" },
          h("div", { class: "grow" },
            h("h3", { class: "u-m0b4", text: s.name }),
            h("div", { text: s.subdomain }),
            h("div", { text: s.title || "" })),
          statusBadge(s.status),
          h("div", { class: "row" }, rowBtns)));
      list.appendChild(card);
    });
  }

  function openEditor(site) {
    $("ed-id").value = site.id;
    $("ed-name").value = site.name || "";
    $("ed-template").value = site.template || "business";
    $("ed-title").value = site.title || "";
    $("ed-hero").value = site.hero_text || "";
    $("ed-color").value = /^#[0-9a-fA-F]{6}$/.test(site.color || "") ? site.color : "#2563eb";
    $("ed-lang").value = site.source_lang === "en" ? "en" : "bn-mix";
    fillImageSelect($("ed-image"), site.hero_image_id);
    var info = otherEntry(site);
    $("ed-other-title").value = info.entry.title || "";
    $("ed-other-hero").value = info.entry.hero_text || "";
    state.editorOther = { title: info.entry.title || "", hero: info.entry.hero_text || "", other: info.other };
    $("editor-auto-note").textContent = site.auto_translate ? t("editor.auto_on_note") : t("editor.auto_off_note");
    var form = $("editor-form");
    form.hidden = false;
    form.scrollIntoView({ behavior: "smooth", block: "start" });
    $("ed-name").focus();
  }
  /* ---------- media ---------- */
  LOADERS.media = function () {
    var list = $("media-list");
    window.UI.skeletonInto(list, 3);
    return api("/api/media").then(function (items) {
      state.media = items;
      list.replaceChildren();
      if (!items.length) {
        list.appendChild(emptyState("media.media_empty_title", "media.media_empty_text", null, ""));
        var p = list.querySelector("p");
        return;
      }
      items.forEach(function (m) {
        var delBtn = h("button", { type: "button", class: "btn btn-danger btn-sm btn-block", text: t("common.delete") });
        delBtn.addEventListener("click", function () {
          window.UI.confirm(t("media.delete_media_confirm"), t("common.delete")).then(function (ok) {
            if (!ok) return;
            window.UI.setLoading(delBtn, true);
            api("/api/media/" + m.id, { method: "DELETE", body: {} })
              .then(function () { window.UI.toast(t("media.media_delete_success"), "success"); return LOADERS.media(); })
              .catch(function (e) { window.UI.toast(e.message, "error"); })
              .then(function () { window.UI.setLoading(delBtn, false); });
          });
        });
        list.appendChild(h("div", { class: "media-item card" },
          h("img", { src: m.url, alt: m.original_name || "" }),
          h("div", { text: (m.original_name || "") + " · " + storageLabel(Math.round((m.size_bytes || 0) / 1024 / 1024 * 100) / 100) }),
          delBtn));
      });
    });
  };

  /* ---------- billing ---------- */
  function planCard(p, current) {
    var kids = [
      h("h3", { text: p.name }),
      h("p", { class: "price" }, window.I18N.formatMoney(p.price_bdt, "BDT") + " ",
        h("span", { class: "per", text: t("pricing.per_month") })),
      p.price_usd > 0 ? h("p", { class: "per", text: window.I18N.formatMoney(p.price_usd, "USD") + " " + t("pricing.per_month") }) : null,
      h("ul", null,
        h("li", { text: t("pricing.sites_limit", { count: p.max_sites }) }),
        h("li", { text: t("pricing.storage_limit", { size: storageLabel(p.storage_mb) }) }))
    ];
    if (current && current.plan_id === p.id) kids.push(h("span", { class: "badge badge-success", text: t("pricing.current_plan") }));
    return h("article", { class: "card plan-card" }, kids);
  }

  LOADERS.billing = function () {
    var grid = $("plans-grid");
    window.UI.skeletonInto(grid, 3);
    return Promise.all([api("/api/plans"), api("/api/auth/me")]).then(function (res) {
      state.plans = res[0];
      var me = res[1]; state.me = me;
      grid.replaceChildren();
      res[0].forEach(function (p) { grid.appendChild(planCard(p, me)); });
      function fillPlanSelect(sel) {
        sel.replaceChildren();
        res[0].forEach(function (p) { sel.appendChild(h("option", { value: String(p.id), text: p.name })); });
      }
      fillPlanSelect($("co-plan")); fillPlanSelect($("mo-plan"));
      var free = res[0].filter(function (p) { return p.name === "Free"; })[0];
      if (free) { /* checkout from Free: server enforces (400 translated) */ }
      updateCurrencyNote();
    });
  };
  function updateCurrencyNote() {
    var gw = $("co-gateway").value;
    $("co-currency-note").textContent = gw === "stripe" ? t("billing.currency_stripe_note") : t("billing.currency_ssl_note");
  }

  LOADERS.invoices = function () {
    var wrap = $("invoices-wrap");
    window.UI.skeletonInto(wrap, 3);
    return api("/api/payments/invoices").then(function (items) {
      wrap.replaceChildren();
      if (!items.length) { wrap.appendChild(emptyState("billing.invoices_title", "billing.invoices_empty", null, "")); return; }
      var rows = [h("tr", null,
        h("th", { text: t("billing.invoice_plan") }), h("th", { text: t("billing.invoice_amount") }),
        h("th", { text: t("billing.invoice_gateway") }), h("th", { text: t("billing.invoice_date") }),
        h("th", { text: t("billing.invoice_status") }))];
      items.forEach(function (inv) {
        rows.push(h("tr", null,
          h("td", { text: inv.plan_name || String(inv.plan_id) }),
          h("td", { text: inv.amount_display || window.I18N.formatMoney(inv.amount, inv.currency) }),
          h("td", { text: inv.gateway }),
          h("td", { text: window.I18N.formatDate(inv.paid_at || inv.created_at) }),
          h("td", null, h("span", { class: "badge badge-success", text: inv.status }))));
      });
      wrap.appendChild(h("div", { class: "tblwrap card" }, h("table", { class: "tbl" }, h("tbody", null, rows))));
    });
  };

  /* ---------- support ---------- */
  LOADERS.support = function () {
    var list = $("tickets-list");
    window.UI.skeletonInto(list, 3);
    return api("/api/tickets").then(function (items) {
      state.tickets = items;
      list.replaceChildren();
      if (!items.length) { list.appendChild(emptyState("tickets.tickets_title", "tickets.tickets_empty", null, "")); return; }
      items.forEach(function (tk) { list.appendChild(ticketCard(tk)); });
    });
  };
  function ticketCard(tk) {
    var repliesBox = h("div", { hidden: "" });
    var toggle = h("button", { type: "button", class: "btn btn-ghost btn-sm", text: t("tickets.replies_title") });
    toggle.addEventListener("click", function () {
      if (!repliesBox.hidden) { repliesBox.hidden = true; return; }
      window.UI.skeletonInto(repliesBox, 1);
      repliesBox.hidden = false;
      api("/api/tickets/" + tk.id + "/replies").then(function (replies) {
        repliesBox.replaceChildren();
        replies.forEach(function (r) {
          repliesBox.appendChild(h("div", { class: "reply" },
            h("strong", { text: r.author_role }), h("div", { text: r.message })));
        });
        if (isStaff() && tk.status !== "closed") {
          var input = h("input", { class: "input", type: "text", placeholder: t("tickets.message_label") });
          input.setAttribute("aria-label", t("tickets.message_label"));
          var send = h("button", { type: "button", class: "btn btn-sm", text: t("tickets.reply_button") });
          send.addEventListener("click", function () {
            var msg = input.value.trim();
            if (!msg) return;
            window.UI.setLoading(send, true);
            api("/api/tickets/" + tk.id + "/replies", { method: "POST", body: { message: msg } })
              .then(function () { window.UI.toast(t("tickets.reply_sent"), "success"); toggle.click(); toggle.click(); })
              .catch(function (e) { window.UI.toast(e.message, "error"); })
              .then(function () { window.UI.setLoading(send, false); });
          });
          repliesBox.appendChild(h("div", { class: "u-flex-gap8 u-mt8" }, input, send));
        }
      }).catch(function (e) { window.UI.toast(e.message, "error"); });
    });
    var kids = [
      h("div", { class: "row u-flex-gap10" },
        h("strong", { class: "u-grow", text: tk.subject }),
        h("span", { class: "badge " + (tk.status === "open" ? "badge-info" : "badge-warning"), text: tk.status }),
        toggle)
    ];
    if (isStaff() && tk.status !== "closed") {
      var closeBtn = h("button", { type: "button", class: "btn btn-subtle btn-sm", text: t("tickets.close_ticket") });
      closeBtn.addEventListener("click", function () {
        window.UI.setLoading(closeBtn, true);
        api("/api/tickets/" + tk.id + "/close", { method: "POST", body: {} })
          .then(function () { window.UI.toast(t("tickets.ticket_closed"), "success"); return LOADERS.support(); })
          .catch(function (e) { window.UI.toast(e.message, "error"); })
          .then(function () { window.UI.setLoading(closeBtn, false); });
      });
      kids[0].appendChild(closeBtn);
    }
    kids.push(repliesBox);
    return h("article", { class: "card u-mb12" }, kids);
  }

  /* ---------- admin / staff ---------- */
  LOADERS.admin = function () {
    var stats = $("admin-stats");
    window.UI.skeletonInto(stats, 3);
    return Promise.all([
      api("/api/admin/dashboard"), api("/api/admin/users"),
      api("/api/admin/payments"), api("/api/admin/contact-messages")
    ]).then(function (res) {
      var d = res[0];
      stats.replaceChildren(
        statCard(t("admin.total_users_label"), d.users),
        statCard(t("admin.total_sites_label"), d.sites),
        statCard(t("admin.published_sites_label"), d.published_sites),
        statCard(t("admin.open_tickets_label"), d.open_tickets),
        statCard(t("admin.pending_payments_label"), d.pending_payments),
        statCard(t("admin.revenue_label"), window.I18N.formatMoney(d.verified_revenue_bdt, "BDT")));
      renderAdminPayments(res[2]);
      renderAdminUsers(res[1]);
      renderAdminMessages(res[3]);
    });
  };
  function renderAdminPayments(items) {
    var box = $("admin-payments");
    box.replaceChildren();
    if (!items.length) { box.appendChild(h("p", { text: t("billing.invoices_empty") })); return; }
    items.forEach(function (o) {
      var kids = [h("span", { text: (o.user_email || "") + " · " + (o.plan || "") + " · " + window.I18N.formatMoney(o.amount_bdt, "BDT") + " · " + (o.txn_id || "") })];
      if (o.status === "pending") {
        var vb = h("button", { type: "button", class: "btn btn-sm", text: t("admin.verify_button") });
        vb.addEventListener("click", function () {
          window.UI.setLoading(vb, true);
          api("/api/admin/payments/" + o.id + "/verify", { method: "POST", body: {} })
            .then(function () { window.UI.toast(t("common.success"), "success"); return LOADERS.admin(); })
            .catch(function (e) { window.UI.toast(e.message, "error"); })
            .then(function () { window.UI.setLoading(vb, false); });
        });
        kids.push(vb);
      }
      box.appendChild(h("div", { class: "u-flex-gap10 u-rowline" }, kids,
        h("span", { class: "badge", text: o.status })));
    });
  }
  function renderAdminUsers(users) {
    var box = $("admin-users");
    box.replaceChildren();
    var rows = [h("tr", null,
      h("th", { text: t("auth.name_label") }), h("th", { text: t("auth.email_label") }),
      h("th", { text: t("admin.role_label") }), h("th", { text: t("admin.plan_label") }),
      h("th", { text: t("common.status") }), h("th", { text: t("common.actions") }))];
    users.forEach(function (u) {
      var act = [];
      var toggleBtn = h("button", { type: "button", class: "btn btn-ghost btn-sm",
        text: u.status === "suspended" ? t("admin.unsuspend_button") : t("admin.suspend_button") });
      toggleBtn.addEventListener("click", function () {
        var newStatus = u.status === "suspended" ? "active" : "suspended";
        var doIt = function () {
          window.UI.setLoading(toggleBtn, true);
          api("/api/admin/users/" + u.id, { method: "PATCH", body: { status: newStatus } })
            .then(function () { return LOADERS.admin(); })
            .catch(function (e) { window.UI.toast(e.message, "error"); })
            .then(function () { window.UI.setLoading(toggleBtn, false); });
        };
        if (newStatus === "suspended") {
          window.UI.confirm(t("admin.suspend_user_confirm"), t("admin.suspend_button")).then(function (ok) { if (ok) doIt(); });
        } else doIt();
      });
      act.push(toggleBtn);
      if (state.me && state.me.role === "super_admin") {
        var roleSel = h("select", { class: "input u-w-auto" });
        ["user", "employee", "admin", "super_admin"].forEach(function (r) {
          var o = h("option", { value: r, text: r });
          if (r === u.role) o.selected = true;
          roleSel.appendChild(o);
        });
        var roleBtn = h("button", { type: "button", class: "btn btn-subtle btn-sm", text: t("common.save") });
        roleBtn.addEventListener("click", function () {
          window.UI.setLoading(roleBtn, true);
          api("/api/admin/users/" + u.id, { method: "PATCH", body: { role: roleSel.value } })
            .then(function () { return LOADERS.admin(); })
            .catch(function (e) { window.UI.toast(e.message, "error"); })
            .then(function () { window.UI.setLoading(roleBtn, false); });
        });
        act.push(roleSel, roleBtn);
      }
      var planName = (state.plans || []).filter(function (p) { return p.id === u.plan_id; })[0];
      rows.push(h("tr", null,
        h("td", { text: u.name }), h("td", { text: u.email }), h("td", { text: u.role }),
        h("td", { text: planName ? planName.name : String(u.plan_id || "") }),
        h("td", null, h("span", { class: "badge " + (u.status === "active" ? "badge-success" : "badge-danger"), text: u.status })),
        h("td", null, h("div", { class: "u-flex-gap8" }, act))));
    });
    box.appendChild(h("div", { class: "tblwrap" }, h("table", { class: "tbl" }, h("tbody", null, rows))));
  }
  function renderAdminMessages(items) {
    var box = $("admin-messages");
    box.replaceChildren();
    if (!items.length) { box.appendChild(h("p", { text: t("admin.no_messages") })); return; }
    items.forEach(function (m) {
      var kids = [
        h("div", null,
          h("strong", { text: (m.subject || m.name || "") + " " }),
          h("span", { class: "badge badge-info", text: m.status === "new" ? t("admin.status_new") : t("admin.status_read") }),
          h("div", { text: m.name + " <" + m.email + "> · " + window.I18N.formatDate(m.created_at) }),
          h("p", { text: m.message }))
      ];
      if (m.status === "new") {
        var rb = h("button", { type: "button", class: "btn btn-ghost btn-sm", text: t("admin.mark_read") });
        rb.addEventListener("click", function () {
          window.UI.setLoading(rb, true);
          api("/api/admin/contact-messages/" + m.id + "/read", { method: "POST", body: {} })
            .then(function () { return LOADERS.admin(); })
            .catch(function (e) { window.UI.toast(e.message, "error"); })
            .then(function () { window.UI.setLoading(rb, false); });
        });
        kids.push(rb);
      }
      box.appendChild(h("div", { class: "u-rowline" }, kids));
    });
  }

  LOADERS.staff = function () {
    var stats = $("staff-stats");
    window.UI.skeletonInto(stats, 3);
    return api("/api/employee/dashboard").then(function (d) {
      stats.replaceChildren(
        statCard(t("admin.total_users_label"), d.users),
        statCard(t("admin.total_sites_label"), d.sites),
        statCard(t("admin.published_sites_label"), d.published_sites),
        statCard(t("admin.open_tickets_label"), d.open_tickets),
        statCard(t("admin.pending_payments_label"), d.pending_payments));
    });
  };

  /* ---------- events ---------- */
  function bind() {
    document.querySelectorAll("[data-view]").forEach(function (b) {
      b.addEventListener("click", function () { showView(b.getAttribute("data-view")); });
    });
    $("show-register").addEventListener("click", function () { showAuth("register"); });
    $("show-login").addEventListener("click", function () { showAuth("login"); });
    $("logout-btn").addEventListener("click", doLogout);
    $("overview-create").addEventListener("click", function () { showView("sites"); setTimeout(function () { $("cs-name").focus(); }, 50); });
    $("staff-go-support").addEventListener("click", function () { showView("support"); });
    $("editor-cancel-btn").addEventListener("click", function () { $("editor-form").hidden = true; });
    $("co-gateway").addEventListener("change", updateCurrencyNote);

    $("login-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("login-error");
      var btn = $("login-btn"); window.UI.setLoading(btn, true);
      api("/api/auth/login", { method: "POST", body: { email: $("login-email").value.trim(), password: $("login-password").value } })
        .then(function (r) { return completeLogin(r); })
        .catch(function (err) { showFormError("login-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("register-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("register-error");
      var pw = $("reg-password").value;
      var pwErr = $("reg-password-error");
      if (pw.length < 8) { pwErr.classList.add("show"); $("reg-password").setAttribute("aria-invalid", "true"); return; }
      pwErr.classList.remove("show"); $("reg-password").removeAttribute("aria-invalid");
      var btn = $("register-btn"); window.UI.setLoading(btn, true);
      api("/api/auth/register", { method: "POST", body: { name: $("reg-name").value.trim(), email: $("reg-email").value.trim(), password: pw } })
        .then(function (r) { return completeLogin(r); })
        .catch(function (err) { showFormError("register-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    fillTemplateSelect($("cs-template"));
    fillTemplateSelect($("ed-template"));

    $("create-site-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("create-site-error");
      var btn = $("create-site-btn"); window.UI.setLoading(btn, true);
      var body = {
        name: $("cs-name").value.trim(),
        subdomain: $("cs-subdomain").value.trim(),
        template: $("cs-template").value,
        title: $("cs-title").value,
        hero_text: $("cs-hero").value,
        color: $("cs-color").value,
        hero_image_id: $("cs-image").value ? Number($("cs-image").value) : null,
        source_lang: $("cs-lang").value
      };
      api("/api/sites", { method: "POST", body: body })
        .then(function () { window.UI.toast(t("editor.site_created"), "success"); e.target.reset(); $("cs-color").value = "#2563eb"; return LOADERS.sites(); })
        .catch(function (err) { showFormError("create-site-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("editor-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("editor-error");
      var btn = $("editor-save-btn"); window.UI.setLoading(btn, true);
      var body = {
        name: $("ed-name").value, template: $("ed-template").value,
        title: $("ed-title").value, hero_text: $("ed-hero").value,
        color: $("ed-color").value,
        hero_image_id: $("ed-image").value ? Number($("ed-image").value) : null,
        source_lang: $("ed-lang").value
      };
      if (state.editorOther) {
        var apiLang = state.editorOther.other === "en" ? "en" : "bn";
        if ($("ed-other-title").value !== state.editorOther.title) body["title_" + apiLang] = $("ed-other-title").value;
        if ($("ed-other-hero").value !== state.editorOther.hero) body["hero_text_" + apiLang] = $("ed-other-hero").value;
      }
      api("/api/sites/" + $("ed-id").value, { method: "PUT", body: body })
        .then(function (r) {
          window.UI.toast(r.republished ? t("editor.saved_live") : t("common.success"), "success");
          return LOADERS.sites();
        })
        .catch(function (err) { showFormError("editor-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("media-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("media-error");
      var fileInput = $("media-file");
      if (!fileInput.files || !fileInput.files[0]) return;
      var btn = $("media-upload-btn"); window.UI.setLoading(btn, true);
      var fd = new FormData();
      fd.append("file", fileInput.files[0]);
      api("/api/media", { method: "POST", form: true, body: fd })
        .then(function () { window.UI.toast(t("media.media_uploaded"), "success"); fileInput.value = ""; return LOADERS.media(); })
        .catch(function (err) { showFormError("media-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("checkout-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("checkout-error");
      var btn = $("co-pay-btn"); window.UI.setLoading(btn, true);
      var gw = $("co-gateway").value;
      var currency = gw === "stripe" ? "USD" : "BDT";
      api("/api/payments/checkout", { method: "POST", body: { plan_id: Number($("co-plan").value), gateway: gw, currency: currency } })
        .then(function (r) { if (r.session_url) location.href = r.session_url; })
        .catch(function (err) { showFormError("checkout-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("manual-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("manual-error");
      var btn = $("mo-btn"); window.UI.setLoading(btn, true);
      api("/api/payments/manual-orders", { method: "POST", body: { plan_id: Number($("mo-plan").value), txn_id: $("mo-txn").value.trim(), method: $("mo-method").value } })
        .then(function () { window.UI.toast(t("billing.order_submitted"), "success"); $("mo-txn").value = ""; })
        .catch(function (err) { showFormError("manual-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("ticket-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("ticket-error");
      var btn = $("tk-btn"); window.UI.setLoading(btn, true);
      api("/api/tickets", { method: "POST", body: { subject: $("tk-subject").value.trim(), message: $("tk-message").value } })
        .then(function () { window.UI.toast(t("tickets.ticket_created"), "success"); $("tk-subject").value = ""; $("tk-message").value = ""; return LOADERS.support(); })
        .catch(function (err) { showFormError("ticket-error", err); })
        .then(function () { window.UI.setLoading(btn, false); });
    });

    $("employee-form").addEventListener("submit", function (e) {
      e.preventDefault(); hideFormError("employee-error");
      window.UI.confirm(t("admin.create_employee_button") + "?", t("admin.create_employee_button")).then(function (ok) {
        if (!ok) return;
        var btn = $("emp-btn"); window.UI.setLoading(btn, true);
        api("/api/admin/employees", { method: "POST", body: { name: $("emp-name").value.trim(), email: $("emp-email").value.trim(), password: $("emp-password").value } })
          .then(function () { window.UI.toast(t("admin.employee_created"), "success"); e.target.reset(); })
          .catch(function (err) { showFormError("employee-error", err); })
          .then(function () { window.UI.setLoading(btn, false); });
      });
    });
  }

  /* ---------- boot ---------- */
  bind();
  window.I18N.apply(document);
  refreshOnce().then(function (ok) {
    if (ok) {
      showPanel();
      return afterLogin().catch(function () { showAuth(wantRegister() ? "register" : "login"); });
    }
    showAuth(wantRegister() ? "register" : "login");
    if (wantRegister()) {
      var target0 = document.getElementById("signup");
      if (target0) target0.scrollIntoView();
      var first0 = document.getElementById("reg-name");
      if (first0) first0.focus();
    }
    return null;
  });
  if (false) {
    showAuth(wantRegister() ? "register" : "login");
    if (wantRegister()) {
      var target = document.getElementById("signup");
      if (target) target.scrollIntoView();
      var first = document.getElementById("reg-name");
      if (first) first.focus();
    }
  }
  /* payment return anchors */
  if (location.hash.indexOf("payment-success") >= 0) window.UI.toast(t("common.success"), "success");
})();
