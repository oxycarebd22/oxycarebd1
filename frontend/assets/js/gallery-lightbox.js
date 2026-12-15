/* Phase 4.3 remainder: gallery lightbox for published customer sites.
   Clicking a gallery thumbnail opens the page's native <dialog> with the
   full-size image; Esc / close button dismisses it (native dialog). */
(function () {
  function ready(fn) {
    if (document.readyState !== "loading") fn();
    else document.addEventListener("DOMContentLoaded", fn);
  }
  ready(function () {
    var dialog = document.querySelector(".gal-dialog");
    if (!dialog || typeof dialog.showModal !== "function") return;
    var img = dialog.querySelector("img");
    document.querySelectorAll(".gal-open").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var full = btn.getAttribute("data-full");
        if (!full) return;
        img.src = full;
        img.alt = btn.getAttribute("data-alt") || "";
        if (!dialog.open) dialog.showModal();
      });
    });
  });
})();
