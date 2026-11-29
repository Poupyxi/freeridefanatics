#!/usr/bin/env node
/*
 * Audit responsive smartphone de RidersFanatics.
 *
 * Rend chaque type de page à plusieurs largeurs de téléphone (Chromium via
 * Playwright) et détecte :
 *   - débordement horizontal (scroll latéral de la page) et l'élément fautif
 *   - images qui débordent ou sont déformées
 *   - zones tactiles trop petites ou masquées par un autre élément
 *   - texte trop petit, champs de formulaire < 16 px (zoom iOS)
 *   - texte coupé / contenu masqué par overflow:hidden
 *   - textes qui se chevauchent
 *   - éléments fixes qui couvrent trop l'écran
 *   - menus, listes déroulantes et popups qui sortent de l'écran ou ne s'ouvrent pas
 *   - erreurs JavaScript
 *
 * Usage :
 *   node tests/mobile-responsive-audit.js --dir . --out tmp/mobile-audit
 *   node tests/mobile-responsive-audit.js --base https://ridersfanatics.com --pages-from . --out tmp/prod
 * Options :
 *   --dir <dossier>        site construit localement (un serveur statique est lancé)
 *   --base <url>           site distant (sans mot de passe)
 *   --pages-from <dossier> liste des pages à tester sur --base (par défaut : --dir)
 *   --widths 320,375,390,414
 *   --all                  toutes les pages au lieu d'un échantillon par type
 *   --lang en,fr           langues d'interface à tester (fr = aperçu français de la preprod)
 *   --no-interactions      ne pas ouvrir les menus / popups
 *   --screenshots          capture du premier écran de chaque page à chaque largeur
 *   --only <regex>         ne tester que les chemins correspondants
 */
'use strict';

const fs = require('fs');
const path = require('path');
const http = require('http');
const { chromium } = require('playwright');

// ---------------------------------------------------------------- options
function parseArgs(argv) {
  const opts = {
    widths: [320, 375, 390, 414],
    out: 'tmp/mobile-audit',
    all: false,
    langs: ['en'],
    interactions: true,
    screenshots: false,
    only: null,
  };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    const next = () => argv[++i];
    if (a === '--dir') opts.dir = next();
    else if (a === '--base') opts.base = next().replace(/\/?$/, '/');
    else if (a === '--pages-from') opts.pagesFrom = next();
    else if (a === '--out') opts.out = next();
    else if (a === '--widths') opts.widths = next().split(',').map(Number).filter(Boolean);
    else if (a === '--all') opts.all = true;
    else if (a === '--lang') opts.langs = next().split(',').map((s) => s.trim()).filter(Boolean);
    else if (a === '--no-interactions') opts.interactions = false;
    else if (a === '--screenshots') opts.screenshots = true;
    else if (a === '--only') opts.only = new RegExp(next());
    else if (a === '--label') opts.label = next();
    else { console.error('Option inconnue : ' + a); process.exit(2); }
  }
  if (!opts.dir && !opts.base) { console.error('Indiquez --dir ou --base'); process.exit(2); }
  return opts;
}

// ---------------------------------------------------------------- pages
const SKIP_DIRS = new Set(['node_modules', 'assets', 'data', 'deploy', 'scripts', 'tests', 'tmp', '.git', '.github', '.claude']);

function walkHtml(root) {
  const out = [];
  (function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      if (entry.name.startsWith('.') || SKIP_DIRS.has(entry.name)) continue;
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.name.endsWith('.html')) out.push(path.relative(root, full).split(path.sep).join('/'));
    }
  })(root);
  return out.sort();
}

function pageType(p) {
  if (p === 'index.html') return 'accueil';
  if (/^riders\/[^/]+\.html$/.test(p)) return 'page rider';
  if (p === 'riders.html' || p === 'winter/riders.html' || p === 'winter/riders/index.html') return 'liste riders';
  if (/^equipment\/[^/]+\.html$/.test(p)) return 'catégorie équipement';
  if (/equipment\.html$/.test(p)) return 'équipement';
  if (/^guides\//.test(p)) return 'guide (' + p.split('/')[1] + ')';
  if (/\/rounds\//.test(p)) return 'manche de compétition';
  if (/^competitions\//.test(p) || /competitions\.html$/.test(p)) return 'compétitions';
  if (/^teams\/[^/]+\/(?!index)[^/]+\.html$/.test(p)) return 'page équipe';
  if (/^teams/.test(p)) return 'équipes';
  return 'page fixe';
}

function selectPages(all, opts) {
  let pages = all.filter((p) => p !== '404.html' || true);
  if (opts.only) pages = pages.filter((p) => opts.only.test(p));
  if (opts.all) return pages;
  // Échantillon : toutes les pages uniques + quelques exemples par type répétitif.
  const limits = { 'page rider': 4, 'catégorie équipement': 3, 'manche de compétition': 3, 'page équipe': 3 };
  const count = {};
  return pages.filter((p) => {
    const t = pageType(p);
    if (!(t in limits)) return true;
    count[t] = (count[t] || 0) + 1;
    return count[t] <= limits[t];
  });
}

// ---------------------------------------------------------------- serveur statique
const MIME = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'application/javascript',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.avif': 'image/avif', '.gif': 'image/gif',
  '.ico': 'image/x-icon', '.woff2': 'font/woff2', '.woff': 'font/woff', '.txt': 'text/plain', '.xml': 'application/xml',
};
function serve(root) {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      let p = decodeURIComponent(new URL(req.url, 'http://x').pathname);
      let file = path.join(root, p);
      if (!file.startsWith(path.resolve(root))) { res.writeHead(403); return res.end(); }
      try {
        if (fs.statSync(file).isDirectory()) file = path.join(file, 'index.html');
      } catch (e) {
        if (fs.existsSync(file + '.html')) file += '.html';
      }
      fs.readFile(file, (err, data) => {
        if (err) { res.writeHead(404); return res.end('not found'); }
        res.writeHead(200, { 'content-type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream' });
        res.end(data);
      });
    });
    server.listen(0, '127.0.0.1', () => resolve(server));
  });
}

