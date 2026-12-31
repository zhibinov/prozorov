(function () {
  "use strict";

  var $ = function (sel, ctx) { return (ctx || document).querySelector(sel); };
  var $$ = function (sel, ctx) { return Array.prototype.slice.call((ctx || document).querySelectorAll(sel)); };

  /* ---------- Шапка при скролле ---------- */
  var header = $("#header");
  function onScroll() {
    if (!header) return;
    header.classList.toggle("is-scrolled", window.scrollY > 24);
  }
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  /* ---------- Появление блоков ---------- */
  var revealEls = $$("[data-reveal]");
  if ("IntersectionObserver" in window && revealEls.length) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry, i) {
        if (entry.isIntersecting) {
          var el = entry.target;
          var siblings = el.parentElement ? $$("[data-reveal]", el.parentElement) : [];
          var idx = siblings.indexOf(el);
          if (idx > 0) el.style.transitionDelay = Math.min(idx * 80, 320) + "ms";
          el.classList.add("is-in");
          io.unobserve(el);
        }
      });
    }, { threshold: 0.12, rootMargin: "0px 0px -6% 0px" });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("is-in"); });
  }

  /* ---------- Мобильное меню ---------- */
  var burger = $(".header .burger");
  var menu = $("#mobile-menu");
  var closeBtn = $("[data-menu-close]");

  function openMenu() {
    if (!menu) return;
    menu.classList.add("is-open");
    menu.setAttribute("aria-hidden", "false");
    if (burger) {
      burger.classList.add("is-open");
      burger.setAttribute("aria-expanded", "true");
      burger.setAttribute("aria-label", "Закрыть меню");
    }
    document.body.classList.add("no-scroll");
    var firstLink = $(".mobile-menu__nav a", menu);
    if (firstLink) firstLink.focus({ preventScroll: true });
  }
  function closeMenu() {
    if (!menu) return;
    menu.classList.remove("is-open");
    menu.setAttribute("aria-hidden", "true");
    if (burger) {
      burger.classList.remove("is-open");
      burger.setAttribute("aria-expanded", "false");
      burger.setAttribute("aria-label", "Открыть меню");
    }
    document.body.classList.remove("no-scroll");
  }
  if (burger && menu) {
    burger.addEventListener("click", function () {
      menu.classList.contains("is-open") ? closeMenu() : openMenu();
    });
    if (closeBtn) closeBtn.addEventListener("click", closeMenu);
    $$(".mobile-menu__nav a, .mobile-menu a.btn, .mobile-menu [data-modal-open]", menu).forEach(function (a) {
      a.addEventListener("click", closeMenu);
    });
  }

  /* ---------- Слайдер «До / После» ---------- */
  $$("[data-ba]").forEach(function (ba) {
    var handle = $(".ba__handle", ba);
    var dragging = false;

    function setPos(clientX) {
      var rect = ba.getBoundingClientRect();
      var pos = ((clientX - rect.left) / rect.width) * 100;
      pos = Math.max(3, Math.min(97, pos));
      ba.style.setProperty("--pos", pos.toFixed(1) + "%");
      if (handle) handle.setAttribute("aria-valuenow", Math.round(pos));
    }

    ba.addEventListener("pointerdown", function (e) {
      dragging = true;
      if (ba.setPointerCapture) {
        try { ba.setPointerCapture(e.pointerId); } catch (err) {}
      }
      setPos(e.clientX);
      e.preventDefault();
    });
    ba.addEventListener("pointermove", function (e) {
      if (!dragging) return;
      setPos(e.clientX);
    });
    var stop = function () { dragging = false; };
    ba.addEventListener("pointerup", stop);
    ba.addEventListener("pointercancel", stop);

    if (handle) {
      handle.addEventListener("keydown", function (e) {
        var current = parseFloat(ba.style.getPropertyValue("--pos")) || 54;
        var step = e.shiftKey ? 10 : 3;
        if (e.key === "ArrowLeft") { current -= step; e.preventDefault(); }
        else if (e.key === "ArrowRight") { current += step; e.preventDefault(); }
        else if (e.key === "Home") { current = 3; e.preventDefault(); }
        else if (e.key === "End") { current = 97; e.preventDefault(); }
        else return;
        current = Math.max(3, Math.min(97, current));
        ba.style.setProperty("--pos", current + "%");
        handle.setAttribute("aria-valuenow", Math.round(current));
      });
    }
  });

  /* ---------- Модальное окно ---------- */
  var modal = $("#measure-modal");
  var form = $("#measure-form");
  var success = $("#measure-success");
  var errorBox = $("#form-error");
  var consentBox = $("#consent-error");
  var lastFocused = null;

  function openModal() {
    if (!modal) return;
    lastFocused = document.activeElement;
    modal.hidden = false;
    document.body.classList.add("no-scroll");
    if (form && success) {
      form.hidden = false;
      success.hidden = true;
    }
    if (errorBox) errorBox.hidden = true;
    if (consentBox) consentBox.hidden = true;
    var firstInput = form ? $("input", form) : null;
    window.setTimeout(function () {
      if (firstInput) firstInput.focus();
      else { var c = $(".modal__close", modal); if (c) c.focus(); }
    }, 40);
  }
  function closeModal() {
    if (!modal || modal.hidden) return;
    modal.hidden = true;
    document.body.classList.remove("no-scroll");
    if (lastFocused && lastFocused.focus) lastFocused.focus({ preventScroll: true });
  }
  $$("[data-modal-open]").forEach(function (btn) {
    btn.addEventListener("click", openModal);
  });
  if (modal) {
    $$("[data-modal-close]", modal).forEach(function (el) {
      el.addEventListener("click", closeModal);
    });
  }

  function setError(text) {
    if (!errorBox) return;
    if (text) {
      errorBox.textContent = text;
      errorBox.hidden = false;
    } else {
      errorBox.hidden = true;
    }
  }
  function setConsentError(text) {
    if (!consentBox) return;
    if (text) {
      consentBox.textContent = text;
      consentBox.hidden = false;
    } else {
      consentBox.hidden = true;
    }
  }

  if (form) {
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var name = form.elements.name;
      var phone = form.elements.phone;
      var consent = form.elements.consent;
      var digits = (phone.value || "").replace(/\D/g, "");
      if (!name.value.trim() || digits.length < 10) {
        setError("Заполните имя и телефон, чтобы я мог связаться с вами.");
        setConsentError("");
        (!name.value.trim() ? name : phone).focus();
        return;
      }
      if (!consent || !consent.checked) {
        setError("");
        setConsentError("Подтвердите согласие на обработку персональных данных.");
        if (consent) consent.focus();
        return;
      }
      setError("");
      setConsentError("");
      form.hidden = true;
      if (success) success.hidden = false;
      var okBtn = success ? $("button", success) : null;
      if (okBtn) okBtn.focus();
    });

    var consentInput = form.elements.consent;
    if (consentInput) {
      consentInput.addEventListener("change", function () {
        if (consentInput.checked) setConsentError("");
      });
    }

    var phoneInput = form.elements.phone;
    if (phoneInput) {
      phoneInput.addEventListener("input", function () {
        var d = phoneInput.value.replace(/\D/g, "");
        if (d[0] === "8") d = "7" + d.slice(1);
        if (d[0] !== "7") d = "7" + d;
        d = d.slice(0, 11);
        var out = "+7";
        if (d.length > 1) out += " (" + d.slice(1, 4);
        if (d.length >= 5) out += ") " + d.slice(4, 7);
        if (d.length >= 8) out += "-" + d.slice(7, 9);
        if (d.length >= 10) out += "-" + d.slice(9, 11);
        phoneInput.value = d.length > 1 ? out : "";
      });
    }
  }

  /* ---------- Галерея кейса: слайдер фото и видео ---------- */
  var gallery = $("#gallery");
  var galleryData = window.PROZAROV_GALLERIES || {};
  var galleryState = { items: [], idx: 0, lastFocus: null };
  var gImg = $("#gallery-img");
  var gVideo = $("#gallery-video");
  var gTitle = $("#gallery-title");
  var gMeta = $("#gallery-meta");
  var gCounter = $("#gallery-counter");
  var gCaption = $("#gallery-caption");
  var gThumbs = $("#gallery-thumbs");
  var gStage = $("#gallery-stage");

  function galleryStopVideo() {
    if (!gVideo || gVideo.hidden) return;
    gVideo.pause();
    gVideo.hidden = true;
    gVideo.removeAttribute("src");
    gVideo.removeAttribute("poster");
    try { gVideo.load(); } catch (err) {}
  }

  function galleryRender(i, focusThumb) {
    var total = galleryState.items.length;
    if (!total) return;
    var idx = ((i % total) + total) % total;
    galleryState.idx = idx;
    var it = galleryState.items[idx];

    if (it.type === "video") {
      if (gImg) {
        gImg.hidden = true;
        gImg.removeAttribute("src");
        gImg.alt = "";
      }
      if (gVideo) {
        gVideo.hidden = false;
        if (gVideo.getAttribute("src") !== it.src) {
          gVideo.setAttribute("src", it.src);
          gVideo.setAttribute("poster", it.poster || "");
          try { gVideo.load(); } catch (err) {}
        }
        gVideo.setAttribute("aria-label", it.caption || "Видео с объекта");
      }
    } else {
      galleryStopVideo();
      if (gImg) {
        gImg.hidden = false;
        gImg.src = it.src;
        gImg.alt = it.caption || gTitle.textContent;
      }
    }

    if (gCaption) gCaption.textContent = it.caption || "";
    if (gCounter) gCounter.textContent = (idx + 1) + " / " + total;

    if (gThumbs) {
      Array.prototype.forEach.call(gThumbs.children, function (btn, k) {
        var on = k === idx;
        btn.classList.toggle("is-active", on);
        btn.setAttribute("aria-selected", on ? "true" : "false");
        btn.tabIndex = on ? 0 : -1;
        if (on && focusThumb) {
          var left = btn.offsetLeft - (gThumbs.clientWidth - btn.clientWidth) / 2;
          if (gThumbs.scrollTo) gThumbs.scrollTo({ left: Math.max(0, left), behavior: "smooth" });
        }
      });
    }
  }

  function galleryOpen(key, trigger) {
    if (!gallery) return;
    var data = galleryData[key];
    if (!data || !data.items || !data.items.length) return;
    galleryState.items = data.items;
    galleryState.lastFocus = trigger || document.activeElement;
    if (gTitle) gTitle.textContent = data.title || "";
    if (gMeta) gMeta.textContent = data.meta || "";
    if (gThumbs) {
      gThumbs.innerHTML = "";
      data.items.forEach(function (it, i) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "gallery__thumb" + (it.type === "video" ? " gallery__thumb--video" : "");
        b.setAttribute("role", "tab");
        b.setAttribute("aria-label", (it.type === "video" ? "Видео: " : "Фото: ") + (it.caption || data.title));
        var im = document.createElement("img");
        im.src = it.thumb;
        im.alt = "";
        im.loading = "lazy";
        b.appendChild(im);
        b.addEventListener("click", function () { galleryRender(i, false); });
        gThumbs.appendChild(b);
      });
    }
    galleryRender(0, false);
    gallery.hidden = false;
    document.body.classList.add("no-scroll");
    var close = $(".gallery__close", gallery);
    if (close) close.focus({ preventScroll: true });
  }

  function galleryClose() {
    if (!gallery || gallery.hidden) return;
    galleryStopVideo();
    gallery.hidden = true;
    document.body.classList.remove("no-scroll");
    if (galleryState.lastFocus && galleryState.lastFocus.focus) {
      galleryState.lastFocus.focus({ preventScroll: true });
    }
  }

  if (gallery) {
    $$("[data-gallery-prev]", gallery).forEach(function (b) {
      b.addEventListener("click", function () { galleryRender(galleryState.idx - 1, true); });
    });
    $$("[data-gallery-next]", gallery).forEach(function (b) {
      b.addEventListener("click", function () { galleryRender(galleryState.idx + 1, true); });
    });
    $$("[data-gallery-close]", gallery).forEach(function (b) {
      b.addEventListener("click", galleryClose);
    });
    document.addEventListener("click", function (e) {
      var trigger = e.target.closest ? e.target.closest("[data-gallery]") : null;
      if (!trigger) return;
      e.preventDefault();
      galleryOpen(trigger.getAttribute("data-gallery"), trigger);
    });
    if (gStage) {
      var touchX = null, touchY = null;
      gStage.addEventListener("touchstart", function (e) {
        if (e.touches.length !== 1) return;
        touchX = e.touches[0].clientX;
        touchY = e.touches[0].clientY;
      }, { passive: true });
      gStage.addEventListener("touchend", function (e) {
        if (touchX === null) return;
        var dx = e.changedTouches[0].clientX - touchX;
        var dy = e.changedTouches[0].clientY - touchY;
        touchX = null;
        if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.2) {
          galleryRender(galleryState.idx + (dx < 0 ? 1 : -1), true);
        }
      }, { passive: true });
    }
  }

  /* ---------- Лайтбокс ---------- */
  var lightbox = $("#lightbox");
  function closeLightbox() {
    if (!lightbox) return;
    lightbox.hidden = true;
    document.body.classList.remove("no-scroll");
  }
  $$("[data-lightbox]").forEach(function (link) {
    link.addEventListener("click", function (e) {
      e.preventDefault();
      if (!lightbox) return;
      var href = link.getAttribute("href");
      var img = $("#lightbox-img", lightbox);
      var thumb = $("img", link);
      if (img && href) {
        img.src = href;
        img.alt = (thumb && thumb.alt) || link.getAttribute("aria-label") || "Скриншот отзыва";
      }
      lightbox.hidden = false;
      document.body.classList.add("no-scroll");
      var close = $("[data-lightbox-close]", lightbox);
      if (close) close.focus();
    });
  });
  if (lightbox) {
    lightbox.addEventListener("click", function (e) {
      if (e.target === lightbox || e.target.closest("[data-lightbox-close]")) closeLightbox();
    });
  }

  /* ---------- Клавиатура для оверлеев ---------- */
  document.addEventListener("keydown", function (e) {
    if (gallery && !gallery.hidden) {
      if (e.key === "Escape") { galleryClose(); return; }
      if (e.key === "ArrowLeft") { e.preventDefault(); galleryRender(galleryState.idx - 1, true); return; }
      if (e.key === "ArrowRight") { e.preventDefault(); galleryRender(galleryState.idx + 1, true); return; }
      if (e.key === "Home") { e.preventDefault(); galleryRender(0, true); return; }
      if (e.key === "End") { e.preventDefault(); galleryRender(galleryState.items.length - 1, true); return; }
      if (e.key === "Tab") {
        var focusables = $$("button, [href], video[controls], [tabindex]:not([tabindex=\"-1\"])", gallery).filter(function (el) {
          return !el.disabled && el.offsetParent !== null;
        });
        if (focusables.length) {
          var first = focusables[0];
          var last = focusables[focusables.length - 1];
          if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
          else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
        }
      }
      return;
    }
    if (e.key !== "Escape") return;
    if (lightbox && !lightbox.hidden) { closeLightbox(); return; }
    if (modal && !modal.hidden) { closeModal(); return; }
    if (menu && menu.classList.contains("is-open")) closeMenu();
  });

})();
