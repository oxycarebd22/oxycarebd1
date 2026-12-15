/* Landing page: reveal-on-scroll (JS-gated), live pricing from /api/plans. */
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

  fetch("/api/plans", { headers: { "Accept": "application/json" } })
    .then(function (r) { return r.ok ? r.json() : Promise.reject(new Error("plans")); })
    .then(function (plans) {
      if (Array.isArray(plans) && plans.length) { renderPlans(plans); renderCompare(plans); }
    })
    .catch(function () { /* static fallback stays visible */ });
})();
