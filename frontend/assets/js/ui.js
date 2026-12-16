/* UI helpers: toasts, confirm modal, loading buttons, safe element builder.
   Every string is inserted with textContent — never innerHTML. */
(function () {
  "use strict";

  function h(tag, attrs) {
    var el = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) {
        var v = attrs[k];
        if (v == null) return;
        if (k === "class") el.className = v;
        else if (k === "text") el.textContent = v;
        else if (k === "onclick" && typeof v === "function") el.addEventListener("click", v);
        else if (k === "dataset") Object.assign(el.dataset, v);
        else el.setAttribute(k, v);
      });
    }
    for (var i = 2; i < arguments.length; i++) {
      var child = arguments[i];
      if (child == null) continue;
      if (Array.isArray(child)) child.forEach(function (c) { if (c != null) el.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
      else el.appendChild(typeof child === "string" ? document.createTextNode(child) : child);
    }
    return el;
  }

  function toastBox() {
    var box = document.getElementById("toasts");
    if (!box) {
      box = h("div", { id: "toasts", "aria-live": "polite" });
      document.body.appendChild(box);
    }
    return box;
  }

  function toast(message, type) {
    var el = h("div", { class: "toast" + (type ? " toast-" + type : ""), text: String(message) });
    if (type === "error") el.setAttribute("role", "alert");
    toastBox().appendChild(el);
    setTimeout(function () { el.remove(); }, 4200);
    return el;
  }

  function setLoading(btn, on) {
    if (!btn) return;
    if (on) {
      btn.dataset.label = btn.textContent;
      btn.disabled = true;
      btn.textContent = window.t ? window.t("common.loading") : "…";
    } else {
      btn.disabled = false;
      if (btn.dataset.label) btn.textContent = btn.dataset.label;
    }
  }

  var modalRoot = null;
  var lastFocus = null;

  function ensureModal() {
    if (modalRoot) return modalRoot;
    var title = h("h2", { id: "modal-title" });
    var msg = h("p", { id: "modal-msg" });
    var cancelBtn = h("button", { type: "button", class: "btn btn-subtle", id: "modal-cancel" });
    var okBtn = h("button", { type: "button", class: "btn btn-danger", id: "modal-ok" });
    var modal = h("div", { class: "modal", role: "dialog", "aria-modal": "true", "aria-labelledby": "modal-title" },
      title, msg, h("div", { class: "modal-actions" }, cancelBtn, okBtn));
    var backdrop = h("div", { class: "modal-backdrop", id: "modal-backdrop" }, modal);
    document.body.appendChild(backdrop);
    modalRoot = { backdrop: backdrop, title: title, msg: msg, cancelBtn: cancelBtn, okBtn: okBtn, resolve: null };

    function close(result) {
      backdrop.classList.remove("open");
      document.removeEventListener("keydown", onKey, true);
      var r = modalRoot.resolve;
      modalRoot.resolve = null;
      if (lastFocus && lastFocus.focus) lastFocus.focus();
      if (r) r(result);
    }
    function onKey(e) {
      if (e.key === "Escape") { e.preventDefault(); close(false); }
      if (e.key === "Tab") {
        var focusables = [cancelBtn, okBtn];
        var idx = focusables.indexOf(document.activeElement);
        e.preventDefault();
        var next = idx === -1 ? 0 : (idx + (e.shiftKey ? -1 : 1) + focusables.length) % focusables.length;
        focusables[next].focus();
      }
    }
    modalRoot.close = close;
    modalRoot.onKey = onKey;
    cancelBtn.addEventListener("click", function () { close(false); });
    okBtn.addEventListener("click", function () { close(true); });
    return modalRoot;
  }

  function confirmModal(message, confirmLabel) {
    var m = ensureModal();
    lastFocus = document.activeElement;
    m.title.textContent = window.t ? window.t("common.confirm") : "Confirm";
    m.msg.textContent = String(message);
    m.okBtn.textContent = confirmLabel || (window.t ? window.t("common.confirm") : "Confirm");
    m.cancelBtn.textContent = window.t ? window.t("common.cancel") : "Cancel";
    m.backdrop.classList.add("open");
    document.addEventListener("keydown", m.onKey, true);
    m.cancelBtn.focus();
    return new Promise(function (resolve) { m.resolve = resolve; });
  }

  function skeletonInto(container, count) {
    container.replaceChildren();
    for (var i = 0; i < (count || 3); i++) {
      container.appendChild(h("div", { class: "skeleton skeleton-row" }));
    }
  }

  function assetUrl(path) {
    var clean = String(path || "").replace(/^\/+/, "");
    return new URL(clean, document.baseURI).href;
  }

  function initResponsivePublicNav() {
    var header = document.querySelector(".site-header");
    if (!header) return;
    var container = header.querySelector(".container");
    var nav = header.querySelector(".site-nav");
    var actions = header.querySelector(".header-actions");
    var logo = header.querySelector(".logo");
    if (!container || !nav || !actions || !logo) return;

    var existingCollapse = container.querySelector(".header-collapse");
    var collapse;
    if (existingCollapse) {
      collapse = existingCollapse;
    } else {
      collapse = document.createElement("div");
      collapse.className = "header-collapse";
      collapse.appendChild(nav);
      collapse.appendChild(actions);
      container.appendChild(collapse);
    }

    var toggle = document.createElement("button");
    toggle.type = "button";
    toggle.className = "nav-toggle";
    toggle.setAttribute("aria-controls", "public-navigation");
    toggle.setAttribute("aria-expanded", "false");
    toggle.setAttribute("aria-label", window.t ? window.t("common.menu") : "Menu");
    toggle.innerHTML = '<span aria-hidden="true"></span><span aria-hidden="true"></span><span aria-hidden="true"></span>';
    nav.id = nav.id || "public-navigation";
    container.insertBefore(toggle, collapse);

    function setOpen(open) {
      document.body.classList.toggle("public-nav-open", open);
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      toggle.classList.toggle("is-open", open);
    }

    toggle.addEventListener("click", function () {
      setOpen(toggle.getAttribute("aria-expanded") !== "true");
    });
    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", function () { setOpen(false); });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape" || toggle.getAttribute("aria-expanded") !== "true") return;
      setOpen(false);
      toggle.focus();
    });
    document.addEventListener("click", function (e) {
      if (!header.contains(e.target)) setOpen(false);
    });

    var desktop = window.matchMedia("(min-width: 821px)");
    var onDesktopChange = function () { if (desktop.matches) setOpen(false); };
    if (desktop.addEventListener) desktop.addEventListener("change", onDesktopChange);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initResponsivePublicNav);
  } else {
    initResponsivePublicNav();
  }

  window.UI = {
    h: h,
    toast: toast,
    confirm: confirmModal,
    setLoading: setLoading,
    skeletonInto: skeletonInto,
    assetUrl: assetUrl
  };
})();