// ---------------------------------------------------------------- analyse dans la page
// Exécutée dans le navigateur. Renvoie une liste de constats bruts.
function inPageAudit(arg) {
  const phase = arg.phase;
  const scopeSel = arg.scope || null;
  const inScope = (el) => !scopeSel || !!el.closest(scopeSel);
  const vw = document.documentElement.clientWidth;
  const vh = window.innerHeight;
  const issues = [];
  const MAX_PER_CHECK = 40;
  const counts = {};
  function push(issue) {
    counts[issue.check] = (counts[issue.check] || 0) + 1;
    if (counts[issue.check] > MAX_PER_CHECK) return;
    issue.phase = phase;
    issues.push(issue);
  }

  function cssPath(el) {
    const parts = [];
    let node = el;
    for (let depth = 0; node && node.nodeType === 1 && depth < 4; depth++) {
      let part = node.tagName.toLowerCase();
      if (node.id && !/\d{3,}/.test(node.id)) { part += '#' + node.id; parts.unshift(part); break; }
      const cls = Array.from(node.classList).filter((c) => !/^(in-view|reveal|open|active|is-|js-)/.test(c) && !/\d{3,}/.test(c)).slice(0, 2);
      if (cls.length) part += '.' + cls.join('.');
      parts.unshift(part);
      if (node === document.body) break;
      node = node.parentElement;
    }
    return parts.join(' > ');
  }
  function signature(el) {
    // Sélecteur court et stable, utilisé pour regrouper un même problème sur plusieurs pages.
    let node = el;
    for (let i = 0; node && i < 3; i++) {
      if (node.id && !/\d{3,}/.test(node.id)) return node.tagName.toLowerCase() + '#' + node.id;
      const cls = Array.from(node.classList).filter((c) => !/^(in-view|reveal|open|active)/.test(c) && !/\d{3,}/.test(c));
      if (cls.length) return node.tagName.toLowerCase() + '.' + cls.slice(0, 2).join('.');
      node = node.parentElement;
    }
    return el.tagName.toLowerCase();
  }
  function label(el) {
    const t = (el.getAttribute('aria-label') || el.innerText || el.getAttribute('alt') || el.getAttribute('title') || el.value || '').replace(/\s+/g, ' ').trim();
    return t.slice(0, 60);
  }
  function visible(el) {
    if (!el.isConnected) return false;
    if (el.checkVisibility && !el.checkVisibility({ contentVisibilityAuto: true, opacityProperty: true, visibilityProperty: true })) return false;
    const closedDetails = el.closest('details:not([open])');
    if (closedDetails && !el.closest('summary')) return false;
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || s.visibility === 'collapse' || Number(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    // ancêtre invisible ?
    let p = el.parentElement;
    while (p && p !== document.body) {
      const ps = getComputedStyle(p);
      if (Number(ps.opacity) === 0) return false;
      if (ps.display === 'contents') { p = p.parentElement; continue; }
      p = p.parentElement;
    }
    return true;
  }
  function rect(el) {
    const r = el.getBoundingClientRect();
    return { x: Math.round(r.left), y: Math.round(r.top + window.scrollY), w: Math.round(r.width), h: Math.round(r.height) };
  }
  // Ancêtre qui contient légitimement le débordement (carrousel, tableau scrollable, overflow hidden).
  function clippingAncestor(el) {
    let p = el.parentElement;
    while (p && p !== document.body && p !== document.documentElement) {
      const s = getComputedStyle(p);
      if (/(auto|scroll|hidden|clip)/.test(s.overflowX) || /(auto|scroll|hidden|clip)/.test(s.overflow)) return p;
      p = p.parentElement;
    }
    return null;
  }
  function styleHints(el) {
    const s = getComputedStyle(el);
    const hints = [];
    const inline = el.getAttribute('style') || '';
    if (/width\s*:\s*\d{3,}px/.test(inline)) hints.push('largeur fixe en style inline (' + inline.match(/width\s*:\s*\d+px/)[0] + ')');
    if (s.minWidth && /px$/.test(s.minWidth) && parseFloat(s.minWidth) > vw * 0.6) hints.push('min-width: ' + s.minWidth);
    if (s.whiteSpace === 'nowrap' || s.whiteSpace === 'pre') hints.push('white-space: ' + s.whiteSpace);
    if (s.display.includes('grid') && /\d{3,}px/.test(s.gridTemplateColumns)) hints.push('grid-template-columns: ' + s.gridTemplateColumns);
    if (s.display.includes('flex') && s.flexWrap === 'nowrap' && el.children.length > 1) hints.push('flex sans retour à la ligne (flex-wrap: nowrap)');
    if (s.flexShrink === '0') hints.push('flex-shrink: 0');
    if (s.position === 'absolute' || s.position === 'fixed') hints.push('position: ' + s.position + ' (left ' + s.left + ', right ' + s.right + ')');
    if (/translate|matrix/.test(s.transform) && s.transform !== 'none') hints.push('transform: ' + s.transform);
    if (s.overflowWrap === 'normal' && s.wordBreak === 'normal' && el.children.length === 0 && (el.textContent || '').match(/\S{18,}/)) hints.push('mot/URL très long sans overflow-wrap: anywhere');
    const w = parseFloat(s.width);
    if (w > vw) hints.push('width calculée ' + Math.round(w) + 'px > écran ' + vw + 'px');
    if (parseFloat(s.marginLeft) < -2 || parseFloat(s.marginRight) < -2) hints.push('marge négative (' + s.marginLeft + ' / ' + s.marginRight + ')');
    if (el.tagName === 'TABLE') hints.push('tableau sans conteneur scrollable');
    if (el.tagName === 'IMG' || el.tagName === 'VIDEO' || el.tagName === 'IFRAME') hints.push('média sans max-width: 100%');
    return hints;
  }

  // ---- 0. meta viewport
  const meta = document.querySelector('meta[name="viewport"]');
  if (!meta) push({ check: 'viewport', severity: 5, sig: 'meta[name=viewport]', detail: 'Balise meta viewport absente' });
  else if (/user-scalable\s*=\s*no|maximum-scale\s*=\s*1(\.0)?\b/.test(meta.content)) push({ check: 'viewport-zoom', severity: 2, sig: 'meta[name=viewport]', detail: 'Le zoom est bloqué : ' + meta.content });

  // ---- 1. débordement horizontal de la page
  const docW = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
  const all = Array.from(document.body.querySelectorAll('*')).filter((el) => !['SCRIPT', 'STYLE', 'NOSCRIPT', 'BR', 'svg', 'path', 'TEMPLATE'].includes(el.tagName) && !(el instanceof SVGElement && el.tagName !== 'svg'));
  const offenders = [];
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    if (r.right <= vw + 1 && r.left >= -1) continue;
    if (r.right < -500) continue; // technique volontaire « hors écran » (pot de miel anti-spam, lien d'évitement)
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none') continue;
    const cd = el.closest('details:not([open])');
    if (cd && !el.closest('summary') && el !== cd) continue; // contenu d'un <details> fermé : non affiché
    if (clippingAncestor(el)) continue; // contenu dans un carrousel / conteneur scrollable : voulu
    offenders.push(el);
  }
  // Ne garder que les fautifs « les plus hauts » (le parent qui déborde suffit).
  const offenderSet = new Set(offenders);
  const roots = offenders.filter((el) => { let p = el.parentElement; while (p) { if (offenderSet.has(p)) return false; p = p.parentElement; } return true; });
  const isFixed = (el) => { for (let n = el; n && n !== document.body; n = n.parentElement) if (getComputedStyle(n).position === 'fixed') return true; return false; };
  const widened = window.innerWidth > vw + 1;
  const causes = roots.filter((el) => !widened || (el.getBoundingClientRect().width < window.innerWidth * 0.8 && el.getBoundingClientRect().right < window.innerWidth * 0.8 + 1));
  // Élément fixe en % de largeur dont un enfant dépasse : la zone d'affichage s'élargit, l'élément grandit, l'enfant redépasse… (boucle)
  const loopTxt = roots.filter((el) => isFixed(el) && !causes.includes(el)).slice(0, 3).map((el) => {
    const r = el.getBoundingClientRect();
    const kid = Array.from(el.querySelectorAll('*')).find((k) => { const kr = k.getBoundingClientRect(); return kr.right > r.right + 1 || kr.left < r.left - 1; });
    if (!kid) return signature(el) + ' (élément fixe ' + Math.round(r.width) + 'px)';
    const kr = kid.getBoundingClientRect();
    return signature(el) + ' : son enfant ' + kid.tagName.toLowerCase() + (kid.className && typeof kid.className === 'string' ? '.' + kid.className.split(' ')[0] : '') + ' dépasse de ' + Math.round(Math.max(kr.right - r.right, r.left - kr.left)) + 'px (' + (kid.getAttribute('style') || getComputedStyle(kid).position).slice(0, 90) + ') -> boucle d\'élargissement';
  }).join(' ; ');
  const causeTxt = causes.slice(0, 4).map((el) => signature(el) + ' (+' + Math.round(el.getBoundingClientRect().right - vw) + 'px)').join(', ');
  if (window.innerWidth > vw + 1) {
    push({ check: 'viewport-elargi', severity: 5, sig: 'page', detail: 'Le navigateur mobile élargit la zone d\'affichage à ' + window.innerWidth + 'px au lieu de ' + vw + 'px : la page est dézoomée / déplaçable latéralement et les éléments fixes (menus, popups) en % de largeur partent hors écran. Cause(s) : ' + [causeTxt, loopTxt].filter(Boolean).join(' ; ') });
  } else if (docW > vw + 1) {
    push({ check: 'scroll-horizontal', severity: 5, sig: 'page', detail: 'La page défile horizontalement : largeur ' + docW + 'px pour un écran de ' + vw + 'px (+' + (docW - vw) + 'px). Cause(s) : ' + causeTxt });
  }
  for (const el of roots.slice(0, 15)) {
    const r = el.getBoundingClientRect();
    if (isFixed(el) && window.innerWidth > vw + 1) continue; // conséquence de l'élargissement, pas la cause
    const isMedia = /^(IMG|VIDEO|IFRAME|PICTURE|CANVAS)$/.test(el.tagName);
    push({
      check: isMedia ? 'image-deborde' : 'element-deborde', severity: docW > vw + 1 ? 4 : 2,
      sig: signature(el), path: cssPath(el), text: label(el), rect: rect(el),
      detail: (isMedia ? 'Média' : 'Élément') + ' hors écran : ' + (r.left < -1 ? 'déborde à gauche de ' + Math.round(-r.left) + 'px' : 'déborde à droite de ' + Math.round(r.right - vw) + 'px') + (docW > vw + 1 ? ' (provoque le scroll horizontal)' : ' (masqué par overflow sur body/html)'),
      hints: styleHints(el),
    });
  }

  // ---- 2. images déformées ou plus larges que leur conteneur
  for (const img of document.images) {
    if (!visible(img) || !img.naturalWidth) continue;
    const r = img.getBoundingClientRect();
    const s = getComputedStyle(img);
    const natural = img.naturalWidth / img.naturalHeight;
    const shown = r.width / r.height;
    if (s.objectFit === 'fill' && r.width > 40 && Math.abs(shown / natural - 1) > 0.12) {
      push({ check: 'image-deformee', severity: 3, sig: signature(img), path: cssPath(img), text: (img.getAttribute('alt') || '').slice(0, 50), rect: rect(img),
        detail: 'Image étirée : ratio affiché ' + shown.toFixed(2) + ' au lieu de ' + natural.toFixed(2), hints: ['ajouter object-fit: cover/contain ou height: auto'] });
    }
    const parent = img.parentElement;
    if (parent) {
      const pr = parent.getBoundingClientRect();
      if (r.width > pr.width + 2 && !clippingAncestor(img) && getComputedStyle(parent).overflow === 'visible') {
        push({ check: 'image-deborde', severity: 3, sig: signature(img), path: cssPath(img), rect: rect(img),
          detail: 'Image plus large (' + Math.round(r.width) + 'px) que son conteneur (' + Math.round(pr.width) + 'px)', hints: styleHints(img) });
      }
    }
    if (img.naturalWidth < r.width * 0.75 && r.width > 120) {
      push({ check: 'image-floue', severity: 1, sig: signature(img), path: cssPath(img), rect: rect(img),
        detail: 'Image agrandie (source ' + img.naturalWidth + 'px affichée sur ' + Math.round(r.width) + 'px) : floue sur écran Retina', hints: ['fournir une source 2x via srcset'] });
    }
  }

  // ---- 3. zones tactiles
  const tappables = Array.from(document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, summary, [role=button], [role=tab], [role=link], [onclick], label[for]'))
    .filter((el) => visible(el) && inScope(el));
  const seenTap = new Set();
  for (const el of tappables) {
    const r = el.getBoundingClientRect();
    if (r.bottom < 0 && getComputedStyle(el).position === 'fixed') continue;
    // Exception WCAG : lien dans une phrase.
    const parentDisplay = el.parentElement ? getComputedStyle(el.parentElement).display : '';
    const inlineInText = el.tagName === 'A' && getComputedStyle(el).display === 'inline' && /^(P|LI|SPAN|SMALL|TD|DD|FIGCAPTION|EM|STRONG)$/.test(el.parentElement && el.parentElement.tagName) && (el.parentElement.textContent || '').trim().length > (el.textContent || '').trim().length + 15;
    if (inlineInText) continue;
    if (el.tagName === 'INPUT' && /checkbox|radio/.test(el.type) && el.labels && el.labels.length) continue; // le label agrandit la cible
    // Cible réelle : prend en compte un label parent, ou un pseudo-élément agrandi (difficile) -> on s'en tient au rect.
    const w = r.width, h = r.height;
    const min = Math.min(w, h);
    if (min < 44) {
      const sev = min < 24 ? 3 : (min < 32 ? 2 : 1);
      const sig = signature(el);
      const key = sig + '|' + Math.round(w) + 'x' + Math.round(h);
      if (seenTap.has(key)) { continue; }
      seenTap.add(key);
      push({ check: 'cible-tactile', severity: sev, sig, path: cssPath(el), text: label(el), rect: rect(el),
        detail: 'Zone tactile ' + Math.round(w) + '×' + Math.round(h) + 'px (recommandé : 44×44, minimum WCAG 24×24)', hints: [] });
    }
  }
  // Cibles qui se touchent / se chevauchent (risque de mauvais tap)
  const smalls = tappables.filter((el) => { const r = el.getBoundingClientRect(); return Math.min(r.width, r.height) < 44 && r.top < vh * 6; }).slice(0, 300);
  const crowdSeen = new Set();
  for (let i = 0; i < smalls.length; i++) {
    const a = smalls[i].getBoundingClientRect();
    for (let j = i + 1; j < smalls.length; j++) {
      if (smalls[i].contains(smalls[j]) || smalls[j].contains(smalls[i])) continue;
      const b = smalls[j].getBoundingClientRect();
      const gapX = Math.max(b.left - a.right, a.left - b.right);
      const gapY = Math.max(b.top - a.bottom, a.top - b.bottom);
      if (gapX < 0 && gapY < 0) {
        const key = signature(smalls[i]) + '~' + signature(smalls[j]);
        if (crowdSeen.has(key)) continue; crowdSeen.add(key);
        push({ check: 'cibles-chevauchees', severity: 3, sig: key, path: cssPath(smalls[i]) + '  ⟷  ' + cssPath(smalls[j]), text: label(smalls[i]) + ' / ' + label(smalls[j]), rect: rect(smalls[i]),
          detail: 'Deux éléments cliquables se chevauchent', hints: [] });
      }
    }
  }
  // Cible recouverte par un autre élément (le tap tombe ailleurs)
  window.scrollTo(0, 0);
  for (const el of tappables) {
    const r = el.getBoundingClientRect();
    if (r.top < 0 || r.bottom > vh || r.left < 0 || r.right > vw) continue; // seulement ce qui est à l'écran
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2;
    const top = document.elementFromPoint(cx, cy);
    if (!top || el.contains(top) || top.contains(el)) continue;
    if (top.closest('label') && top.closest('label').control === el) continue;
    if (el.tagName === 'INPUT' && /checkbox|radio/.test(el.type)) continue;
    const ts = getComputedStyle(top);
    if (ts.pointerEvents === 'none') continue;
    push({ check: 'cible-recouverte', severity: 4, sig: signature(el) + ' ⟵ ' + signature(top), path: cssPath(el), text: label(el), rect: rect(el),
      detail: 'Élément cliquable recouvert par « ' + cssPath(top) + ' » : le tap ne l\'atteint pas', hints: [ts.position !== 'static' ? 'élément recouvrant en position ' + ts.position + ', z-index ' + ts.zIndex : ''] });
  }

  // ---- 4. texte trop petit / champs < 16px
  const smallText = new Map();
  if (!scopeSel) {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    const txt = node.nodeValue.trim();
    if (txt.length < 2) continue;
    const el = node.parentElement;
    if (!el || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(el.tagName)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs >= 12) continue;
    if (!visible(el)) continue;
    const sig = signature(el);
    const prev = smallText.get(sig);
    if (!prev || fs < prev.fs) smallText.set(sig, { fs, el, txt });
  }
  for (const [sig, v] of smallText) {
    push({ check: 'texte-petit', severity: v.fs < 10 ? 3 : 2, sig, path: cssPath(v.el), text: v.txt.slice(0, 60), rect: rect(v.el),
      detail: 'Texte en ' + v.fs + 'px (lisible à partir de 12px, idéalement 14px+)', hints: [] });
  }
  for (const el of document.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=range]):not([type=submit]):not([type=button]), select, textarea')) {
    if (!visible(el)) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs < 16) push({ check: 'zoom-ios', severity: 2, sig: signature(el), path: cssPath(el), text: el.getAttribute('placeholder') || el.name || '', rect: rect(el),
      detail: 'Champ en ' + fs + 'px : iPhone zoome automatiquement au focus (il faut 16px)', hints: ['font-size: 16px sur input/select/textarea en mobile'] });
  }
  }

  // ---- 5. texte coupé par overflow
  for (const el of all) {
    if (el.children.length > 3) continue;
    const s = getComputedStyle(el);
    const clipsX = /(hidden|clip)/.test(s.overflowX);
    const clipsY = /(hidden|clip)/.test(s.overflowY);
    if (!clipsX && !clipsY) continue;
    if (!visible(el) || !inScope(el)) continue;
    const text = (el.innerText || '').trim();
    if (text.length < 3) continue;
    if (el.clientWidth <= 2 || el.clientHeight <= 2) continue; // texte réservé aux lecteurs d'écran (visually-hidden)
    // Carrousel : piste ou diapositives plus larges que la fenêtre, défilées en JS -> voulu
    if (clipsX && Array.from(el.children).some((c) => c.scrollWidth > el.clientWidth * 1.8 || c.getBoundingClientRect().width > el.clientWidth * 1.8)) continue;
    const overX = clipsX && el.scrollWidth > el.clientWidth + 2;
    const overY = clipsY && el.scrollHeight > el.clientHeight + 3 && s.webkitLineClamp === 'none' && !(parseInt(s.webkitLineClamp) > 0);
    if (!overX && !overY) continue;
    const ellipsis = s.textOverflow === 'ellipsis';
    if (overX && ellipsis && !overY) {
      push({ check: 'texte-tronque', severity: 1, sig: signature(el), path: cssPath(el), text: text.slice(0, 60), rect: rect(el),
        detail: 'Texte raccourci par « … » (' + el.scrollWidth + 'px de contenu dans ' + el.clientWidth + 'px)', hints: ['vérifier que l\'information reste compréhensible'] });
      continue;
    }
    push({ check: 'texte-coupe', severity: 3, sig: signature(el), path: cssPath(el), text: text.slice(0, 60), rect: rect(el),
      detail: 'Contenu coupé net par overflow:hidden (' + (overX ? 'largeur ' + el.scrollWidth + '/' + el.clientWidth + 'px' : '') + (overY ? ' hauteur ' + el.scrollHeight + '/' + el.clientHeight + 'px' : '') + ')',
      hints: [s.height !== 'auto' && /px$/.test(s.height) ? 'hauteur fixe ' + s.height : '', s.maxHeight !== 'none' ? 'max-height ' + s.maxHeight : '', s.whiteSpace === 'nowrap' ? 'white-space: nowrap' : ''].filter(Boolean) });
  }

  // ---- 6. textes qui se chevauchent
  const textEls = [];
  for (const el of all) {
    if (textEls.length > 900) break;
    let direct = '';
    for (const c of el.childNodes) if (c.nodeType === 3) direct += c.nodeValue;
    if (direct.trim().length < 2) continue;
    if (!visible(el) || !inScope(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.top > vh * 8) continue;
    let fixed = false; for (let n = el; n && n !== document.body; n = n.parentElement) if (getComputedStyle(n).position === 'fixed') { fixed = true; break; }
    textEls.push({ el, r, fixed });
  }
  const overlapSeen = new Set();
  for (let i = 0; i < textEls.length; i++) {
    for (let j = i + 1; j < textEls.length; j++) {
      const A = textEls[i], B = textEls[j];
      if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
      if (A.fixed || B.fixed) continue; // barre flottante (position fixed) au-dessus du contenu qui défile : voulu
      const ix = Math.min(A.r.right, B.r.right) - Math.max(A.r.left, B.r.left);
      const iy = Math.min(A.r.bottom, B.r.bottom) - Math.max(A.r.top, B.r.top);
      if (ix <= 4 || iy <= 4) continue;
      const area = ix * iy;
      const minArea = Math.min(A.r.width * A.r.height, B.r.width * B.r.height);
      if (area / minArea < 0.25) continue;
      // Les deux sont réellement peints au point d'intersection ?
      // Les deux textes sont-ils réellement visibles l'un sur l'autre ? (un menu opaque qui recouvre la page n'est pas un bug)
      const absY = Math.max(A.r.top, B.r.top) + iy / 2 + window.scrollY;
      window.scrollTo(0, Math.max(0, absY - vh / 2));
      const ra = A.el.getBoundingClientRect(), rb = B.el.getBoundingClientRect();
      const cx = (Math.max(ra.left, rb.left) + Math.min(ra.right, rb.right)) / 2, cy = (Math.max(ra.top, rb.top) + Math.min(ra.bottom, rb.bottom)) / 2;
      const topEl = document.elementFromPoint(cx, cy);
      window.scrollTo(0, 0);
      if (!topEl) continue;
      const onTop = A.el.contains(topEl) ? A.el : (B.el.contains(topEl) ? B.el : null);
      if (!onTop) {
        // un troisième élément recouvre les deux : on vérifie s'il est transparent
        if (!(topEl.contains(A.el) || topEl.contains(B.el))) continue;
      }
      const under = onTop === A.el ? B.el : A.el;
      let opaque = null;
      for (let n = topEl; n && !n.contains(under); n = n.parentElement) {
        const ns = getComputedStyle(n);
        const bg = ns.backgroundColor.match(/rgba?\(([^)]+)\)/);
        const alpha = bg ? (bg[1].split(',')[3] !== undefined ? parseFloat(bg[1].split(',')[3]) : 1) : 0;
        if (alpha > 0.85 || (ns.backgroundImage !== 'none' && !/gradient/.test(ns.backgroundImage)) || ns.backdropFilter !== 'none') { opaque = n; break; }
      }
      if (opaque) {
        // Un calque (menu, popup, bandeau) qui recouvre la page est voulu ; un petit bouton posé sur un texte ne l'est pas.
        let layer = false;
        for (let n = opaque; n && n !== document.body; n = n.parentElement) {
          const ns = getComputedStyle(n); const nr = n.getBoundingClientRect();
          if ((ns.position === 'fixed' || ns.position === 'sticky' || (ns.position === 'absolute' && nr.width > vw * 0.6)) ) { layer = true; break; }
        }
        if (layer) continue;
        const key2 = signature(under) + ' ⟵ ' + signature(opaque);
        if (overlapSeen.has(key2)) continue; overlapSeen.add(key2);
        push({ check: 'texte-masque', severity: 4, sig: key2, path: cssPath(under) + '  sous  ' + cssPath(opaque), text: label(under) + ' / ' + label(opaque), rect: rect(under),
          detail: 'Texte caché sous un autre élément (' + Math.round(ix) + '×' + Math.round(iy) + 'px masqués)', hints: [getComputedStyle(opaque).position !== 'static' ? 'élément du dessus en position ' + getComputedStyle(opaque).position : 'éléments dans le même flux : manque de place / marges négatives'] });
        continue;
      }
      const key = signature(A.el) + ' ≬ ' + signature(B.el);
      if (overlapSeen.has(key)) continue; overlapSeen.add(key);
      push({ check: 'chevauchement', severity: 4, sig: key, path: cssPath(A.el) + '  ≬  ' + cssPath(B.el), text: label(A.el) + ' / ' + label(B.el), rect: rect(A.el),
        detail: 'Deux textes se superposent (' + Math.round(ix) + '×' + Math.round(iy) + 'px)', hints: [getComputedStyle(A.el).position, getComputedStyle(B.el).position].filter((p) => p !== 'static').map((p) => 'position: ' + p) });
    }
  }

  // ---- 6b. texte qui dépasse de son bouton / titre (sans être coupé)
  if (!scopeSel) {
    for (const el of document.querySelectorAll('a.btn, .btn, button, h1, h2, h3, h4, [class*="title"], [class*="badge"], [class*="pill"]')) {
      if (!visible(el)) continue;
      const s = getComputedStyle(el);
      if (/(hidden|clip|auto|scroll)/.test(s.overflowX)) continue;
      if (el.scrollWidth > el.clientWidth + 3 && el.clientWidth > 0 && (el.innerText || '').trim().length > 2) {
        push({ check: 'texte-deborde-bloc', severity: 3, sig: signature(el), path: cssPath(el), text: label(el), rect: rect(el),
          detail: 'Le texte dépasse de son bloc (' + el.scrollWidth + 'px de contenu pour ' + el.clientWidth + 'px)', hints: [s.whiteSpace === 'nowrap' ? 'white-space: nowrap' : '', 'mot long : ajouter overflow-wrap: anywhere ou réduire letter-spacing / font-size'].filter(Boolean) });
      }
    }
    // ---- 6c. texte quasi invisible (contraste très faible)
    const parseRgb = (c) => { const m = c.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
    const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
    const contrastSeen = new Set();
    for (const el of all) {
      let direct = '';
      for (const c of el.childNodes) if (c.nodeType === 3) direct += c.nodeValue;
      if (direct.trim().length < 2 || !visible(el)) continue;
      const fg = parseRgb(getComputedStyle(el).color);
      if (!fg || fg.a < 0.3) continue;
      let bg = null, unknown = false;
      for (let n = el; n; n = n.parentElement) {
        const ns = getComputedStyle(n);
        if (ns.backgroundImage !== 'none') { unknown = true; break; }
        const b = parseRgb(ns.backgroundColor);
        if (b && b.a > 0.85) { bg = b; break; }
        if (b && b.a > 0.4) { unknown = true; break; } // fond semi-transparent : couleur réelle incertaine
      }
      if (unknown) continue;
      if (!bg) bg = { r: 255, g: 255, b: 255, a: 1 };
      const L1 = lum(fg), L2 = lum(bg);
      const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
      if (ratio < 2.2) {
        const sig = signature(el);
        if (contrastSeen.has(sig)) continue; contrastSeen.add(sig);
        push({ check: 'contraste', severity: ratio < 1.6 ? 4 : 3, sig, path: cssPath(el), text: direct.trim().slice(0, 50), rect: rect(el),
          detail: 'Texte presque invisible : contraste ' + ratio.toFixed(2) + ':1 (minimum 4.5:1) — ' + getComputedStyle(el).color + ' sur ' + 'rgb(' + bg.r + ',' + bg.g + ',' + bg.b + ')', hints: [] });
      }
    }
  }

  // ---- 7. éléments fixes ou sticky trop envahissants
  for (const el of (scopeSel ? [] : all)) {
    const s = getComputedStyle(el);
    if (s.position !== 'fixed' && s.position !== 'sticky') continue;
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const visibleH = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0));
    const visibleW = Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0));
    const share = (visibleH * visibleW) / (vw * vh);
    if (phase === 'chargement' && share > 0.25 && share < 0.98) {
      push({ check: 'element-fixe', severity: 3, sig: signature(el), path: cssPath(el), text: label(el), rect: rect(el),
        detail: 'Élément ' + s.position + ' qui couvre ' + Math.round(share * 100) + '% de l\'écran', hints: [] });
    }
  }

  return { vw, vh, docW, docH: document.documentElement.scrollHeight, issues };
}

