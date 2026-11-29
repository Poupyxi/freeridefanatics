#!/usr/bin/env python3
"""Generate localized editorial SEO guides without changing the homepage."""
from html import escape
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD_ENV = os.environ.get("RF_BUILD_ENV", "production").strip().lower()
IS_PREPROD = BUILD_ENV == "preprod"
BASE = os.environ.get("RF_SITE_URL", "https://preprod.ridersfanatics.com" if IS_PREPROD else "https://ridersfanatics.com").rstrip("/")
ROBOTS_META = "noindex,nofollow,noarchive" if IS_PREPROD else "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1"
UPDATED = os.environ.get("RF_SITE_UPDATED", "2026-10-04")
RIDER_COUNT = int(os.environ.get("RF_RIDER_COUNT", "0"))
STANDINGS = "competitions/uci-mtb-world-cup-dh-2026/standings.html"

# These files remain available as 301 redirect sources for old links, but a
# sitemap must only advertise their current canonical destinations.
REDIRECT_ONLY_PATHS = {
    "competitions/uci-mtb-world-cup-dh-2026/rounds/andorra-july.html",
    "competitions/uci-mtb-world-cup-dh-2026/rounds/la-thuile-italy-july.html",
    "competitions/uci-mtb-world-cup-dh-2026/rounds/leogang-austria-june.html",
    "competitions/uci-mtb-world-cup-dh-2026/rounds/loudenvielle-france-may.html",
    "competitions/uci-mtb-world-cup-dh-2026/rounds/mona-yongpyong-south-korea-may.html",
    "competitions/uci-mtb-world-cup-dh-2026/rounds/switzerland-june.html",
}

LANGS = {
"en": {
"name":"English","title":"World Cup Downhill Bike Setup Guide","meta":"Explore how professional downhill mountain bikes are set up for UCI World Cup racing: frames, suspension, brakes, wheels, tires and rider-specific choices.",
"label":"Professional downhill equipment guide","lead":"A World Cup downhill bike is not a catalogue build. It is a complete racing system, adjusted to the rider, track, weather and fractions of a second that decide a result.",
"sections":[
("What makes a World Cup DH setup different?",["Professional downhill bikes are built around control at race speed. Teams balance stability, grip, braking support and the ability to change direction on tracks that combine rocks, roots, compressions and large jumps. Two riders on the same frame may use different sizes, suspension tunes, cockpit dimensions and tire constructions.","The useful question is therefore not simply which product is best. It is why a rider uses it, under which conditions, and how the complete setup works together."]),
("Frame and geometry",["The frame establishes the bike’s dynamic character. Wheelbase, reach, head angle, chainstay length and wheel configuration influence stability and agility. Many current race bikes allow teams to modify geometry or choose between 29-inch wheels and a mixed 29/27.5 arrangement.","A longer bike can feel calm at speed, while a shorter configuration can help on tight tracks. The fastest option depends on rider height, technique and the demands of each venue."]),
("Suspension: grip, support and repeatability",["The fork and rear shock must absorb repeated impacts without using travel too quickly. Spring rate sets the base support; compression and rebound damping control how the bike moves through its travel and recovers between hits.","Race teams may adjust air pressure, coil rate, tokens, high- and low-speed damping, ride height and balance. Published settings should be treated as context, not as universal recommendations: rider weight, frame leverage ratio and track speed all matter."]),
("Brakes, wheels and tires",["Powerful four-piston brakes and large rotors help manage heat on long descents, but lever feel and modulation are just as important as maximum power. Wheels must combine impact resistance, accurate tracking and serviceability.","Tires can change between practice and race runs. Tread pattern, rubber compound, casing and pressure determine grip and rolling behaviour. Wet roots, loose dust and sharp rocks require very different compromises, which is why tire choice is one of the most track-dependent parts of a setup."]),
("Cockpit, drivetrain and contact points",["Handlebar width, rise, stem length, lever angle, pedal system and crank length shape the rider’s position. These details affect weight distribution and fatigue more than their size suggests. Downhill drivetrains prioritise chain retention, impact resistance and consistent shifts over a wide climbing range.","Contact points are personal. A professional rider’s measurements are valuable reference data, but copying them without considering body dimensions and riding style rarely produces the same result."]),
("How RidersFanatics tracks equipment",["RidersFanatics connects rider profiles, race results and publicly identifiable equipment. Setups are updated when verified changes are found through team information, manufacturer material and public race coverage. Because prototypes and race-day changes are common, equipment data should be read as a documented snapshot rather than a permanent specification.","Use the rider directory to inspect individual builds and the standings to understand the sporting context behind equipment rankings."])],
"faq":[("Is professional DH equipment suitable for amateur riders?","Often yes, but professional settings are not automatically suitable. Start from manufacturer recommendations and adapt for weight, ability and terrain."),("Why do setups change between races?","Tracks vary in speed, gradient, grip and impact severity. Teams adjust geometry, suspension and tires to preserve control and speed."),("Does the equipment with the most points mean it is the best?","No. Combined points show sporting presence and results, not an objective product test. Sponsorship and the number of riders using a product also influence the ranking.")],
"cta1":"Explore all riders","cta2":"View 2026 standings","toc":"In this guide","langlabel":"Languages","updated":"Editorial guide · Updated 10 August 2026"},
}

