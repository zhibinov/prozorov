(function () {
  "use strict";

  var banner = document.getElementById("cookie");
  if (!banner) return;

  function hideBanner() {
    banner.hidden = true;
  }

  function showBanner() {
    banner.hidden = false;
  }

  banner.addEventListener("click", function (event) {
    var button = event.target.closest ? event.target.closest("[data-cookie-close]") : null;
    if (!button) return;
    hideBanner();
  });

  banner.hidden = true;
  window.setTimeout(showBanner, 800);
})();