// Liste des éléments ouvrants (menus, popups) présents dans la page.
function listToggles() {
  const out = [];
  const seen = new Set();
  const candidates = document.querySelectorAll('.nav-toggle, summary, [aria-haspopup], button[aria-expanded], button[aria-controls], [data-share], button[class*="share"], a[class*="share"], button[class*="filter"], button[class*="menu"], [data-open], [data-modal], [data-dialog], .lightbox-trigger, [data-lightbox]');
  candidates.forEach((el, idx) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (r.width < 1 || r.height < 1 || s.visibility === 'hidden' || s.display === 'none') return;
    let sig = el.tagName.toLowerCase();
    const cls = Array.from(el.classList).slice(0, 2);
    if (el.id) sig += '#' + el.id; else if (cls.length) sig += '.' + cls.join('.');
    else if (el.parentElement && el.parentElement.className) sig = el.parentElement.tagName.toLowerCase() + '.' + String(el.parentElement.className).split(' ')[0] + ' > ' + sig;
    if (seen.has(sig)) return;
    seen.add(sig);
    el.setAttribute('data-rf-audit-toggle', String(idx));
    out.push({ id: String(idx), sig, text: (el.getAttribute('aria-label') || el.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 40) });
  });
  return out.slice(0, 12);
}

function snapshotVisible() {
  document.documentElement.setAttribute('data-rf-docw', String(Math.max(document.documentElement.scrollWidth, document.body.scrollWidth)));
  const vis = [];
  document.querySelectorAll('body *').forEach((el, i) => {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    const on = r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) > 0.05;
    if (on) el.setAttribute('data-rf-vis', '1'); else el.removeAttribute('data-rf-vis');
  });
  return true;
}

