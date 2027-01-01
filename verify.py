# -*- coding: utf-8 -*-
"""Проверка прототипа лендинга «Прозоров в деле».

Запуск: python verify.py
Поднимает локальный HTTP-сервер, гоняет Playwright по ширинам 320-2560,
проверяет вёрстку, доступность, интерактив и сохраняет скриншоты в qa/.
"""
import json
import os
import re
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
BASE = Path(__file__).resolve().parent
QA = BASE / "qa"
QA.mkdir(exist_ok=True)
FAILS = []
WIDTHS = [320, 360, 375, 390, 414, 480, 600, 768, 820, 1024, 1280, 1440, 1600, 1920, 2560]


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (" | " + str(detail) if detail else ""))
    if not ok:
        FAILS.append(name)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def start_server():
    handler = partial(QuietHandler, directory=str(BASE))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/index.html"


def static_checks(url):
    html = (BASE / "index.html").read_text(encoding="utf-8")
    css = (BASE / "css" / "style.css").read_text(encoding="utf-8")
    js = (BASE / "js" / "main.js").read_text(encoding="utf-8")

    check("html lang=ru", '<html lang="ru">' in html)
    check("title", "<title>" in html and len(re.search(r"<title>(.*?)</title>", html).group(1)) > 15)
    check("meta description", 'name="description"' in html)
    check("og tags", all(x in html for x in ('property="og:title"', 'property="og:description"', 'property="og:image"')))
    check("one h1", len(re.findall(r"<h1[ >]", html)) == 1)
    imgs = re.findall(r"<img\b[^>]*>", html)
    check("img alt attributes", all(re.search(r'\balt="[^"]*"', tag) for tag in imgs), f"{len(imgs)} imgs")
    blanks = re.findall(r"<a\b[^>]*target=\"_blank\"[^>]*>", html)
    check("target=_blank rel=noopener", all('rel="noopener"' in a for a in blanks), f"{len(blanks)} links")
    check("no external css/js/fonts", not re.search(r'(href|src)="https?://(?!vk\.ru|vk\.me|wa\.me|(?:www\.)?avito\.ru|sitesanddesign\.ru)', html))
    check("developer signature link", re.search(r'<a href="https://sitesanddesign\.ru/?" target="_blank" rel="noopener">СайтыиДизайн\.рф</a>', html) is not None)
    check("phone unbreakable", "+7&nbsp;(953)&nbsp;692&#8209;03&#8209;99" in html)
    check("local assets exist",
          all((BASE / p).exists() for p in re.findall(r'(?:src|href)="((?!https?:|#|tel:|mailto:)[^"]+)"', html)))
    check("fonts local only", "fonts.googleapis" not in html and "fonts.gstatic" not in css and "fonts.googleapis" not in css)
    fonts_css = (BASE / "fonts" / "fonts.css").read_text(encoding="utf-8")
    check("brand font Montserrat local",
          '--font-d: "Montserrat"' in css and "Cormorant Garamond" not in css
          and "montserrat-normal-var-cyrillic.woff2" in fonts_css and "montserrat-italic-var-cyrillic.woff2" in fonts_css)
    check("brand palette from logo",
          "--ink: #033d4e" in css and "--ink-deep: #022834" in css and "--paper: #faf2db" in css
          and "--orange: #ea6714" in css and "--amber: #f2a51c" in css)
    check("hero headline updated to client wording",
          "Молодой мастер" in html and "с&nbsp;прямыми руками" in html and "без&nbsp;стресса" not in html and "Покажу на" not in html)
    hero_html = re.search(r'<section class="hero".*?</section>', html, re.S).group(0)
    hero_points = re.findall(r'<li>\s*<span class="hero__point-icon".*?</li>', hero_html, re.S)
    hero_visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", hero_html)).replace("\xa0", " ").replace("&nbsp;", " ")
    hero_lead = re.search(r'<p class="hero__lead"[^>]*>(.*?)</p>', html, re.S).group(1)
    hero_caption = re.search(r'<span class="hero__photo".*?<figcaption>(.*?)</figcaption>', html, re.S)
    hero_caption = hero_caption.group(1) if hero_caption else ""
    check("hero advantages enlarged with icons",
          len(hero_points) == 3 and all("<svg" in p for p in hero_points)
          and all(t in hero_html for t in ("Замер и смета", "Цена фиксируется", "Работаю сам")))
    check("hero advantages not duplicated in hero texts",
          "Работаю сам" not in hero_lead and "фиксированной сметой" not in hero_lead
          and "без&nbsp;посредников" not in hero_lead and "без посредников" not in hero_lead
          and "работаю сам" not in hero_caption.lower() and "без&nbsp;посредников" not in hero_caption
          and hero_visible.count("Работаю сам") == 1 and hero_visible.count("Цена фиксируется") == 1
          and hero_visible.count("без посредников") == 1)
    check("logo image in header, mobile menu and footer",
          html.count('src="images/logo.webp"') >= 3 and '<img class="logo__mark" src="images/logo.webp"' in html
          and 'href="images/favicon.png"' in html and (BASE / "images" / "logo.webp").exists())
    check("services block with 4 featured directions",
          len(re.findall(r'<article class="service-card"', html)) == 4
          and all(x in html for x in ("3D обои", "Шпаклёвка стен", "Укладка плитки", "Косметический ремонт")))
    price_rows = re.findall(
        r'<li>\s*<span class="price-list__name">(.*?)</span>\s*<span class="price-list__price[^"]*">(.*?)</span>\s*</li>',
        html, re.S)
    price_names = [re.sub(r"<[^>]+>", "", n).strip() for n, _ in price_rows]
    price_vals = [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", p)).replace("\xa0", " ").replace("&nbsp;", " ").strip() for _, p in price_rows]
    check("all 9 services listed in price list",
          len(price_rows) == 9 and price_names == [
              "Выезд на замер и консультация", "Поклейка обоев", "Снятие обоев", "Шпаклёвка стен",
              "Шкурка поверхности", "Грунтовка стен", "Укладка плитки", "Штукатурка стен", "Монтаж плинтусов"
          ], price_names)
    check("service prices match VK screenshot",
          price_vals == ["бесплатно", "250 ₽ / м²", "150 ₽ / м²", "300 ₽ / м²", "130 ₽ / м²",
                         "70 ₽ / м²", "1 200 ₽ / м²", "600 ₽ / м²", "по договорённости"], price_vals)
    check("old 1500 tile price removed", "1500" not in html and "1&nbsp;500" not in html)
    story = re.search(r'<div class="about__story".*?</div>', html, re.S)
    check("about section with story paragraphs",
          '<section class="about" id="about">' in html and "Обо мне" in html and story is not None
          and 4 <= len(re.findall(r"<p[ >]", story.group(0))) <= 5)
    flow_steps = re.findall(r'<li class="flow-step"', html)
    terms = re.search(r'<ul class="process__terms".*?</ul>', html, re.S)
    check("process section with 8 steps and terms",
          '<section class="process" id="process">' in html and len(flow_steps) == 8
          and all(x in html for x in ("Замер", "Смета", "Договор", "Материалы", "Работа", "Приёмка", "Уборка", "Гарантия"))
          and terms is not None and len(re.findall(r"<li[ >]", terms.group(0))) == 4)
    check("section navigation links",
          all(f'href="{h}"' in html for h in ("#services", "#prices", "#works", "#about", "#process", "#reviews", "#contact")))
    check("json-ld valid", bool(json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1))))
    check("no emoji in html", not re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", html))
    gl = (BASE / "js" / "galleries.js").read_text(encoding="utf-8")
    vk_urls = re.findall(r"https?://(?:vk\.ru|vk\.com|vk\.me)[^\"'<\s]*", html + gl + js)
    check("only VK reviews link allowed",
          bool(vk_urls) and all(u.rstrip("/") == "https://vk.ru/reviews-236517198" for u in vk_urls), vk_urls)
    gal_files = re.findall(r'"(?:src|thumb|poster)":\s*"([^"]+)"', gl)
    check("all gallery media exist", all((BASE / f).exists() for f in gal_files), f"{len(set(gal_files))} files")
    check("no empty gallery media", not re.search(r'"src":\s*""', gl))
    # видимый текст без длинных тире и стрелок
    body = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", body)
    check("no long dash/arrow chars in html text", not re.search(r"[\u2014\u2013\u2192\u2190\u21d2]", text))
    check("no double spaces in visible text markers", "&nbsp;&nbsp;" not in text)
    vk_reviews = ["Анастасия Кирилловых", "Ольга Одинцова", "Ольга Широкова", "Анастасия Столбова", "Ирина Русских", "Вера Рубцова"]
    avito_reviews = ["Олег Рихтер", "Елена", "Григорий", "Татьяна", "Анастасия", "Светлана", "Ирина"]
    review_cards = re.findall(r'<article class="review\b', html)
    check("all 13 reviews present",
          all(name in html for name in vk_reviews + avito_reviews) and len(review_cards) == 13,
          f"{len(review_cards)} review cards")
    shots = len(re.findall(r'class="review__shot["\s]', html)) + len(re.findall(r'class="review__proof"', html))
    lb_links = len(re.findall(r'data-lightbox(?=[\s>])', html))
    check("all reviews have screenshots", shots == 13 and lb_links == 13, f"{shots} screenshots, {lb_links} lightbox links")
    check("non-repair Avito reviews filtered out",
          not any(x in html for x in ["Семён Левский", "where's nice", "kaikaixx", "Usoso"]))
    check("review source links present",
          "https://vk.ru/reviews-236517198" in html and "avito.ru/user/ff8417831c1816ed9ea5d39f67abb1f7/profile" in html)
    check("no letter avatars left", "avatar--initials" not in html and html.count('images/avatars/') == 9,
          f"{html.count('images/avatars/')} avatar photos")
    check("consent checkbox present and unchecked",
          'name="consent"' in html and 'required' in re.search(r'<input[^>]*name="consent"[^>]*>', html).group(0)
          and 'checked' not in re.search(r'<input[^>]*name="consent"[^>]*>', html).group(0)
          and 'href="privacy.html"' in html and 'href="consent.html"' in html)
    check("prototype notice in cookie banner",
          "демонстрационный прототип" in html.lower() and "cookie не собираются" in html
          and 'data-cookie-close' in html and "data-cookie-action" not in html)
    check("prototype disclaimer in footer and form",
          "Демонстрационный прототип" in html and "форма ничего не&nbsp;отправляет" in html
          and "Демо-режим" in html and "Заявка отправлена" not in html)
    check("legal footer links present",
          all(f'href="{p}"' in html for p in ("privacy.html", "consent.html", "cookies.html", "terms.html")))
    check("cookie.js included", 'src="js/cookie.js"' in html)

    legal_pages = {
        "privacy.html": ["152-ФЗ", "Прозоров Сергей", "Театральная площадь", "10 рабочих дней", "GitHub Pages", "демонстрационный прототип"],
        "consent.html": ["согласие", "Прозоров", "отзыв", "30 дней", "чекбокс", "демонстрационный прототип"],
        "cookies.html": ["cookie не собираются", "демонстрационный прототип", "не является действующим", "localStorage"],
        "terms.html": ["публичной офертой", "Пользовательское соглашение", "интеллектуальной", "Персональные данные", "демонстрационный прототип"],
    }
    for page, needles in legal_pages.items():
        p = BASE / page
        if not p.exists():
            check(f"legal page {page} exists", False)
            continue
        h = p.read_text(encoding="utf-8")
        check(f"legal page {page} exists", True)
        check(f"legal {page} lang/title/description/h1",
              '<html lang="ru">' in h and "<title>" in h and 'name="description"' in h and len(re.findall(r"<h1[ >]", h)) == 1)
        check(f"legal {page} required content", all(n.lower() in h.lower() for n in needles), [n for n in needles if n.lower() not in h.lower()])
        check(f"legal {page} local assets exist",
              all((BASE / a).exists() for a in re.findall(r'(?:src|href)="((?!https?:|#|tel:|mailto:)[^"]+)"', h)))
        check(f"legal {page} target blank rel noopener",
              all('rel="noopener"' in a for a in re.findall(r"<a\b[^>]*target=\"_blank\"[^>]*>", h)))
        check(f"legal {page} no external assets",
              not re.search(r'(?:href|src)="https?://(?!vk\.ru|vk\.me|wa\.me|(?:www\.)?avito\.ru|sitesanddesign\.ru|zhibinov\.github\.io)', h))
        check(f"legal {page} cookie banner + script",
              'data-cookie-close' in h and 'cookie не собираются' in h and 'src="js/cookie.js"' in h)
        check(f"legal {page} no emoji/long dashes",
              not re.search(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", h)
              and not re.search(r"[\u2014\u2013\u2192\u2190\u21d2]", re.sub(r"<[^>]+>", " ", h)))
        check(f"legal {page} footer cross-links",
              all(f'href="{q}"' in h for q in ("privacy.html", "consent.html", "cookies.html", "terms.html")))


def prepare_page(pg, url, width):
    pg.goto(url, wait_until="networkidle", timeout=90000)
    pg.wait_for_timeout(400)
    pg.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
    try:
        pg.click('#cookie [data-cookie-close]', timeout=900)
    except Exception:
        pass
    # прокрутить, чтобы подгрузились lazy-картинки и сработали reveal
    h = pg.evaluate("document.documentElement.scrollHeight")
    y = 0
    while y < h:
        pg.evaluate(f"window.scrollTo(0, {y})")
        pg.wait_for_timeout(90)
        y += 500
        h = pg.evaluate("document.documentElement.scrollHeight")
    pg.evaluate("window.scrollTo(0, 0)")
    pg.wait_for_timeout(400)
    pg.evaluate("document.querySelectorAll('[data-reveal]').forEach(e => e.classList.add('is-in'))")
    pg.wait_for_timeout(350)


def layout_checks(browser, url):
    for w in WIDTHS:
        ctx = browser.new_context(viewport={"width": w, "height": 900 if w > 600 else 844}, locale="ru-RU")
        pg = ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        prepare_page(pg, url, w)
        m = pg.evaluate("""() => {
          const cw = document.documentElement.clientWidth;
          const vis = el => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; };
          const clippedByAncestor = el => {
            let n = el.parentElement;
            while (n && n !== document.documentElement) {
              const s = getComputedStyle(n);
              if (/(hidden|clip|auto|scroll)/.test(s.overflowX)) return true;
              n = n.parentElement;
            }
            return false;
          };
          const over = [];
          document.querySelectorAll('body *').forEach(el => {
            if (!vis(el) || el.closest('[hidden]')) return;
            const s = getComputedStyle(el);
            if (s.position === 'fixed') return;
            const r = el.getBoundingClientRect();
            if ((r.right > cw + 1 || r.left < -1) && !clippedByAncestor(el)) {
              over.push((el.className && typeof el.className === 'string' ? el.className.split(' ')[0] : el.tagName) + ':' + Math.round(r.left) + '..' + Math.round(r.right));
            }
          });
          const nowrap = ['.logo__name', '.btn', '.header__phone', '.price-list__price', '.service-card__price', '.about__badge b', '.about__facts b', '.project__meta', '.project__link', '.project__count', '.works__stats li', '.reviews__more b', '.contact__phone', '.mobile-menu__phone', '.gallery__title'];
          const clipped = [];
          nowrap.forEach(sel => document.querySelectorAll(sel).forEach(el => {
            if (!vis(el)) return;
            if (el.scrollWidth > el.clientWidth + 1) clipped.push(sel);
          }));
          const titleFit = (() => {
            const el = document.querySelector('.hero__title');
            if (!el) return { ok: false };
            const r = el.getBoundingClientRect(), s = getComputedStyle(el);
            const lh = parseFloat(s.lineHeight);
            return { ok: el.scrollWidth <= el.clientWidth + 1 && r.right <= document.documentElement.clientWidth + 1, lines: Math.round(r.height / lh), fs: parseFloat(s.fontSize) };
          })();
          const h1Font = getComputedStyle(document.querySelector('h1')).fontFamily;
          const adv = (() => {
            const items = [...document.querySelectorAll('.hero__points li')];
            const parent = document.querySelector('.hero__content');
            const pr = parent ? parent.getBoundingClientRect() : null;
            return {
              count: items.length,
              icons: document.querySelectorAll('.hero__points .hero__point-icon svg').length,
              fs: items.length ? Math.min(...items.map(el => parseFloat(getComputedStyle(el.querySelector('b')).fontSize))) : 0,
              inside: pr ? items.every(el => { const r = el.getBoundingClientRect(); return r.left >= pr.left - 1 && r.right <= pr.right + 1; }) : false
            };
          })();
          const tokens = (() => {
            const s = getComputedStyle(document.documentElement);
            return { ink: s.getPropertyValue('--ink').trim(), paper: s.getPropertyValue('--paper').trim(), orange: s.getPropertyValue('--orange').trim(), amber: s.getPropertyValue('--amber').trim() };
          })();
          const priceBad = [];
          document.querySelectorAll('.price-list__price, .about__facts b').forEach(el => {
            const fs = parseFloat(getComputedStyle(el).fontSize); const r = el.getBoundingClientRect();
            if (r.height > fs * 1.55) priceBad.push(el.textContent.trim());
          });
          const phoneBad = [];
          document.querySelectorAll('.contact__phone, .header__phone, .mobile-menu__phone, .modal__phone').forEach(el => {
            if (!vis(el)) return;
            const fs = parseFloat(getComputedStyle(el).fontSize); const r = el.getBoundingClientRect();
            if (r.height > fs * 1.55) phoneBad.push(el.textContent.trim());
          });
          const dateBad = [];
          document.querySelectorAll('.review__author span').forEach(el => {
            if (!vis(el)) return;
            const lh = parseFloat(getComputedStyle(el).lineHeight); const r = el.getBoundingClientRect();
            if (r.height > lh * 1.45 || el.scrollWidth > el.clientWidth + 1) dateBad.push(el.textContent.trim());
          });
          const footerBad = [];
          document.querySelectorAll('.review__footer--plain').forEach(f => {
            const av = f.querySelector('.avatar'), au = f.querySelector('.review__author');
            if (!av || !au || !vis(av) || !vis(au)) return;
            const ra = av.getBoundingClientRect(), rb = au.getBoundingClientRect();
            const sameLine = rb.left >= ra.right - 1 && Math.abs((ra.top + ra.bottom) / 2 - (rb.top + rb.bottom) / 2) <= ra.height / 2 + 2;
            if (getComputedStyle(f).flexWrap !== 'nowrap' || !sameLine) footerBad.push((au.querySelector('b') || {}).textContent || '?');
          });
          const broken = [...document.images].filter(i => vis(i) && (!i.complete || !i.naturalWidth)).map(i => i.getAttribute('src'));
          const pairOverlap = [];
          const pairs = [
            ['.hero__content', '.hero__visual'], ['.feature__media', '.feature__body'],
            ['.services__grid', '.price-band'], ['.about__media', '.about__content'],
            ['.flow', '.process__terms'],
            ['.price-band__head', '.price-list'], ['.reviews__grid > .review--main', '.reviews__side'],
            ['.reviews__side', '.reviews__row'], ['.reviews__grid > .review--main', '.reviews__row'],
            ['.contact__text', '.contact__actions'], ['.section-head', '.feature'],
            ['.section-head', '.reviews__grid'], ['.contact__inner', '.footer']
          ];
          const inter = (a, b) => !(a.right <= b.left + 1 || b.right <= a.left + 1 || a.bottom <= b.top + 1 || b.bottom <= a.top + 1);
          pairs.forEach(([sa, sb]) => {
            const a = document.querySelector(sa), b = document.querySelector(sb);
            if (!a || !b || !vis(a) || !vis(b)) return;
            const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
            if (inter(ra, rb)) pairOverlap.push(sa + ' x ' + sb);
          });
          const root = document.documentElement;
          return {
            sw: root.scrollWidth, cw, sh: root.scrollHeight,
            over: over.slice(0, 8), clipped: [...new Set(clipped)],             priceBad, phoneBad, dateBad, footerBad, broken,
            pairOverlap, fonts: document.fonts.status, titleFit, h1Font, tokens, adv,
            h1: document.querySelectorAll('h1').length,
            secret: [...document.querySelectorAll('[data-reveal]')].filter(e => !e.classList.contains('is-in')).length
          };
        }""")
        tag = f"{w}px"
        check(f"{tag} no horizontal scroll", m["sw"] <= m["cw"] + 1, f"{m['sw']}/{m['cw']}")
        check(f"{tag} no unclipped elements outside viewport", not m["over"], m["over"])
        check(f"{tag} nowrap elements not clipped", not m["clipped"], m["clipped"])
        check(f"{tag} prices single line", not m["priceBad"], m["priceBad"])
        check(f"{tag} phones single line", not m["phoneBad"], m["phoneBad"])
        check(f"{tag} review dates single line", not m["dateBad"], m["dateBad"])
        check(f"{tag} review footers aligned consistently", not m["footerBad"], m["footerBad"])
        check(f"{tag} images loaded", not m["broken"], m["broken"])
        check(f"{tag} no block overlaps", not m["pairOverlap"], m["pairOverlap"])
        check(f"{tag} fonts loaded", m["fonts"] == "loaded", m["fonts"])
        check(f"{tag} h1 uses Montserrat", "Montserrat" in m["h1Font"], m["h1Font"])
        check(f"{tag} brand tokens applied", m["tokens"] == {"ink": "#033d4e", "paper": "#faf2db", "orange": "#ea6714", "amber": "#f2a51c"}, m["tokens"])
        check(f"{tag} hero title fits without clipping", m["titleFit"].get("ok") and 2 <= m["titleFit"].get("lines", 0) <= 4, m["titleFit"])
        check(f"{tag} hero advantages: 3 icons, larger text, inside column",
              m["adv"]["count"] == 3 and m["adv"]["icons"] == 3 and m["adv"]["fs"] >= 15 and m["adv"]["inside"], m["adv"])
        check(f"{tag} one h1", m["h1"] == 1)
        check(f"{tag} all reveals shown", m["secret"] == 0, m["secret"])
        check(f"{tag} no js errors", not errors, errors[:2])
        sig = pg.evaluate("""() => {
          const el = document.querySelector('.footer__made');
          const a = el && el.querySelector('a');
          if (!el || !a) return null;
          const r = el.getBoundingClientRect(), s = getComputedStyle(el);
          const lh = parseFloat(s.lineHeight), pad = parseFloat(s.paddingTop) + parseFloat(s.paddingBottom);
          const lines = Math.round((r.height - pad) / lh);
          return {vis: r.width > 0 && r.height > 0, lines, left: r.left, right: r.right, cw: document.documentElement.clientWidth,
                  text: el.textContent.trim(), href: a.href, rel: a.rel, target: a.target, scrollOver: el.scrollWidth > el.clientWidth + 1};
        }""")
        check(f"{tag} developer signature visible one line",
              bool(sig) and sig["vis"] and sig["lines"] == 1 and not sig["scrollOver"] and sig["left"] >= 0 and sig["right"] <= sig["cw"] + 1
              and "СайтыиДизайн.рф" in sig["text"] and sig["href"].rstrip("/") == "https://sitesanddesign.ru"
              and sig["rel"] == "noopener" and sig["target"] == "_blank", sig)

        # отступы между ключевыми блоками при вертикальной раскладке
        gaps = pg.evaluate("""() => {
          const g = (a, b) => { const ra = document.querySelector(a).getBoundingClientRect(); const rb = document.querySelector(b).getBoundingClientRect();
            return {dx: Math.round(rb.left - ra.right), dy: Math.round(rb.top - ra.bottom)}; };
          const price = document.querySelector('.price-band').getBoundingClientRect();
          const works = document.querySelector('#works').getBoundingClientRect();
          const rev = document.querySelector('.reviews__grid').getBoundingClientRect();
          const reviews = document.querySelector('#reviews').getBoundingClientRect();
          const foot = document.querySelector('.footer').getBoundingClientRect();
          const contact = document.querySelector('#contact').getBoundingClientRect();
          return {
            hero: g('.hero__content', '.hero__visual'),
            feature: g('.feature__media', '.feature__body'),
            about: g('.about__media', '.about__content'),
            worksBottom: Math.round(works.bottom - price.bottom),
            reviewsBottom: Math.round(reviews.bottom - rev.bottom),
            contactTop: Math.round(foot.top - contact.top),
            cardBody: g('.feature__hint', '.feature__body')
          };
        }""")
        # если блоки друг под другом, между ними должен быть зазор
        for key, min_gap in (("hero", 24), ("feature", 24), ("about", 24)):
            g = gaps[key]
            if g["dx"] < 10:  # вертикальная раскладка
                check(f"{tag} {key} stacking gap", g["dy"] >= min_gap, g)
        check(f"{tag} works bottom padding", gaps["worksBottom"] >= 36, gaps["worksBottom"])
        check(f"{tag} reviews bottom padding", gaps["reviewsBottom"] >= 36, gaps["reviewsBottom"])

        if w in (1440, 768, 390, 320):
            pg.screenshot(path=str(QA / f"full_{w}.png"), full_page=True)
            pg.evaluate("window.scrollTo(0,0)")
            pg.wait_for_timeout(250)
            pg.screenshot(path=str(QA / f"hero_{w}.png"))
        ctx.close()


def interaction_checks(browser, url):
    # ---------- 1440: модалка, слайдер, лайтбокс, карточки ----------
    for w in (1440, 390, 320):
        ctx = browser.new_context(viewport={"width": w, "height": 900 if w > 600 else 844}, locale="ru-RU")
        pg = ctx.new_page()
        pg.goto(url, wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(300)
        pg.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
        try: pg.click('#cookie [data-cookie-close]', timeout=900)
        except Exception: pass

        # карточки кликабельны целиком
        clickable = pg.evaluate("""() => {
          const res = [];
          document.querySelectorAll('a.project').forEach(a => {
            a.scrollIntoView({block: 'center'});
            const img = a.querySelector('img'); const h = a.querySelector('h3');
            const tests = [img, h];
            tests.forEach(el => {
              const r = el.getBoundingClientRect();
              const x = r.left + r.width / 2, y = r.top + r.height / 2;
              const hit = document.elementFromPoint(x, y);
              res.push(!!(hit && hit.closest('a.project') === a));
            });
          });
          return res;
        }""")
        check(f"{w}px cards clickable by photo and title", all(clickable) and len(clickable) == 8, clickable)
        url_before = pg.url

        # слайдер до/после
        ba = pg.query_selector("[data-ba]")
        ba.scroll_into_view_if_needed()
        pg.wait_for_timeout(200)
        box = ba.bounding_box()
        pos0 = pg.eval_on_selector("[data-ba]", "el => getComputedStyle(el).getPropertyValue('--pos')")
        pg.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] / 2)
        pg.mouse.down()
        pg.mouse.move(box["x"] + box["width"] * 0.72, box["y"] + box["height"] / 2, steps=6)
        pg.mouse.up()
        pg.wait_for_timeout(150)
        pos1 = pg.eval_on_selector("[data-ba]", "el => getComputedStyle(el).getPropertyValue('--pos')")
        check(f"{w}px before/after drag works", pos0.strip() != pos1.strip() and abs(float(pos1.strip().rstrip('%')) - 72) < 8, f"{pos0.strip()} -> {pos1.strip()}")
        pg.focus(".ba__handle")
        pg.keyboard.press("ArrowLeft")
        val = pg.get_attribute(".ba__handle", "aria-valuenow")
        check(f"{w}px before/after keyboard works", val is not None and int(val) < 72, val)

        # галерея кейса: открытие по карточке, слайдер фото и видео
        pg.evaluate("window.scrollTo(0,0)")
        pg.locator("[data-gallery='moskovskaya']").first.click()
        pg.wait_for_timeout(350)
        check(f"{w}px gallery opens from featured button", pg.is_visible("#gallery"))
        check(f"{w}px gallery title", pg.inner_text("#gallery-title") == "Комната на Московской, 15")
        check(f"{w}px gallery counter 1/11", pg.inner_text("#gallery-counter").strip() == "1 / 11", pg.inner_text("#gallery-counter"))
        check(f"{w}px gallery first image loaded", pg.evaluate("(() => { const i = document.querySelector('#gallery-img'); return i.complete && i.naturalWidth > 0; })()"))
        check(f"{w}px gallery thumbs count", pg.evaluate("document.querySelectorAll('#gallery-thumbs .gallery__thumb').length") == 11)
        check(f"{w}px gallery page url unchanged", pg.url == url_before, pg.url)
        check(f"{w}px gallery scroll lock", pg.evaluate("document.body.classList.contains('no-scroll')"))
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(150)
        pg.keyboard.press("ArrowRight")
        pg.wait_for_timeout(250)
        check(f"{w}px gallery video slide visible", pg.is_visible("#gallery-video") and not pg.is_visible("#gallery-img"))
        check(f"{w}px gallery video src applied", pg.evaluate("(document.querySelector('#gallery-video').getAttribute('src') || '').endsWith('images/cases/moskovskaya/video.mp4')"))
        check(f"{w}px gallery counter 3/11", pg.inner_text("#gallery-counter").strip() == "3 / 11")
        check(f"{w}px gallery fits viewport", pg.evaluate("(() => { const r = document.querySelector('.gallery__dialog').getBoundingClientRect(); return r.left >= -1 && r.right <= innerWidth + 1 && r.top >= -1 && r.bottom <= innerHeight + 1; })()"))
        pg.keyboard.press("ArrowLeft")
        pg.wait_for_timeout(200)
        check(f"{w}px gallery photo returns", pg.is_visible("#gallery-img") and not pg.is_visible("#gallery-video") and pg.inner_text("#gallery-counter").strip() == "2 / 11")
        pg.locator("#gallery-thumbs .gallery__thumb").nth(6).click()
        pg.wait_for_timeout(200)
        check(f"{w}px gallery thumb jump", pg.inner_text("#gallery-counter").strip() == "7 / 11" and "Комната после ремонта" in pg.inner_text("#gallery-caption"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        check(f"{w}px gallery closes by Esc", not pg.is_visible("#gallery"))
        check(f"{w}px gallery scroll unlocked", not pg.evaluate("document.body.classList.contains('no-scroll')"))
        # открытие из карточки кейса
        pg.locator("a.project[data-gallery='kitchen']").click()
        pg.wait_for_timeout(350)
        check(f"{w}px card opens its gallery", pg.is_visible("#gallery") and pg.inner_text("#gallery-title") == "Кухня с новыми обоями" and pg.inner_text("#gallery-counter").strip() == "1 / 5")
        check(f"{w}px card gallery url unchanged", pg.url == url_before, pg.url)
        pg.locator("[data-gallery-next]").click()
        pg.wait_for_timeout(200)
        check(f"{w}px card gallery next works", pg.inner_text("#gallery-counter").strip() == "2 / 5")
        pg.locator(".gallery__close").click()
        pg.wait_for_timeout(200)
        check(f"{w}px gallery closes by close button", not pg.is_visible("#gallery"))
        # все кейсы открываются
        cases_ok = pg.evaluate("""() => Object.keys(window.PROZAROV_GALLERIES).map(k => {
          const items = window.PROZAROV_GALLERIES[k].items;
          return k + ':' + items.length + ':' + items.filter(i => i.type === 'video').length;
        })""")
        check(f"{w}px galleries data", len(cases_ok) == 5 and sum(int(x.split(':')[1]) for x in cases_ok) == 41, cases_ok)

        # модалка
        pg.evaluate("window.scrollTo(0,0)")
        pg.locator("[data-modal-open]:visible").first.click()
        pg.wait_for_timeout(350)
        check(f"{w}px modal opens", pg.is_visible("#measure-modal"))
        check(f"{w}px modal focus inside", pg.evaluate("document.querySelector('#measure-modal').contains(document.activeElement)"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        check(f"{w}px modal closes by Esc", not pg.is_visible("#measure-modal"))
        check(f"{w}px body scroll unlocked after modal", not pg.evaluate("document.body.classList.contains('no-scroll')"))

        pg.locator("[data-modal-open]:visible").first.click()
        pg.wait_for_timeout(250)
        pg.click("#measure-form button[type=submit]")
        pg.wait_for_timeout(150)
        check(f"{w}px modal validation error", pg.is_visible("#form-error"))
        pg.fill("#measure-form input[name=name]", "Павел")
        pg.fill("#measure-form input[name=phone]", "9536920399")
        pg.click("#measure-form button[type=submit]")
        pg.wait_for_timeout(150)
        check(f"{w}px consent required", pg.is_visible("#consent-error") and pg.is_visible("#measure-form"))
        pg.check("#measure-form input[name=consent]")
        pg.click("#measure-form button[type=submit]")
        pg.wait_for_timeout(200)
        check(f"{w}px modal success shown", pg.is_visible("#measure-success") and not pg.is_visible("#measure-form"))
        pg.click("#measure-success [data-modal-close]")
        pg.wait_for_timeout(200)
        check(f"{w}px modal closes after success", not pg.is_visible("#measure-modal"))

        # лайтбокс: скриншот открывается с нужной картинкой
        pg.evaluate("document.querySelector('.review__shot').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(200)
        pg.click(".review__shot")
        pg.wait_for_timeout(250)
        check(f"{w}px lightbox opens", pg.is_visible("#lightbox"))
        check(f"{w}px lightbox image matches review",
              pg.evaluate("(() => { const i = document.querySelector('#lightbox-img'); return i.src.endsWith('images/reviews/vk-anastasia-stolbova.jpg') && i.complete && i.naturalWidth > 0; })()"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        check(f"{w}px lightbox closes", not pg.is_visible("#lightbox"))
        pg.evaluate("document.querySelector('.review__proof').scrollIntoView({block:'center'})")
        pg.wait_for_timeout(200)
        pg.click(".review__proof")
        pg.wait_for_timeout(250)
        check(f"{w}px proof lightbox opens with its screenshot",
              pg.is_visible("#lightbox") and pg.evaluate("(() => { const i = document.querySelector('#lightbox-img'); return i.src.endsWith('images/reviews/vk-anastasia-kirillovykh.jpg') && i.complete && i.naturalWidth > 0; })()"))
        pg.keyboard.press("Escape")
        pg.wait_for_timeout(200)
        check(f"{w}px proof lightbox closes", not pg.is_visible("#lightbox"))
        ctx.close()

    # ---------- мобильное меню ----------
    for w in (390, 768):
        ctx = browser.new_context(viewport={"width": w, "height": 844}, locale="ru-RU")
        pg = ctx.new_page()
        pg.goto(url, wait_until="networkidle", timeout=90000)
        pg.wait_for_timeout(300)
        pg.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
        try: pg.click('#cookie [data-cookie-close]', timeout=900)
        except Exception: pass
        pg.click(".header .burger")
        pg.wait_for_timeout(350)
        check(f"{w}px mobile menu opens", pg.evaluate("document.querySelector('#mobile-menu').classList.contains('is-open')") and pg.get_attribute(".header .burger", "aria-expanded") == "true")
        check(f"{w}px mobile menu scroll lock", pg.evaluate("document.body.classList.contains('no-scroll')"))
        pg.click(".mobile-menu__nav a[href='#works']")
        pg.wait_for_timeout(900)
        check(f"{w}px mobile menu closes on link", not pg.evaluate("document.querySelector('#mobile-menu').classList.contains('is-open')"))
        y = pg.evaluate("window.scrollY")
        rect = pg.evaluate("document.querySelector('#works').getBoundingClientRect().top")
        check(f"{w}px anchor scroll not under header", rect >= 40 and y > 100, f"top={round(rect)} scrollY={round(y)}")
        ctx.close()

    # ---------- cookie / прототип ----------
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, locale="ru-RU")
    pg = ctx.new_page()
    pg.goto(url, wait_until="networkidle", timeout=90000)
    pg.wait_for_timeout(1600)
    check("prototype notice appears", pg.is_visible("#cookie"))
    check("prototype notice content",
          "демонстрационный прототип" in pg.inner_text("#cookie").lower()
          and "cookie не собираются" in pg.inner_text("#cookie")
          and pg.is_visible("#cookie [data-cookie-close]"))
    pg.click("#cookie [data-cookie-close]")
    pg.wait_for_timeout(200)
    check("prototype notice hides", not pg.is_visible("#cookie"))
    check("no cookie or localStorage written",
          pg.evaluate("document.cookie === '' && localStorage.length === 0 && sessionStorage.length === 0"))
    pg.reload(wait_until="networkidle")
    pg.wait_for_timeout(1600)
    check("prototype notice shows again without storage", pg.is_visible("#cookie"))
    ctx.close()

    # ---------- шапка при скролле + скрытие по ширине ----------
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ru-RU")
    pg = ctx.new_page()
    pg.goto(url, wait_until="networkidle", timeout=90000)
    pg.wait_for_timeout(300)
    pg.evaluate("document.documentElement.style.scrollBehavior = 'auto'")
    try: pg.click("#cookie-ok", timeout=900)
    except Exception: pass
    check("desktop nav visible", pg.is_visible(".nav"))
    pg.evaluate("window.scrollTo(0, 1400)")
    pg.wait_for_timeout(350)
    check("header gets scrolled state", pg.evaluate("document.querySelector('#header').classList.contains('is-scrolled')"))
    pg.click(".nav__link[href='#prices']")
    pg.wait_for_timeout(900)
    rect = pg.evaluate("document.querySelector('#prices').getBoundingClientRect().top")
    check("desktop anchor scroll not under header", rect >= 56, round(rect))
    ctx.close()


def legal_page_checks(browser, url):
    root = url.rsplit("/", 1)[0] + "/"
    pages = ["privacy.html", "consent.html", "cookies.html", "terms.html"]
    for w in (320, 390, 768, 1440):
        for page in pages:
            ctx = browser.new_context(viewport={"width": w, "height": 900 if w > 600 else 844}, locale="ru-RU")
            pg = ctx.new_page()
            errors = []
            pg.on("pageerror", lambda e: errors.append(str(e)))
            pg.goto(root + page, wait_until="networkidle", timeout=90000)
            pg.wait_for_timeout(300)
            try:
                pg.click('#cookie [data-cookie-close]', timeout=900)
            except Exception:
                pass
            m = pg.evaluate("""() => {
              const root = document.documentElement;
              const broken = [...document.images].filter(i => !i.complete || !i.naturalWidth).map(i => i.getAttribute('src'));
              return {
                sw: root.scrollWidth, cw: root.clientWidth,
                h1: document.querySelectorAll('h1').length,
                broken, fonts: document.fonts.status,
                text: document.body.innerText
              };
            }""")
            tag = f"{page} {w}px"
            check(f"{tag} no horizontal scroll", m["sw"] <= m["cw"] + 1, f"{m['sw']}/{m['cw']}")
            check(f"{tag} h1 and assets", m["h1"] == 1 and not m["broken"] and m["fonts"] == "loaded", m["broken"])
            check(f"{tag} no js errors", not errors, errors[:2])
            check(f"{tag} policy text visible", "Прозоров" in m["text"] and "персональных данных" in m["text"].lower())
            ctx.close()


def main():
    srv, url = start_server()
    static_checks(url)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        layout_checks(browser, url)
        interaction_checks(browser, url)
        legal_page_checks(browser, url)
        browser.close()
    srv.shutdown()
    print("\nTOTAL FAILS:", len(FAILS), FAILS if FAILS else "ALL GREEN")
    if FAILS:
        sys.exit(1)


if __name__ == "__main__":
    main()