# English-only site: other guide languages are retired (301 to /guides/en/ in .htaccess).
ORDER = ["en"]
HREFLANG = {}
SEO_TITLES = {
    "en": "World Cup DH Bike Setup Guide",
}

def page(lang, d):
    path = f"/guides/{lang}/"
    alternates = ""
    article = {"@context":"https://schema.org","@type":"Article","headline":d["title"],"description":d["meta"],"inLanguage":HREFLANG.get(lang, lang),"dateModified":UPDATED,"author":{"@type":"Organization","name":"RidersFanatics"},"publisher":{"@type":"Organization","name":"RidersFanatics"},"mainEntityOfPage":BASE+path}
    faq = {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in d["faq"]]}
    breadcrumb = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{"@type":"ListItem","position":1,"name":"RidersFanatics","item":BASE+"/"},{"@type":"ListItem","position":2,"name":d["title"],"item":BASE+path}]}
    sections = "\n".join(f'<section id="s{i}"><h2>{escape(h)}</h2>'+"".join(f'<p>{escape(p)}</p>' for p in ps)+"</section>" for i,(h,ps) in enumerate(d["sections"],1))
    toc = "".join(f'<a href="#s{i}">{escape(h)}</a>' for i,(h,_) in enumerate(d["sections"],1))
    season_switch = ""
    season_script = ""
    season_scope = ""
    winter_counter = ""
    season_routes = {"competitions": "", "riders": "", "equipment": ""}
    header_logo = '<img class="site-brand-logo" src="../../assets/img/brand/freeride-fanatics-summer.png" alt="" width="48" height="48">'
    footer_logo = '<img class="site-brand-logo" src="../../assets/img/brand/freeride-fanatics-summer.png" alt="" width="28" height="28">'
    if IS_PREPROD:
        season_switch = ('<button class="season-switch" type="button" role="switch" '
                         'aria-label="Switch to Winter season" aria-checked="false" hidden></button>')
        season_script = '<script src="../../assets/js/season-routing.js"></script>'
        season_scope = ' data-season-scope="summer"'
        winter_counter = '<span class="icon-btn" data-season-scope="winter" hidden>Winter</span>'
        season_routes = {
            "competitions": ' data-season-route="competitions"',
            "riders": ' data-season-route="riders"',
            "equipment": ' data-season-route="equipment"',
        }
        header_logo = ('<span class="season-logo-pair">' + header_logo +
                       '<img class="site-brand-logo season-winter-logo" src="../../assets/img/brand/freeride-fanatics-winter.png" alt="" width="48" height="48"></span>')
        footer_logo = ('<span class="season-logo-pair">' + footer_logo +
                       '<img class="site-brand-logo season-winter-logo" src="../../assets/img/brand/freeride-fanatics-winter.png" alt="" width="28" height="28"></span>')
    faqs = "".join(f'<details><summary>{escape(q)}</summary><p>{escape(a)}</p></details>' for q,a in d["faq"])
    if lang == "en":
        hero = f'''<header class="guide-hero guide-hero-feature"><div class="wrap guide-hero-grid"><div class="guide-hero-copy"><div class="label">{escape(d["label"])}</div><h1>{escape(d["title"])}</h1><p class="lead">How professional downhill bikes are adjusted to the rider, track and race conditions.</p><div class="guide-hero-footer"><div class="hero-ctas guide-hero-actions"><a class="btn btn-solid" href="../../riders.html#grid">Explore rider setups</a><a class="btn" href="../../compare.html">Compare equipment</a></div><div class="guide-meta"><span>RidersFanatics</span><time datetime="{UPDATED}">Updated 10 August 2026</time></div></div></div></div></header>'''
    else:
        hero = f'''<header class="guide-hero"><div class="wrap"><div class="label">{escape(d["label"])}</div><h1>{escape(d["title"])}</h1><p class="lead">{escape(d["lead"])}</p><div class="guide-meta"><span>RidersFanatics</span><time datetime="{UPDATED}">{escape(d["updated"])}</time><span>UCI MTB World Cup DH</span></div></div></header>'''
    return f'''<!DOCTYPE html>
<html lang="{HREFLANG.get(lang, lang)}"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{escape(SEO_TITLES[lang])} | RidersFanatics</title><meta name="description" content="{escape(d["meta"], quote=True)}"><meta name="robots" content="{ROBOTS_META}">
<link rel="canonical" href="{BASE}{path}">{alternates}
<meta property="og:type" content="article"><meta property="og:site_name" content="RidersFanatics"><meta property="og:title" content="{escape(d["title"], quote=True)}"><meta property="og:description" content="{escape(d["meta"], quote=True)}"><meta property="og:url" content="{BASE}{path}"><meta property="og:image" content="{BASE}/assets/img/og-default.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{BASE}/assets/img/og-default.png"><link rel="icon" href="../../assets/img/favicon.ico" sizes="any"><link rel="apple-touch-icon" href="../../assets/img/brand/freeride-fanatics-summer-180.png"><script type="application/ld+json">{json.dumps(article,ensure_ascii=False)}</script><script type="application/ld+json">{json.dumps(faq,ensure_ascii=False)}</script><script type="application/ld+json">{json.dumps(breadcrumb,ensure_ascii=False)}</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Archivo+Black&family=Space+Mono:wght@400;700&family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet"><link rel="stylesheet" href="../../assets/css/style.css?v=20260825-guide-flags"></head>
<body class="guide-page"><a class="skip-link" href="#main-content">Skip to main content</a>
<header><div class="wrap nav-row"><a class="logo" href="../../">{header_logo}RIDERSFANATICS</a><nav class="links" id="primary-navigation" aria-label="Primary navigation"><a href="../../competitions.html"{season_routes['competitions']}>Competitions</a><a href="../../riders.html#grid"{season_routes['riders']}>Riders</a><a href="../../equipment.html"{season_routes['equipment']}>Equipment</a><a href="../../#faq">FAQ</a></nav><div class="nav-icons">{season_switch}<span class="icon-btn"{season_scope}>{RIDER_COUNT} Riders</span>{winter_counter}<button class="nav-toggle" type="button" aria-label="Open navigation menu" aria-expanded="false" aria-controls="primary-navigation"><span></span><span></span><span></span></button></div></div></header>
<main id="main-content"><article>{hero}
<div class="wrap guide-layout"><div class="guide-content">{sections}<section class="guide-faq"><h2>FAQ</h2>{faqs}</section><div class="guide-callout"><strong>RidersFanatics</strong><p>{escape(d["lead"])}</p></div><div class="hero-ctas"><a class="btn btn-solid" href="../../riders.html#grid">{escape(d["cta1"])}</a><a class="btn" href="../../{STANDINGS}">{escape(d["cta2"])}</a></div></div>
<aside class="guide-sidebar" aria-label="{escape(d["toc"],quote=True)}"><div class="guide-card"><h2>{escape(d["toc"])}</h2>{toc}</div></aside></div></article></main>
<footer><div class="wrap footer-row"><a class="footer-logo" href="../../">{footer_logo}RIDERSFANATICS</a><nav class="footer-links" aria-label="Footer navigation"><a href="../../riders.html#grid"{season_routes['riders']}>Riders</a><a href="../../competitions.html"{season_routes['competitions']}>Competitions</a><a href="../../equipment.html"{season_routes['equipment']}>Equipment</a><a href="../../brands.html"{season_scope}>Brands</a><a href="../../contact.html">Contact</a><a href="../../privacy.html">Privacy</a></nav><span class="footer-copy">&copy; 2026 RidersFanatics</span></div><div class="wrap footer-updated">{escape(d["updated"])}</div></footer><script src="../../assets/js/site.js"></script>{season_script}</body></html>'''