// Après ouverture : quels éléments sont apparus, tiennent-ils dans l'écran ?
function checkOpened(toggleId) {
  const vw = document.documentElement.clientWidth;
  const vh = window.innerHeight;
  const toggle = document.querySelector('[data-rf-audit-toggle="' + toggleId + '"]');
  const appeared = [];
  document.querySelectorAll('body *').forEach((el) => {
    if (el.hasAttribute('data-rf-vis')) return;
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    if (r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none' && Number(s.opacity) > 0.05) appeared.push(el);
  });
  const set = new Set(appeared);
  const roots = appeared.filter((el) => { let p = el.parentElement; while (p) { if (set.has(p)) return false; p = p.parentElement; } return true; });
  function sig(el) { const c = Array.from(el.classList).slice(0, 2); return el.tagName.toLowerCase() + (el.id ? '#' + el.id : c.length ? '.' + c.join('.') : ''); }
  const problems = [];
  let maxBottom = 0;
  for (const el of roots) {
    const r = el.getBoundingClientRect();
    const s = getComputedStyle(el);
    maxBottom = Math.max(maxBottom, r.bottom);
    if (r.right > vw + 1 || r.left < -1) {
      let clipped = false; let p = el.parentElement;
      while (p && p !== document.body) { const ps = getComputedStyle(p); if (/(auto|scroll|hidden)/.test(ps.overflowX)) { clipped = true; break; } p = p.parentElement; }
      if (!clipped) problems.push({ kind: 'sort-ecran', sig: sig(el), detail: 'sort de l\'écran (' + Math.round(r.left) + '→' + Math.round(r.right) + 'px, écran ' + vw + 'px)', position: s.position, width: s.width, left: s.left, right: s.right });
    }
    if ((s.position === 'fixed' || s.position === 'absolute') && r.height > vh + 2) {
      const scrollable = /(auto|scroll)/.test(s.overflowY) || Array.from(el.querySelectorAll('*')).some((c) => /(auto|scroll)/.test(getComputedStyle(c).overflowY) && c.scrollHeight > c.clientHeight);
      if (!scrollable) problems.push({ kind: 'trop-haut', sig: sig(el), detail: 'plus haut que l\'écran (' + Math.round(r.height) + 'px pour ' + vh + 'px) et non scrollable : le bas est inaccessible' });
    }
    if (s.position === 'fixed' && r.bottom > vh + 2 && r.top >= 0 && r.height <= vh + 2) {
      problems.push({ kind: 'coupe-bas', sig: sig(el), detail: 'popup fixe coupé en bas de l\'écran (bas à ' + Math.round(r.bottom) + 'px, écran ' + vh + 'px)' });
    }
  }
  // Bouton de fermeture accessible ?
  const dialogs = roots.filter((el) => { const s = getComputedStyle(el); return s.position === 'fixed' && el.getBoundingClientRect().width > vw * 0.6; });
  for (const d of dialogs) {
    const close = d.querySelector('[aria-label*="lose" i], [aria-label*="erm" i], .close, [class*="close"], button[data-close]');
    if (close) {
      const r = close.getBoundingClientRect();
      if (r.top < 0 || r.bottom > vh || r.left < 0 || r.right > vw) problems.push({ kind: 'fermeture', sig: sig(d), detail: 'bouton de fermeture hors écran' });
      else if (Math.min(r.width, r.height) < 32) problems.push({ kind: 'fermeture', sig: sig(d), detail: 'bouton de fermeture petit (' + Math.round(r.width) + '×' + Math.round(r.height) + 'px)' });
    }
  }
  const docW = Math.max(document.documentElement.scrollWidth, document.body.scrollWidth);
  const before = Number(document.documentElement.getAttribute('data-rf-docw') || vw);
  if (docW > Math.max(vw, before) + 1) problems.push({ kind: 'scroll-horizontal', sig: 'page', detail: 'l\'ouverture provoque un scroll horizontal (' + docW + 'px, contre ' + before + 'px fermé)' });
  const expanded = toggle ? (toggle.getAttribute('aria-expanded') || (toggle.parentElement && toggle.parentElement.tagName === 'DETAILS' ? String(toggle.parentElement.open) : null)) : null;
  return { appeared: roots.length, appearedSigs: roots.slice(0, 4).map(sig), problems, expanded, url: location.href };
}

// ---------------------------------------------------------------- exécution
const CHECK_LABELS = {
  'scroll-horizontal': 'Scroll horizontal de la page',
  'element-deborde': 'Élément qui sort de l\'écran',
  'image-deborde': 'Image / média qui déborde',
  'image-deformee': 'Image déformée',
  'image-floue': 'Image trop petite (floue)',
  'cible-tactile': 'Zone tactile trop petite',
  'cibles-chevauchees': 'Éléments cliquables qui se chevauchent',
  'cible-recouverte': 'Élément cliquable recouvert',
  'texte-petit': 'Texte trop petit',
  'zoom-ios': 'Champ qui déclenche le zoom iPhone',
  'texte-coupe': 'Texte / contenu coupé',
  'texte-tronque': 'Texte raccourci par « … »',
  'chevauchement': 'Textes qui se superposent',
  'texte-masque': 'Texte caché sous un autre élément',
  'texte-deborde-bloc': 'Texte qui dépasse de son bouton / bloc',
  'contraste': 'Texte presque invisible (contraste)',
  'element-fixe': 'Élément fixe envahissant',
  'menu': 'Menu / popup défaillant',
  'viewport': 'Meta viewport',
  'viewport-elargi': 'Page dézoomée / zone d\'affichage élargie',
  'viewport-zoom': 'Zoom bloqué',
  'erreur-js': 'Erreur JavaScript',
  'chargement': 'Page en erreur',
};

async function auditPage(browser, url, width, lang, opts, rel) {
  const context = await browser.newContext({
    viewport: { width, height: Math.round(width * 2.05) > 900 ? 844 : Math.round(width * 2.05) },
    deviceScaleFactor: 1, isMobile: true, hasTouch: true,
    userAgent: 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1 RF-mobile-audit',
    locale: lang === 'fr' ? 'fr-FR' : 'en-GB',
  });
  // Pas de pubs, analytics ni consentement : ils faussent la mise en page et ne sont pas notre CSS.
  if (opts.localOnly) {
    // Build local : tout ce qui n'est pas servi localement (polices, Brevo, pubs) est coupé pour ne pas attendre le réseau.
    await context.route((u) => !/^http:\/\/127\.0\.0\.1[:/]/.test(u.href) && !/^https:\/\/fonts\.(googleapis|gstatic)\.com\//.test(u.href) && !u.href.startsWith("data:"), (r) => r.abort());
  }
  await context.route(/googlesyndication|googletagmanager|google-analytics|doubleclick|fundingchoices|adservice|gstatic\.com\/(?!.*fonts)/, (r) => r.abort());
  await context.addInitScript((l) => {
    try { localStorage.setItem('rf-preview-language', l); } catch (e) {}
  }, lang);
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e.message || e).slice(0, 200)));
  const result = { url, rel, width, lang, issues: [] };
  try {
    const resp = await page.goto(url, { waitUntil: opts.localOnly ? 'load' : 'networkidle', timeout: 30000 }).catch(async (e) => {
      if (/Timeout/.test(e.message)) return null; throw e;
    });
    if (resp && resp.status() >= 400) result.issues.push({ check: 'chargement', severity: 5, sig: 'http-' + resp.status(), detail: 'HTTP ' + resp.status() });
    await page.waitForTimeout(700);
    // déclenche les animations « reveal » et le lazy-loading
    await page.evaluate(async () => {
      document.querySelectorAll('.reveal').forEach((el) => el.classList.add('in-view'));
      document.querySelectorAll('img[loading="lazy"]').forEach((img) => { img.loading = 'eager'; });
      const h = document.documentElement.scrollHeight;
      for (let y = 0; y < h; y += window.innerHeight) { window.scrollTo(0, y); await new Promise((r) => setTimeout(r, 60)); }
      window.scrollTo(0, 0);
    });
    await page.waitForTimeout(500);
    if (opts.screenshots) {
      const dir = path.join(opts.out, 'captures');
      fs.mkdirSync(dir, { recursive: true });
      await page.screenshot({ path: path.join(dir, rel.replace(/[\/]/g, '__').replace(/\.html$/, '') + '-' + lang + '-' + width + '.png') });
    }
    const data = await page.evaluate(inPageAudit, { phase: 'chargement' });
    result.docW = data.docW; result.docH = data.docH;
    result.issues.push(...data.issues);

    if (opts.interactions) {
      const toggles = await page.evaluate(listToggles);
      for (const t of toggles) {
        try {
          await page.evaluate(() => window.scrollTo(0, 0));
          await page.evaluate(snapshotVisible);
          const loc = page.locator('[data-rf-audit-toggle="' + t.id + '"]').first();
          await loc.scrollIntoViewIfNeeded({ timeout: 2000 });
          const beforeUrl = page.url();
          await loc.click({ timeout: 2500 });
          await page.waitForTimeout(450);
          if (page.url().split('#')[0] !== beforeUrl.split('#')[0]) {
            // Lien de navigation : pas un menu. Retour.
            await page.goto(url, { waitUntil: 'domcontentloaded' });
            await page.waitForTimeout(400);
            await page.evaluate(listToggles);
            continue;
          }
          const opened = await page.evaluate(checkOpened, t.id);
          if (opened.appeared === 0 && opened.expanded !== 'true') {
            result.issues.push({ check: 'menu', severity: 2, sig: t.sig, text: t.text, phase: 'interaction', detail: 'Le clic sur « ' + (t.text || t.sig) + ' » n\'affiche rien de visible' });
          }
          for (const p of opened.problems) {
            result.issues.push({ check: 'menu', severity: p.kind === 'scroll-horizontal' || p.kind === 'trop-haut' || p.kind === 'sort-ecran' ? 4 : 3, sig: t.sig + ' → ' + p.sig, text: t.text, phase: 'interaction',
              detail: 'Après clic sur « ' + (t.text || t.sig) + ' » : ' + p.sig + ' ' + p.detail, hints: [p.position ? 'position ' + p.position + ', width ' + p.width + ', left ' + p.left + ', right ' + p.right : ''].filter(Boolean) });
          }
          // Analyse complète de l'état ouvert (chevauchements, cibles, etc.) pour le menu principal seulement.
          if (/nav-toggle/.test(t.sig) && opened.appeared > 0) {
            const openData = await page.evaluate(inPageAudit, { phase: 'menu ouvert', scope: 'nav, .nav-links, .links, [class*="menu"]' });
            for (const i of openData.issues) if (/cible-recouverte|chevauchement|cible-tactile|texte-coupe/.test(i.check)) { i.detail = '[menu ouvert] ' + i.detail; result.issues.push(i); }
          }
          // Fermeture
          await page.keyboard.press('Escape');
          await page.waitForTimeout(200);
          const still = await page.evaluate((id) => { const el = document.querySelector('[data-rf-audit-toggle="' + id + '"]'); return el ? el.getAttribute('aria-expanded') : null; }, t.id);
          if (still === 'true') { await loc.click({ timeout: 1500 }).catch(() => {}); await page.waitForTimeout(250); }
          const closed = await page.evaluate((id) => { const el = document.querySelector('[data-rf-audit-toggle="' + id + '"]'); return el ? el.getAttribute('aria-expanded') : null; }, t.id);
          if (closed === 'true') result.issues.push({ check: 'menu', severity: 3, sig: t.sig, text: t.text, phase: 'interaction', detail: '« ' + (t.text || t.sig) + ' » ne se referme ni avec Échap ni avec un second clic' });
          // Remise à zéro pour le prochain
          await page.evaluate(() => { document.querySelectorAll('details[open]').forEach((d) => { d.open = false; }); });
          await page.goto(url, { waitUntil: 'domcontentloaded' });
          await page.waitForTimeout(400);
          await page.evaluate(listToggles);
        } catch (e) {
          if (/intercepts pointer events/.test(e.message)) {
            const by = (e.message.match(/<([a-z0-9]+[^>]{0,120})>[^\n]*intercepts pointer events/) || [])[1] || '';
            result.issues.push({ check: 'cible-recouverte', severity: 4, sig: t.sig, text: t.text, phase: 'interaction', detail: '« ' + (t.text || t.sig) + ' » ne reçoit pas le tap : un autre élément est au-dessus (' + by.replace(/\s+/g, ' ').slice(0, 100) + ')' });
          } else if (/not visible|outside of the viewport/.test(e.message)) {
            result.issues.push({ check: 'menu', severity: 2, sig: t.sig, text: t.text, phase: 'interaction', detail: '« ' + (t.text || t.sig) + ' » n\'est pas atteignable au doigt (hors écran ou invisible)' });
          }
          await page.goto(url, { waitUntil: 'domcontentloaded' }).catch(() => {});
          await page.waitForTimeout(300);
          await page.evaluate(listToggles).catch(() => {});
        }
      }
    }
  } catch (e) {
    result.issues.push({ check: 'chargement', severity: 5, sig: 'chargement', detail: 'Erreur : ' + e.message.split('\n')[0] });
  }
  for (const msg of [...new Set(errors)]) result.issues.push({ check: 'erreur-js', severity: 3, sig: msg.slice(0, 80), detail: msg });
  await context.close();
  return result;
}

