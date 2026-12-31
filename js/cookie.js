(function () {
  "use strict";

  var KEY = "prozarov_cookie_consent_v1";
  var VERSION = 1;
  var banner = document.getElementById("cookie");
  if (!banner) return;

  function readChoice() {
    try {
      var raw = window.localStorage.getItem(KEY);
      if (!raw) return null;
      var parsed = JSON.parse(raw);
      if (parsed && (parsed.value === "all" || parsed.value === "necessary")) {
        return parsed.value;
      }
      if (raw === "all" || raw === "necessary") return raw;
    } catch (err) {}
    return null;
  }

  function applyChoice(value) {
    document.documentElement.setAttribute("data-cookie-consent", value);
    try {
      window.dispatchEvent(new CustomEvent("prozarov-cookie-consent", { detail: { value: value } }));
    } catch (err) {}
  }

  function saveChoice(value) {
    var payload = JSON.stringify({
      value: value,
      version: VERSION,
      ts: new Date().toISOString()
    });
    try {
      window.localStorage.setItem(KEY, payload);
    } catch (err) {}
    applyChoice(value);
  }

  function hideBanner() {
    banner.hidden = true;
  }

  function showBanner() {
    banner.hidden = false;
    var first = banner.querySelector("[data-cookie-action]");
    if (first) first.focus({ preventScroll: true });
  }

  banner.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest("[data-cookie-action]") : null;
    if (!button) return;
    var value = button.getAttribute("data-cookie-action");
    if (value !== "all" && value !== "necessary") return;
    saveChoice(value);
    hideBanner();
  });

  document.addEventListener("click", function (event) {
    var opener = event.target.closest ? event.target.closest("[data-cookie-open]") : null;
    if (!opener) return;
    event.preventDefault();
    showBanner();
  });

  var stored = readChoice();
  if (stored) {
    applyChoice(stored);
    hideBanner();
  } else {
    window.setTimeout(showBanner, 800);
  }
})();