for code in ORDER:
    target = ROOT / "guides" / code / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(page(code, LANGS[code]), encoding="utf-8")

pages = sorted(ROOT.glob("*.html"))
pages += sorted((ROOT / "riders").glob("*.html"))
pages += sorted((ROOT / "equipment").glob("*.html"))
pages += sorted((ROOT / "competitions").rglob("*.html"))
if (ROOT / "winter").is_dir():
    pages += sorted((ROOT / "winter").rglob("*.html"))
pages += [ROOT / "guides" / code / "index.html" for code in ORDER]
xml_rows = []
for item in pages:
    rel = item.relative_to(ROOT).as_posix()
    page_source = item.read_text(encoding="utf-8", errors="ignore")
    if (rel == "competitions/red-bull-cerro-abajo-2026/standings.html"
            or rel == "favorites.html"
            or rel in REDIRECT_ONLY_PATHS):
        continue
    if re.search(r'<meta\s+name="robots"\s+content="[^"]*noindex', page_source, re.I):
        continue
    if rel == "index.html":
        url = BASE + "/"
    elif rel.endswith("/index.html"):
        url = BASE + "/" + rel[:-10]
    else:
        url = BASE + "/" + rel
    links = ""
    xml_rows.append(f"<url><loc>{url}</loc>{links}</url>")
(ROOT / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" '
    'xmlns:xhtml="http://www.w3.org/1999/xhtml">\n' +
    "\n".join(xml_rows) + "\n</urlset>\n", encoding="utf-8"
)
(ROOT / "robots.txt").write_text(
    "User-agent: *\nDisallow: /\n" if IS_PREPROD else f"User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n",
    encoding="utf-8",
)
print(f"Generated {len(ORDER)} localized SEO guides")