function aggregate(results) {
  const groups = new Map();
  for (const r of results) {
    for (const i of r.issues) {
      const key = i.check + '|' + i.sig;
      if (!groups.has(key)) groups.set(key, { check: i.check, sig: i.sig, severity: 0, pages: new Set(), types: new Set(), widths: new Set(), langs: new Set(), examples: [], hints: new Set() });
      const g = groups.get(key);
      g.severity = Math.max(g.severity, i.severity);
      g.pages.add(r.rel); g.types.add(pageType(r.rel)); g.widths.add(r.width); g.langs.add(r.lang);
      (i.hints || []).filter(Boolean).forEach((h) => g.hints.add(h));
      if (g.examples.length < 3 && !g.examples.some((e) => e.detail === i.detail)) g.examples.push({ page: r.rel, width: r.width, lang: r.lang, detail: i.detail, path: i.path, text: i.text, rect: i.rect });
    }
  }
  const list = [...groups.values()].map((g) => ({ ...g, pages: [...g.pages].sort(), types: [...g.types].sort(), widths: [...g.widths].sort((a, b) => a - b), langs: [...g.langs], hints: [...g.hints] }));
  // Score : gravité ^2 × étendue (pages et largeurs touchées)
  for (const g of list) g.score = g.severity * g.severity * (1 + Math.log2(g.pages.length)) * (1 + g.widths.length / 4);
  list.sort((a, b) => b.score - a.score);
  return list;
}

