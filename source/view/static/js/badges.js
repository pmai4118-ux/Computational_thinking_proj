(() => {
  for (const button of document.querySelectorAll("[data-show-tiers]")) {
    const dialog = document.getElementById(button.getAttribute("aria-controls"));
    button.addEventListener("click", () => dialog.showModal());
    dialog.addEventListener("close", () => button.focus({ preventScroll: true }));
  }
})();
