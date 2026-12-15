/* Landing page: reveal-on-scroll (JS-gated), theme toggle, template showcase
   (category filter + search + device preview modal), live pricing from /api/plans. */
(function () {
  "use strict";
  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var revealEls = document.querySelectorAll(".reveal");
  if (reduceMotion || !("IntersectionObserver" in window)) {
    document.documentElement.classList.remove("reveal-init");
  } else if (revealEls.length) {
    document.documentElement.classList.add("reveal-init");
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { threshold: 0.12 });
    revealEls.forEach(function (el) { io.observe(el); });
  }

  /* Theme toggle — same oxy_theme key + data-theme mechanism as the panel store. */
  var themeBtn = document.getElementById("theme-toggle");
  if (themeBtn) {
    var savedTheme = null;
    try { savedTheme = localStorage.getItem("oxy_theme"); } catch (e) { /* private mode */ }
    if (savedTheme === "dark" || savedTheme === "light") {
      document.documentElement.setAttribute("data-theme", savedTheme);
    }
    themeBtn.addEventListener("click", function () {
      var next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try { localStorage.setItem("oxy_theme", next); } catch (e) { /* ignore */ }
    });
  }

  /* Template showcase: category filter chips + live search over the 4 real templates. */
  var countEl = document.getElementById("tpl-count");
  if (countEl && window.t) countEl.textContent = window.t("landing.tpl_count", { count: document.querySelectorAll(".tpl-card").length });
  var cards = Array.prototype.slice.call(document.querySelectorAll(".tpl-card"));
  var searchInput = document.getElementById("tpl-search");
  var emptyEl = document.getElementById("tpl-empty");
  var activeFilter = "all";
  function applyTplFilter() {
    var q = searchInput ? searchInput.value.trim().toLowerCase() : "";
    var visible = 0;
    cards.forEach(function (card) {
      var cat = card.getAttribute("data-category") || "";
      var hay = ((card.getAttribute("data-search") || "") + " " + card.textContent).toLowerCase();
      var show = (activeFilter === "all" || cat === activeFilter) && (!q || hay.indexOf(q) > -1);
      card.hidden = !show;
      if (show) visible++;
    });
    if (emptyEl) emptyEl.hidden = visible !== 0;
  }
  document.querySelectorAll("[data-filter]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      activeFilter = chip.getAttribute("data-filter") || "all";
      document.querySelectorAll("[data-filter]").forEach(function (x) {
        var on = x === chip;
        x.classList.toggle("is-active", on);
        x.setAttribute("aria-pressed", on ? "true" : "false");
      });
      applyTplFilter();
    });
  });
  if (searchInput) searchInput.addEventListener("input", applyTplFilter);
  if (cards.length) applyTplFilter();

  /* Template preview modal with desktop/tablet/mobile device widths. */
  var modal = document.getElementById("tpl-modal");
  var modalFrame = document.getElementById("tpl-modal-frame");
  var modalTitle = document.getElementById("tpl-modal-title");
  var deviceWrap = document.getElementById("tpl-device-wrap");
  var modalClose = document.getElementById("tpl-modal-close");
  var lastFocus = null;
  function openTplModal(tpl, name, trigger) {
    if (!modal || !modalFrame) return;
    var src = window.OXY_STATIC_PREVIEW
      ? "templates/" + tpl + "/preview/"
      : "/templates/" + tpl + "/preview";
    if (modalFrame.getAttribute("src") !== src) modalFrame.setAttribute("src", src);
    if (modalTitle) modalTitle.textContent = name || tpl;
    lastFocus = trigger || document.activeElement;
    modal.classList.add("open");
    if (modalClose) modalClose.focus();
  }
  function closeTplModal() {
    if (!modal) return;
    modal.classList.remove("open");
    if (lastFocus && lastFocus.focus) lastFocus.focus();
  }
  document.querySelectorAll("[data-tpl]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var card = btn.closest ? btn.closest(".tpl-card") : null;
      var h3 = card ? card.querySelector("h3") : null;
      openTplModal(btn.getAttribute("data-tpl"), h3 ? h3.textContent : "", btn);
    });
  });
  if (modalClose) modalClose.addEventListener("click", closeTplModal);
  if (modal) modal.addEventListener("click", function (e) { if (e.target === modal) closeTplModal(); });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && modal && modal.classList.contains("open")) closeTplModal();
  });
  document.querySelectorAll("[data-dev]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll("[data-dev]").forEach(function (x) {
        var on = x === btn;
        x.classList.toggle("is-active", on);
        x.setAttribute("aria-pressed", on ? "true" : "false");
      });
      if (deviceWrap) deviceWrap.className = "tpl-device-" + (btn.getAttribute("data-dev") || "wide");
    });
  });

  /* Live pricing from the database (static fallback cards stay if fetch fails). */
  var grid = document.getElementById("plan-grid");
  if (!grid || !window.fetch) return;

  function storageLabel(mb) {
    if (mb == null) return "";
    if (mb >= 1024) return (Math.round((mb / 1024) * 10) / 10) + " GB";
    return mb + " MB";
  }

  function renderPlans(plans) {
    grid.replaceChildren();
    plans.forEach(function (p) {
      var isFree = p.name === "Free";
      var ctaHref = isFree ? "/app?mode=register" : "/app";
      var ctaText = isFree
        ? window.t("pricing.free_cta")
        : window.t("pricing.choose_plan", { plan: p.name });
      var price = window.I18N.formatMoney(p.price_bdt, "BDT");
      var usd = p.price_usd > 0 ? window.I18N.formatMoney(p.price_usd, "USD") : "";
      var card = window.UI.h("article", { class: "card plan-card" },
        p.name === "Pro" ? window.UI.h("span", { class: "popular-badge", text: window.t("pricing.popular") }) : null,
        window.UI.h("h3", { text: p.name }),
        window.UI.h("p", { class: "price" }, price + " ",
          window.UI.h("span", { class: "per", text: window.t("pricing.per_month") })),
        usd ? window.UI.h("p", { class: "per", text: usd + " " + window.t("pricing.per_month") }) : null,
        window.UI.h("ul", null,
          window.UI.h("li", { text: window.t("pricing.sites_limit", { count: p.max_sites }) }),
          window.UI.h("li", { text: window.t("pricing.storage_limit", { size: storageLabel(p.storage_mb) }) })),
        window.UI.h("a", { class: "btn btn-block", href: ctaHref, text: ctaText }));
      if (p.name === "Pro") card.classList.add("plan-featured");
      grid.appendChild(card);
    });
  }

  function renderCompare(plans) {
    var body = document.getElementById("plan-compare-body");
    if (!body || !window.UI) return;
    body.replaceChildren();
    plans.forEach(function (p) {
      body.appendChild(window.UI.h("tr", null,
        window.UI.h("td", null, window.UI.h("strong", { text: p.name })),
        window.UI.h("td", { text: window.I18N.formatMoney(p.price_bdt, "BDT") }),
        window.UI.h("td", { text: p.price_usd > 0 ? window.I18N.formatMoney(p.price_usd, "USD") : "—" }),
        window.UI.h("td", { text: String(p.max_sites) }),
        window.UI.h("td", { text: storageLabel(p.storage_mb) })));
    });
  }

  if (!window.OXY_STATIC_PREVIEW) {
    fetch("/api/plans", { headers: { "Accept": "application/json" } })
      .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("plans")); })
      .then(function (plans) {
        if (Array.isArray(plans) && plans.length) { renderPlans(plans); renderCompare(plans); }
      })
      .catch(function () { /* static fallback stays visible */ });
  }
})();