function frenchReport(list, results, opts, pages) {
  const sevName = { 5: 'Critique', 4: 'Majeur', 3: 'Important', 2: 'Mineur', 1: 'Conseil' };
  const lines = [];
  lines.push('# Audit responsive smartphone : ' + (opts.label || opts.base || opts.dir));
  lines.push('');
  lines.push('Généré le ' + new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC. ' + pages.length + ' pages × ' + opts.widths.length + ' largeurs (' + opts.widths.join(', ') + ' px) × langues ' + opts.langs.join(', ') + ' = ' + results.length + ' rendus.');
  lines.push('');
  const bySev = {};
  for (const g of list) bySev[g.severity] = (bySev[g.severity] || 0) + 1;
  lines.push('Problèmes distincts : ' + list.length + ' (' + [5, 4, 3, 2, 1].filter((s) => bySev[s]).map((s) => bySev[s] + ' ' + sevName[s].toLowerCase()).join(', ') + ').');
  lines.push('');
  const scrolling = results.filter((r) => r.issues.some((i) => i.check === 'scroll-horizontal' && i.phase === 'chargement'));
  lines.push('Pages qui défilent horizontalement : ' + new Set(scrolling.map((r) => r.rel)).size + ' / ' + pages.length + '.');
  lines.push('');
  lines.push('## Problèmes classés');
  lines.push('');
  list.forEach((g, n) => {
    lines.push('### ' + (n + 1) + '. [' + sevName[g.severity] + '] ' + (CHECK_LABELS[g.check] || g.check) + ' : `' + g.sig + '`');
    lines.push('');
    lines.push('- Pages (' + g.pages.length + ') : ' + (g.pages.length > 8 ? g.pages.slice(0, 8).join(', ') + '…' : g.pages.join(', ')));
    lines.push('- Types : ' + g.types.join(', ') + ' · largeurs : ' + g.widths.join(', ') + ' px' + (g.langs.length > 1 || g.langs[0] !== 'en' ? ' · langues : ' + g.langs.join(', ') : ''));
    for (const e of g.examples) lines.push('- ' + e.page + ' @' + e.width + 'px' + (e.lang !== 'en' ? ' [' + e.lang + ']' : '') + ' : ' + e.detail + (e.text ? ' (« ' + e.text + ' »)' : '') + (e.path ? '\n  `' + e.path + '`' : ''));
    if (g.hints.length) lines.push('- Indices CSS : ' + g.hints.slice(0, 6).join(' ; '));
    lines.push('');
  });
  return lines.join('\n');
}

(async () => {
  const opts = parseArgs(process.argv);
  fs.mkdirSync(opts.out, { recursive: true });
  let server = null;
  let base = opts.base;
  if (opts.dir && !opts.base) {
    server = await serve(path.resolve(opts.dir));
    base = 'http://127.0.0.1:' + server.address().port + '/';
    opts.localOnly = true;
  }
  const listRoot = opts.pagesFrom || opts.dir;
  if (!listRoot) { console.error('--pages-from requis avec --base'); process.exit(2); }
  const pages = selectPages(walkHtml(path.resolve(listRoot)), opts);
  console.log('Pages : ' + pages.length + ' · largeurs : ' + opts.widths.join(',') + ' · langues : ' + opts.langs.join(','));
  const browser = await chromium.launch();
  const results = [];
  const jobs = [];
  for (const rel of pages) for (const lang of opts.langs) for (const w of opts.widths) jobs.push({ rel, lang, w });
  const CONCURRENCY = Number(process.env.RF_AUDIT_CONCURRENCY || 6);
  let done = 0;
  async function worker() {
    while (jobs.length) {
      const j = jobs.shift();
      const url = new URL(j.rel, base).href;
      const r = await auditPage(browser, url, j.w, j.lang, opts, j.rel);
      results.push(r);
      done++;
      if (done % 10 === 0) console.log('  ' + done + ' rendus…');
    }
  }
  await Promise.all(Array.from({ length: CONCURRENCY }, worker));
  await browser.close();
  if (server) server.close();
  results.sort((a, b) => a.rel.localeCompare(b.rel) || a.width - b.width);
  const list = aggregate(results);
  fs.writeFileSync(path.join(opts.out, 'resultats-bruts.json'), JSON.stringify(results, null, 1));
  fs.writeFileSync(path.join(opts.out, 'problemes.json'), JSON.stringify(list, null, 1));
  fs.writeFileSync(path.join(opts.out, 'rapport.md'), frenchReport(list, results, opts, pages));
  const crit = list.filter((g) => g.severity >= 4).length;
  console.log('Terminé : ' + list.length + ' problèmes distincts, dont ' + crit + ' critiques/majeurs. Rapport : ' + path.join(opts.out, 'rapport.md'));
  process.exitCode = crit ? 1 : 0;
})();
