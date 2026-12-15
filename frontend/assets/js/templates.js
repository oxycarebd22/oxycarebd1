/* Template gallery page: theme toggle, category filter + search, device preview modal. */
(function () {
  "use strict";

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

  var countEl = document.getElementById("tpl-count");
  var cards = Array.prototype.slice.call(document.querySelectorAll(".tpl-card"));
  if (countEl && window.t) countEl.textContent = window.t("landing.tpl_count", { count: cards.length });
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
})();
