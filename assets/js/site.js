(function(){
  var mainContent = document.querySelector('main');
  if(mainContent && !mainContent.id) mainContent.id = 'main-content';

  function safe(name, fn){
    try { fn(); } catch(err) { console.error('[site.js] ' + name + ' failed:', err); }
  }

  // Google Tag Manager is production-only and waits for explicit opt-in.
  safe('analytics-consent', function(){
    if(location.hostname !== 'ridersfanatics.com' && location.hostname !== 'www.ridersfanatics.com') return;

    var storageKey = 'rf_analytics_consent';
    var analyticsLoaded = false;

    function loadAnalytics(){
      if(analyticsLoaded) return;
      analyticsLoaded = true;
      window.dataLayer = window.dataLayer || [];
      window.gtag = window.gtag || function(){ window.dataLayer.push(arguments); };
      window.dataLayer.push({'gtm.start': new Date().getTime(), event: 'gtm.js'});
      var script = document.createElement('script');
      script.async = true;
      script.src = 'https://www.googletagmanager.com/gtm.js?id=GTM-K5JPKT2K';
      document.head.appendChild(script);
    }

    function savedChoice(){
      try { return localStorage.getItem(storageKey); } catch(error) { return null; }
    }

    function saveChoice(value){
      try { localStorage.setItem(storageKey, value); } catch(error) {}
    }

    function removeBanner(){
      var banner = document.querySelector('[data-analytics-consent]');
      if(banner) banner.remove();
    }

    function choose(value){
      saveChoice(value);
      removeBanner();
      if(value === 'granted') loadAnalytics();
    }

    function showBanner(){
      removeBanner();
      var banner = document.createElement('section');
      banner.className = 'analytics-consent';
      banner.setAttribute('data-analytics-consent', '');
      banner.setAttribute('role', 'dialog');
      banner.setAttribute('aria-label', 'Analytics preferences');
      banner.innerHTML = '<div><strong>Anonymous audience measurement</strong><p>Allow Google Analytics to help us understand which rider and competition pages are useful. Analytics stays disabled until you accept. <a href="/privacy.html">Privacy details</a></p></div><div class="analytics-consent-actions"><button type="button" data-consent="denied">Refuse</button><button class="analytics-consent-accept" type="button" data-consent="granted">Accept</button></div>';
      banner.querySelector('[data-consent="denied"]').addEventListener('click', function(){ choose('denied'); });
      banner.querySelector('[data-consent="granted"]').addEventListener('click', function(){ choose('granted'); });
      document.body.appendChild(banner);
    }

    var choice = savedChoice();
    if(choice === 'granted') loadAnalytics();
    else if(choice !== 'denied') showBanner();

    var footerLinks = document.querySelector('.footer-links');
    if(footerLinks && location.pathname === '/privacy.html'){
      var preferences = document.createElement('button');
      preferences.type = 'button';
      preferences.className = 'footer-consent-link';
      preferences.textContent = 'Analytics preferences';
      preferences.addEventListener('click', showBanner);
      footerLinks.appendChild(preferences);
    }
  });

  // Header shadow and direction-aware visibility on scroll. The header stays
  // available at the top, hides while reading down the page, and returns as
  // soon as the visitor makes a meaningful upward scroll.
  safe('header-scroll', function(){
    var header = document.querySelector('header');
    if(!header) return;
    var lastY = Math.max(0, window.scrollY || 0);
    var ticking = false;
    function update(){
      var currentY = Math.max(0, window.scrollY || 0);
      var delta = currentY - lastY;
      var menuOpen = !!document.querySelector('nav.links.open');
      header.classList.toggle('scrolled', currentY > 8);
      if(currentY <= 8 || menuOpen){
        header.classList.remove('nav-hidden');
      } else if(delta > 6){
        header.classList.add('nav-hidden');
      } else if(delta < -6){
        header.classList.remove('nav-hidden');
      }
      lastY = currentY;
      ticking = false;
    }
    window.addEventListener('scroll', function(){
      if(!ticking){
        ticking = true;
        window.requestAnimationFrame(update);
      }
    }, {passive:true});
    update();
  });

  // Rider pages get a compact liquid-glass section menu. It is generated from
  // the sections that are actually present, so winter and summer profiles do
  // not expose empty links and new equipment groups appear automatically.
  safe('rider-glass-menu', function(){
    if(!document.body.classList.contains('rider-page')) return;
    if(!window.matchMedia || !window.matchMedia('(max-width: 1024px)').matches) return;
    var main = document.querySelector('main');
    if(!main || document.querySelector('.rider-glass-menu')) return;

    function slug(value){
      return String(value || '').toLowerCase().trim()
        .replace(/&amp;|&/g, 'and').replace(/[^a-z0-9]+/g, '-')
        .replace(/^-+|-+$/g, '') || 'section';
    }
    function addId(element, fallback){
      if(!element) return null;
      if(!element.id) element.id = fallback;
      return element.id;
    }

    var entries = [];
    var hero = document.querySelector('.rider-hero');
    if(hero) entries.push({label:'Rider', id:addId(hero, 'rider-profile')});

    [['.bb-frame', 'Frame'], ['.bb-fork', 'Fork'], ['.bb-shock', 'Rear shock']].forEach(function(pair){
      var part = document.querySelector('.bike-build ' + pair[0]);
      if(part) entries.push({label:pair[1], id:addId(part, 'equipment-' + slug(pair[1]))});
    });

    document.querySelectorAll('.equip-group').forEach(function(group){
      var heading = group.querySelector('h3');
      var label = heading ? heading.textContent.trim() : '';
      if(!label) return;
      entries.push({label:label, id:addId(group, 'equipment-' + slug(label))});
    });

    var results = document.querySelector('[data-results-table]');
    if(results){
      var resultsSection = results.closest('.results-scroll') || results;
      entries.push({label:'Results', id:addId(resultsSection, 'results')});
    }
    if(entries.length < 2) return;

    var nav = document.createElement('nav');
    nav.className = 'rider-glass-menu';
    nav.setAttribute('aria-label', 'Rider page sections');
    nav.innerHTML = '<div class="rider-glass-menu-track">' + entries.map(function(entry){
      return '<a href="#' + entry.id + '">' + entry.label + '</a>';
    }).join('') + '</div>';
    main.appendChild(nav);

    var track = nav.querySelector('.rider-glass-menu-track');
    var links = Array.prototype.slice.call(nav.querySelectorAll('a'));
    var pageTrack = main.querySelector(':scope > .wrap');
    var mobileCarousel = window.matchMedia && window.matchMedia('(max-width: 560px)').matches;

    if(mobileCarousel && pageTrack){
      var resultsHeading = Array.prototype.find.call(pageTrack.querySelectorAll(':scope > .section-head'), function(heading){
        var title = heading.querySelector('h2');
        return title && title.textContent.trim().toLowerCase() === 'results';
      });
      if(resultsHeading){
        var resultsPanel = document.createElement('section');
        resultsPanel.className = 'rider-mobile-panel rider-mobile-results';
        pageTrack.insertBefore(resultsPanel, resultsHeading);
        var panelNode = resultsHeading;
        while(panelNode && !(panelNode.classList && panelNode.classList.contains('rider-related'))){
          var nextPanelNode = panelNode.nextElementSibling;
          resultsPanel.appendChild(panelNode);
          panelNode = nextPanelNode;
        }
      }
    }

    function pageSlideFor(element){
      if(!pageTrack || !element) return null;
      var slide = element;
      while(slide && slide.parentElement !== pageTrack) slide = slide.parentElement;
      return slide && slide.parentElement === pageTrack ? slide : null;
    }

    function setActive(link){
      if(!link) return;
      links.forEach(function(item){
        var active = item === link;
        item.classList.toggle('is-active', active);
        if(active) item.setAttribute('aria-current', 'location');
        else item.removeAttribute('aria-current');
      });
      if(track && track.scrollWidth > track.clientWidth){
        var targetLeft = link.offsetLeft - (track.clientWidth - link.offsetWidth) / 2;
        track.scrollTo({left:Math.max(0, targetLeft), behavior:'smooth'});
      }
    }
    function updateEdges(){
      if(!track) return;
      var max = track.scrollWidth - track.clientWidth;
      nav.classList.toggle('has-more-left', track.scrollLeft > 2);
      nav.classList.toggle('has-more-right', max > 2 && track.scrollLeft < max - 2);
    }
    if(track){
      track.addEventListener('scroll', updateEdges, {passive:true});
      window.addEventListener('resize', updateEdges);
    }
    setActive(links[0]);
    updateEdges();

    var activeLocked = false, unlockTimer = null;
    function unlockActive(){ activeLocked = false; }
    function lockActive(){
      activeLocked = true;
      clearTimeout(unlockTimer);
      unlockTimer = setTimeout(unlockActive, 1600);
    }
    function unlockSoon(){ if(activeLocked){ clearTimeout(unlockTimer); unlockTimer = setTimeout(unlockActive, 150); } }
    window.addEventListener('scrollend', unlockSoon);
    if(pageTrack) pageTrack.addEventListener('scrollend', unlockSoon);

    links.forEach(function(link){
      link.addEventListener('click', function(event){
        lockActive();
        setActive(link);
        if(!mobileCarousel || !pageTrack) return;
        var target = document.getElementById(link.getAttribute('href').slice(1));
        var slide = pageSlideFor(target);
        if(!slide) return;
        event.preventDefault();
        pageTrack.scrollTo({left:Math.max(0, slide.offsetLeft - pageTrack.offsetLeft), behavior:'smooth'});
      });
    });

    if('IntersectionObserver' in window){
      var sectionLinks = {};
      entries.forEach(function(entry, index){ sectionLinks[entry.id] = links[index]; });
      var observer = new IntersectionObserver(function(changes){
        var visible = changes.filter(function(change){ return change.isIntersecting; })
          .sort(function(a, b){
            var aDistance = mobileCarousel ? Math.abs(a.boundingClientRect.left) : Math.abs(a.boundingClientRect.top);
            var bDistance = mobileCarousel ? Math.abs(b.boundingClientRect.left) : Math.abs(b.boundingClientRect.top);
            return aDistance - bDistance;
          });
        if(visible[0] && !activeLocked) setActive(sectionLinks[visible[0].target.id]);
      }, mobileCarousel
        ? {root:pageTrack, rootMargin:'0px -42% 0px -42%', threshold:[0, .15, .5]}
        : {rootMargin:'-18% 0px -62% 0px', threshold:[0, .15, .5]});
      entries.forEach(function(entry){
        var section = document.getElementById(entry.id);
        if(section) observer.observe(section);
      });
    }

    var reducedTransparency = window.matchMedia && window.matchMedia('(prefers-reduced-transparency: reduce)').matches;
    var saveData = navigator.connection && navigator.connection.saveData;
    if(reducedTransparency || saveData || !window.WebGLRenderingContext) return;

    nav.dataset.config = JSON.stringify({
      blurAmount:.6,
      refraction:.45,
      chromAberration:.01,
      edgeHighlight:.12,
      specular:.18,
      fresnel:.82,
      distortion:.012,
      cornerRadius:34,
      zRadius:22,
      saturation:.08,
      tintStrength:.025,
      brightness:.035,
      shadowOpacity:.24,
      shadowSpread:14,
      shadowOffsetY:5,
      button:true
    });

    var script = document.querySelector('script[src*="assets/js/site.js"]');
    if(!script || !script.src) return;
    var moduleUrl = new URL('../vendor/liquidglass/index.js', script.src).href;
    var fontsReady = document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve();
    fontsReady.then(function(){ return import(moduleUrl); }).then(function(module){
      return module.LiquidGlass.init({root:main, glassElements:[nav]});
    }).then(function(instance){
      nav.classList.add('is-liquidglass-ready');
      window.__riderLiquidGlass = instance;
      window.addEventListener('pagehide', function(){ instance.destroy(); }, {once:true});
    }).catch(function(error){
      nav.classList.remove('is-liquidglass-ready');
      console.warn('[site.js] WebGL liquid glass fallback:', error);
    });
  });

  // Mobile nav toggle
  safe('mobile-nav', function(){
    document.querySelectorAll('.competition-menu-year-toggle').forEach(function (button) {
    button.addEventListener('click', function () {
      var panel = button.nextElementSibling;
      var open = button.getAttribute('aria-expanded') === 'true';
      button.setAttribute('aria-expanded', open ? 'false' : 'true');
      if (panel) panel.hidden = open;
      var mark = button.querySelector('span');
      if (mark) mark.textContent = open ? '+' : '−';
    });
  });

  var toggle = document.querySelector('.nav-toggle');
    var navLinks = document.querySelector('nav.links');
    if(!toggle || !navLinks) return;
    function setMenu(open){
      navLinks.classList.toggle('open', open);
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
    }
    toggle.addEventListener('click', function(){ setMenu(!navLinks.classList.contains('open')); });
    navLinks.querySelectorAll('a').forEach(function(a){
      a.addEventListener('click', function(){ setMenu(false); });
    });
    document.addEventListener('keydown', function(e){
      if(e.key === 'Escape' && navLinks.classList.contains('open')){
        setMenu(false);
        toggle.focus();
      }
    });
  });

  // Languages have their own indexable guide URLs. Do not create translated
  // query-string copies of every page: those URLs waste crawl budget and do
  // not provide distinct server-rendered content to search engines.
  safe('global-language-switcher', function(){
    var footer = document.querySelector('footer .footer-links') || document.querySelector('footer');
    if(!footer) return;

    var languages = [
      ['en', 'en', 'EN', 'English', '🇬🇧'],
      ['fr', 'fr', 'FR', 'Français', '🇫🇷'],
      ['es', 'es', 'ES', 'Español', '🇪🇸'],
      ['zh-cn', 'zh-CN', 'ZH', '简体中文', '🇨🇳']
    ];
    var guideMatch = location.pathname.match(/\/guides\/([^/]+)\/?/);
    if(guideMatch) return;
    var activeCode = 'en';
    var active = languages.filter(function(language){ return language[0] === activeCode; })[0] || languages[0];
    var logo = document.querySelector('header .logo');
    var siteRoot = logo ? new URL(logo.getAttribute('href'), document.baseURI) : new URL('./', document.baseURI);
    var details = document.querySelector('.header-language');
    if(!details){
      details = document.createElement('details');
      details.className = 'header-language';
      details.innerHTML = '<summary aria-label="Change language"><span class="language-flag" aria-hidden="true">' + active[4] + '</span><span>' + active[2] + '</span><span aria-hidden="true">⌄</span></summary><div class="header-language-menu" translate="no">' + languages.map(function(language){
        var current = language[0] === activeCode ? ' aria-current="page"' : '';
        var guideUrl = new URL('guides/' + language[0] + '/', siteRoot);
        return '<a href="' + guideUrl.href + '" hreflang="' + language[1] + '" lang="' + language[1] + '"' + current + '><span class="language-flag" aria-hidden="true">' + language[4] + '</span>' + language[3] + '</a>';
      }).join('') + '</div>';
    }
    details.classList.add('footer-language');
    footer.appendChild(details);
  });

  // Scroll-reveal
  safe('scroll-reveal', function(){
    var revealEls = document.querySelectorAll('.reveal');
    if(!revealEls.length) return;
    if('IntersectionObserver' in window){
      var io = new IntersectionObserver(function(entries){
        entries.forEach(function(entry){
          if(entry.isIntersecting){
            entry.target.classList.add('in-view');
            io.unobserve(entry.target);
          }
        });
      }, {threshold:0.12});
      revealEls.forEach(function(el){ io.observe(el); });
    } else {
      revealEls.forEach(function(el){ el.classList.add('in-view'); });
    }
  });

  // FAQ accordion
  safe('faq-accordion', function(){
    document.querySelectorAll('.faq-item').forEach(function(item){
      var q = item.querySelector('.faq-q');
      var a = item.querySelector('.faq-a');
      if(!q || !a) return;
      function setOpen(open){
        item.classList.toggle('open', open);
        q.setAttribute('aria-expanded', open ? 'true' : 'false');
        a.hidden = !open;
        a.style.maxHeight = open ? a.scrollHeight + 'px' : null;
      }
      q.addEventListener('click', function(){
        var isOpen = item.classList.contains('open');
        document.querySelectorAll('.faq-item.open').forEach(function(openItem){
          if(openItem !== item){
            var openQ = openItem.querySelector('.faq-q');
            var openA = openItem.querySelector('.faq-a');
            openItem.classList.remove('open');
            if(openQ) openQ.setAttribute('aria-expanded', 'false');
            if(openA){ openA.hidden = true; openA.style.maxHeight = null; }
          }
        });
        setOpen(!isOpen);
      });
    });
  });

  // Best Equipment marquee — continuous slow scroll, pauses on hover, draggable.
  // The track holds two copies of the card set; when one full set has scrolled
  // past, the offset wraps back seamlessly.
  safe('carousel', function(){
    document.querySelectorAll('[data-marquee]').forEach(function(marquee){
      var track = marquee.querySelector('.carousel-track');
      if(!track) return;
      var reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      var SPEED = 28; // px per second
      var x = 0;
      var half = 0;
      var paused = false;
      var dragging = false;
      var lastTime = null;

      function measure(){ half = track.scrollWidth / 2; }
      measure();
      window.addEventListener('resize', measure);

      function tick(now){
        if(lastTime === null) lastTime = now;
        var dt = Math.min((now - lastTime) / 1000, 0.1);
        lastTime = now;
        if(!paused && !dragging && !reducedMotion){ x -= SPEED * dt; }
        if(half > 0){
          while(x <= -half) x += half;
          while(x > 0) x -= half;
        }
        track.style.transform = 'translateX(' + x + 'px)';
        requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);

      marquee.addEventListener('mouseenter', function(){ paused = true; });
      marquee.addEventListener('mouseleave', function(){ paused = false; });

      // Drag to browse (pointer events cover touch + mouse)
      var startX = 0, startTrackX = 0, moved = 0;
      function dragMove(e){
        if(!dragging) return;
        var d = e.clientX - startX;
        if(Math.abs(d) > moved) moved = Math.abs(d);
        x = startTrackX + d;
      }
      function dragEnd(){
        dragging = false;
        window.removeEventListener('pointermove', dragMove);
        window.removeEventListener('pointerup', dragEnd);
      }
      track.addEventListener('pointerdown', function(e){
        dragging = true;
        startX = e.clientX;
        startTrackX = x;
        moved = 0;
        window.addEventListener('pointermove', dragMove);
        window.addEventListener('pointerup', dragEnd);
      });
      // A real drag shouldn't trigger the link under the pointer on release
      track.addEventListener('click', function(e){
        if(moved > 8){
          e.preventDefault();
          e.stopPropagation();
          moved = 0;
        }
      }, true);
    });
  });

  // Rider grid filters (riders.html only)
  safe('rider-filters', function(){
    var grid = document.querySelector('[data-rider-grid]');
    if(!grid) return;
    var cards = Array.prototype.slice.call(grid.querySelectorAll('.rider-card'));
    var filterBtns = Array.prototype.slice.call(document.querySelectorAll('[data-filter]'));
    var searchInput = document.querySelector('[data-search]');
    var activeFilter = 'all';

    function applyFilters(){
      var term = (searchInput && searchInput.value || '').trim().toLowerCase();
      cards.forEach(function(card){
        var cat = card.getAttribute('data-category');
        var sports = (card.getAttribute('data-sports') || '').split(/\s+/).filter(Boolean);
        var haystack = card.getAttribute('data-search') || '';
        var matchesFilter = activeFilter === 'all' || cat === activeFilter || sports.indexOf(activeFilter) !== -1;
        var matchesSearch = !term || haystack.indexOf(term) !== -1;
        card.style.display = (matchesFilter && matchesSearch) ? '' : 'none';
      });
    }

    var filterHashes = {'all':'grid', 'Men Elite':'men', 'Women Elite':'women', 'ski':'ski', 'snowboard':'snowboard'};

    filterBtns.forEach(function(btn){
      btn.addEventListener('click', function(){
        filterBtns.forEach(function(b){ b.classList.remove('active'); b.setAttribute('aria-pressed', 'false'); });
        btn.classList.add('active');
        btn.setAttribute('aria-pressed', 'true');
        activeFilter = btn.getAttribute('data-filter');
        applyFilters();
        var nextHash = filterHashes[activeFilter] || 'grid';
        window.history.replaceState(null, '', window.location.pathname + '#' + nextHash);
      });
    });

    if(searchInput){
      searchInput.addEventListener('input', applyFilters);
    }

    // Filters use fragments so crawlers see one canonical directory URL.
    // Legacy query-string links remain supported until their 301 redirects
    // have been fully processed by search engines.
    var params = new URLSearchParams(window.location.search);
    var hashFilters = {'#grid':'all', '#men':'Men Elite', '#women':'Women Elite', '#ski':'ski', '#snowboard':'snowboard'};
    function activateLocationFilter(urlFilter){
      if(!urlFilter) return;
      var match = filterBtns.find(function(b){
        return b.getAttribute('data-filter') === urlFilter;
      });
      if(match){ match.click(); }
    }
    activateLocationFilter(params.get('filter') || hashFilters[window.location.hash]);
    window.addEventListener('hashchange', function(){
      activateLocationFilter(hashFilters[window.location.hash]);
    });
  });

  // Homepage DH rankings: general UCI order first, then one completed event.
  safe('home-rankings', function(){
    var root = document.querySelector('[data-home-rankings]');
    if(!root) return;
    var viewButtons = Array.prototype.slice.call(root.querySelectorAll('[data-home-ranking-view]'));
    var panels = Array.prototype.slice.call(root.querySelectorAll('[data-home-ranking-panel]'));

    function render(){
      var active = viewButtons.find(function(button){ return button.classList.contains('active'); });
      var activeView = active ? active.getAttribute('data-home-ranking-view') : 'global';
      panels.forEach(function(panel){
        panel.classList.toggle('is-shown', panel.getAttribute('data-ranking-view') === activeView);
      });
    }
    viewButtons.forEach(function(button){
      button.addEventListener('click', function(){
        viewButtons.forEach(function(item){
          item.classList.remove('active');
          item.setAttribute('aria-selected', 'false');
        });
        button.classList.add('active');
        button.setAttribute('aria-selected', 'true');
        render();
      });
    });
    render();
  });

  // Standings page: pick a group (Men / Women / Teams) and a competition.
  // Every table is rendered; only the matching one is shown.
  safe('standings', function(){
    var blocks = Array.prototype.slice.call(document.querySelectorAll('[data-standings]'));
    if(!blocks.length) return;
    var groupBar = document.querySelector('[data-standings-filters]');
    var compBar = document.querySelector('[data-standings-comp-filters]');
    var stageBar = document.querySelector('[data-standing-stage-filters]');
    var searchInput = document.querySelector('[data-standings-search]');

    function activeOf(bar, attr){
      if(!bar) return null;
      var btn = bar.querySelector('.filter-btn.active') || bar.querySelector('.filter-btn');
      return btn && btn.getAttribute(attr);
    }

    function render(){
      var comp = activeOf(compBar, 'data-standings-comp');
      if(groupBar && comp){
        var availableGroups = blocks.filter(function(block){
          return block.getAttribute('data-competition') === comp;
        }).map(function(block){
          return block.getAttribute('data-standings');
        });
        var groupButtons = Array.prototype.slice.call(groupBar.querySelectorAll('.filter-btn'));
        groupButtons.forEach(function(button){
          button.hidden = availableGroups.indexOf(button.getAttribute('data-standings-group')) === -1;
        });
        var activeGroup = groupBar.querySelector('.filter-btn.active');
        if(!activeGroup || activeGroup.hidden){
          groupButtons.forEach(function(button){
            button.classList.remove('active');
            button.setAttribute('aria-selected', 'false');
          });
          var firstAvailable = groupButtons.find(function(button){ return !button.hidden; });
          if(firstAvailable){
            firstAvailable.classList.add('active');
            firstAvailable.setAttribute('aria-selected', 'true');
          }
        }
      }
      var group = activeOf(groupBar, 'data-standings-group');
      var stage = activeOf(stageBar, 'data-standing-stage');
      var term = (searchInput && searchInput.value || '').trim().toLowerCase();
      blocks.forEach(function(b){
        var okGroup = !group || b.getAttribute('data-standings') === group;
        var okComp = !comp || b.getAttribute('data-competition') === comp;
        var okStage = !stage || b.getAttribute('data-standing-stage') === stage;
        var isShown = okGroup && okComp && okStage;
        b.classList.toggle('is-shown', isShown);
        var rows = Array.prototype.slice.call(b.querySelectorAll('[data-standing-row]'));
        var shown = 0;
        rows.forEach(function(row){
          var match = !term || (row.getAttribute('data-search') || '').indexOf(term) !== -1;
          row.hidden = !match;
          if(match) shown += 1;
        });
        var empty = b.querySelector('.standings-empty');
        var scrolls = Array.prototype.slice.call(b.querySelectorAll('.standings-scroll'));
        if(empty) empty.hidden = shown !== 0;
        scrolls.forEach(function(scroll){ scroll.hidden = shown === 0; });
      });
    }

    [[groupBar, 'data-standings-group'], [compBar, 'data-standings-comp'], [stageBar, 'data-standing-stage']].forEach(function(pair){
      var bar = pair[0];
      if(!bar) return;
      bar.querySelectorAll('.filter-btn').forEach(function(btn){
        btn.addEventListener('click', function(){
          bar.querySelectorAll('.filter-btn').forEach(function(b){
            b.classList.remove('active');
            if(b.hasAttribute('aria-selected')) b.setAttribute('aria-selected', 'false');
          });
          btn.classList.add('active');
          if(btn.hasAttribute('aria-selected')) btn.setAttribute('aria-selected', 'true');
          render();
        });
      });
    });

    if(searchInput) searchInput.addEventListener('input', render);

    [groupBar, stageBar].forEach(function(tabBar){
      if(!tabBar) return;
      tabBar.addEventListener('keydown', function(e){
        if(e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
        var tabs = Array.prototype.slice.call(tabBar.querySelectorAll('[role="tab"]'));
        var current = tabs.indexOf(document.activeElement);
        if(current < 0) return;
        e.preventDefault();
        var direction = e.key === 'ArrowRight' ? 1 : -1;
        var next = tabs[(current + direction + tabs.length) % tabs.length];
        next.focus();
        next.click();
      });
    });

    blocks.forEach(function(block){
      var scroller = block.querySelector('.standings-scroll');
      var hint = block.querySelector('.standings-swipe');
      if(!scroller || !hint) return;
      function updateHint(){
        hint.classList.toggle('is-complete',
          scroller.scrollLeft + scroller.clientWidth >= scroller.scrollWidth - 4);
      }
      scroller.addEventListener('scroll', updateHint, {passive:true});
      updateHint();
    });

    render();
  });

  // Results: narrow the table to one competition (rider pages)
  safe('competition-filters', function(){
    var bar = document.querySelector('[data-competition-filters]');
    var table = document.querySelector('[data-results-table]');
    if(!bar || !table) return;
    var btns = Array.prototype.slice.call(bar.querySelectorAll('[data-competition-filter]'));
    var rows = Array.prototype.slice.call(table.querySelectorAll('tbody tr'));

    function apply(want){
      rows.forEach(function(row){
        row.style.display = (row.getAttribute('data-competition') === want) ? '' : 'none';
      });
    }

    btns.forEach(function(btn){
      btn.addEventListener('click', function(){
        btns.forEach(function(b){ b.classList.remove('active'); });
        btn.classList.add('active');
        apply(btn.getAttribute('data-competition-filter'));
      });
    });

    // The markup ships every row; without this the table would show all
    // competitions while a single chip claims to be selected.
    var initial = bar.querySelector('.filter-btn.active') || btns[0];
    if(initial) apply(initial.getAttribute('data-competition-filter'));
  });

  // Competition directory: filter the available series by their Notion season.
  safe('competition-year-filter', function(){
    var select = document.querySelector('[data-competition-year-filter]');
    var list = document.querySelector('[data-competition-year-list]');
    if(!select || !list) return;
    var cards = Array.prototype.slice.call(list.querySelectorAll('[data-competition-year]'));
    var count = document.querySelector('[data-competition-year-count]');
    var empty = document.querySelector('[data-competition-year-empty]');

    function applyYear(){
      var year = select.value;
      var visible = 0;
      cards.forEach(function(card){
        var years = (card.getAttribute('data-competition-year') || '').split(/\s+/).filter(Boolean);
        var show = year === 'all' || years.indexOf(year) !== -1;
        card.hidden = !show;
        if(show) visible += 1;
      });
      if(count) count.textContent = visible + (visible === 1 ? ' competition' : ' competitions');
      if(empty) empty.hidden = visible !== 0;
    }

    select.addEventListener('change', applyYear);
    applyYear();
  });

  // Frame reveal — the outline draws itself, turns into a pencil sketch, then
  // resolves into the photo. Held until the composition is scrolled into view
  // so nobody misses it, and replayable afterwards.
  safe('frame-reveal', function(){
    var nodes = Array.prototype.slice.call(document.querySelectorAll('[data-frame-reveal]'));
    if(!nodes.length) return;
    if(window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

    var SEQUENCE_MS = 5800;

    nodes.forEach(function(node){
      var draw = node.querySelector('.bb-draw');
      var panel = node.closest('.bike-build');
      if(!draw || !panel) return;

      var baseSrc = draw.getAttribute('src');
      var runs = 0;
      var doneTimer = null;
      node.classList.add('armed');

      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'bb-replay';
      btn.textContent = '↻ Replay';
      panel.appendChild(btn);

      function play(){
        runs += 1;
        clearTimeout(doneTimer);
        node.classList.remove('playing');
        panel.classList.remove('reveal-done');
        void node.offsetWidth;  // reflow, so re-adding the class restarts the CSS animations
        // Reloading the SVG restarts the stroke-dashoffset animation it carries
        // internally; without this the outline would only ever draw once.
        draw.setAttribute('src', baseSrc.split('?')[0] + '?r=' + runs);
        node.classList.add('playing');
        doneTimer = setTimeout(function(){ panel.classList.add('reveal-done'); }, SEQUENCE_MS);
      }

      btn.addEventListener('click', function(e){
        e.preventDefault();
        e.stopPropagation();
        play();
      });

      if(!('IntersectionObserver' in window)){ play(); return; }
      var io = new IntersectionObserver(function(entries){
        entries.forEach(function(entry){
          if(!entry.isIntersecting) return;
          io.unobserve(node);
          play();
        });
      }, { threshold: 0.35 });
      io.observe(node);
    });
  });

  // Newsletter signup. The form posts over fetch so the reader never leaves the
  // page, and every outcome lands in the status line. Without JS the form still
  // submits natively to the same endpoint, so nothing is lost.
  document.querySelectorAll('form[data-newsletter]').forEach(function(form){
    var status = form.parentNode.querySelector('[data-newsletter-status]');
    var button = form.querySelector('button[type="submit"]');
    var email  = form.querySelector('input[type="email"]');
    var trap   = form.querySelector('.nl-trap input');
    var idle   = button ? button.textContent : 'Subscribe';

    function say(message, state){
      if (!status) return;
      status.textContent = message;
      status.className = 'cta-status' + (state ? ' is-' + state : '');
    }

    form.addEventListener('submit', function(e){
      e.preventDefault();
      if (trap && trap.value) return;            // bot: accept silently, send nothing
      if (!email || !email.value.trim()) { say('Enter your email address.', 'error'); email && email.focus(); return; }
      if (!email.checkValidity())        { say('That email address looks off.', 'error'); email.focus(); return; }
      if (form.dataset.sending === '1') return;  // double click, double signup

      form.dataset.sending = '1';
      button.disabled = true;
      button.textContent = 'Sending…';
      say('Signing you up…');

      fetch(form.action, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          email: email.value.trim(),
          source: window.location.pathname,
          submitted_at: new Date().toISOString()
        })
      }).then(function(res){
        if (!res.ok) throw new Error(res.status);
        form.reset();
        form.hidden = true;
        say('You are in. The next setup sheet lands the morning after the round.', 'done');
      }).catch(function(){
        // Never pretend it worked — that is the whole point of this rewrite.
        say('That did not go through. Try again in a moment.', 'error');
      }).then(function(){
        form.dataset.sending = '';
        button.disabled = false;
        button.textContent = idle;
      });
    });

    // Clear a stale error as soon as the reader starts fixing it
    email && email.addEventListener('input', function(){
      if (status && status.classList.contains('is-error')) say('');
    });
  });

  // The public Brevo form endpoint accepts a regular HTML POST. Targeting a
  // hidden iframe keeps the reader on RidersFanatics and keeps the API key on
  // Brevo's side. Brevo then handles the signup and confirmation email.
  safe('brevo-newsletter', function(){
    document.querySelectorAll('form[data-brevo-newsletter]').forEach(function(form){
      var status = form.parentNode.querySelector('[data-brevo-newsletter-status]');
      var responseFrame = form.parentNode.querySelector('iframe[name="brevo-newsletter-response"]');
      var button = form.querySelector('button[type="submit"]');
      var email = form.querySelector('input[type="email"]');
      var trap = form.querySelector('.nl-trap input');
      var idle = button ? button.textContent : 'Join the newsletter';
      var waiting = false;

      function say(message, state){
        if (!status) return;
        status.textContent = message;
        status.className = 'cta-status' + (state ? ' is-' + state : '');
      }

      form.addEventListener('submit', function(event){
        if (trap && trap.value) {
          event.preventDefault();
          form.reset();
          return;
        }
        if (!email || !email.checkValidity()) {
          event.preventDefault();
          say('Enter a valid email address.', 'error');
          email && email.focus();
          return;
        }
        if (waiting) {
          event.preventDefault();
          return;
        }
        waiting = true;
        button.disabled = true;
        button.textContent = 'Sending…';
        say('Securely sending your request to Brevo…');
      });

      responseFrame && responseFrame.addEventListener('load', function(){
        if (!waiting) return;
        waiting = false;
        form.reset();
        button.disabled = false;
        button.textContent = idle;
        say('You are subscribed. Check your inbox for our welcome email.', 'done');
      });

      email && email.addEventListener('input', function(){
        if (status && status.classList.contains('is-error')) say('');
      });
    });
  });

  // Contact form progressive enhancement. Native POST remains available when
  // JavaScript is disabled; with JavaScript the visitor stays on the page and
  // receives an honest success or failure message from the server.
  safe('contact-form', function(){
    document.querySelectorAll('form[data-contact]').forEach(function(form){
      var status = form.querySelector('[data-contact-status]');
      var button = form.querySelector('button[type="submit"]');
      var started = form.querySelector('input[name="form_started"]');
      var idle = button ? button.textContent : 'Send message';

      if(started) started.value = String(Math.floor(Date.now() / 1000));

      function say(message, state){
        if(!status) return;
        status.textContent = message;
        status.className = 'contact-status' + (state ? ' is-' + state : '');
      }

      var params = new URLSearchParams(window.location.search);
      if(params.get('sent') === '1') say('Message sent. Thank you — we will review it as soon as possible.', 'done');
      if(params.get('error') === '1') say('The message could not be sent. Please email contact@ridersfanatics.com instead.', 'error');

      form.addEventListener('submit', function(e){
        if(!window.fetch || !window.FormData) return;
        e.preventDefault();
        if(!form.checkValidity()){
          form.reportValidity();
          say('Please complete the required fields.', 'error');
          return;
        }
        if(form.dataset.sending === '1') return;

        form.dataset.sending = '1';
        button.disabled = true;
        button.textContent = 'Sending…';
        say('Sending your message…');

        fetch(form.action, {
          method: 'POST',
          headers: {'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'},
          body: new FormData(form),
          credentials: 'same-origin'
        }).then(function(res){
          return res.json().catch(function(){ return {}; }).then(function(data){
            if(!res.ok || !data.ok) throw new Error(data.message || String(res.status));
            return data;
          });
        }).then(function(){
          form.reset();
          if(started) started.value = String(Math.floor(Date.now() / 1000));
          say('Message sent. Thank you — we will review it as soon as possible.', 'done');
        }).catch(function(){
          say('The message could not be sent. Please try again or email contact@ridersfanatics.com.', 'error');
        }).then(function(){
          form.dataset.sending = '';
          button.disabled = false;
          button.textContent = idle;
        });
      });

      form.addEventListener('input', function(){
        if(status && status.classList.contains('is-error')) say('');
      });
    });
  });

  // "Random rider" CTA — the markup ships with a working href so the button
  // still goes somewhere without JS; here we make it land on a random rider,
  // and never on the rider opened just before, even after coming back.
  safe('random-rider', function(){
    document.querySelectorAll('[data-random-rider]').forEach(function(btn){
      var slugs = (btn.getAttribute('data-random-rider') || '').split(',').filter(Boolean);
      var prioritySlugs = (btn.getAttribute('data-random-rider-priority') || '').split(',').filter(Boolean);
      var configuredChance = Number(btn.getAttribute('data-random-rider-priority-chance'));
      var priorityChance = Number.isFinite(configuredChance)
        ? Math.max(0, Math.min(1, configuredChance))
        : 0;
      if(slugs.length < 2) return;
      var prefix = btn.getAttribute('data-rider-prefix') || 'riders/';
      // Remember the last rider opened for the whole browsing session, so
      // coming back to the homepage never offers the rider just visited.
      var storageKey = 'rf_random_rider_last:' + prefix;
      function readLast(){
        try { return window.sessionStorage.getItem(storageKey); } catch(e){ return null; }
      }
      function writeLast(slug){
        try { window.sessionStorage.setItem(storageKey, slug); } catch(e){}
      }
      var last = readLast();
      var next = null;

      function roll(){
        var pool = prioritySlugs.length && Math.random() < priorityChance ? prioritySlugs : slugs;
        var choices = pool.filter(function(slug){ return slug !== last; });
        // A priority pool containing only the previous rider must not trap the
        // selector. Fall back to every other rider while keeping all profiles eligible.
        if(!choices.length) choices = slugs.filter(function(slug){ return slug !== last; });
        next = choices[Math.floor(Math.random() * choices.length)];
        btn.setAttribute('href', prefix + next + '.html');
      }

      // The href always shows the rider the button will open: what is
      // hovered, middle-clicked or opened in a new tab is what you get.
      function used(){
        last = next;
        writeLast(last);
      }

      roll();
      btn.addEventListener('click', function(e){
        if(e.button !== 0) return;
        used();
        // Modifier-clicks open the current href in a new tab or window; draw
        // the following rider once the browser has read this one.
        if(e.metaKey || e.ctrlKey || e.shiftKey) setTimeout(roll, 0);
      });
      btn.addEventListener('auxclick', function(e){
        if(e.button !== 1) return;
        used();
        setTimeout(roll, 0);
      });
      // Back/forward cache restores the old page as it was: re-draw against
      // the rider opened most recently.
      window.addEventListener('pageshow', function(e){
        if(!e.persisted) return;
        last = readLast();
        roll();
      });
    });
  });

  // Simple equipment comparator. Products are selected on category pages and
  // stored locally in the visitor's browser; no account or server is required.
  safe('equipment-compare', function(){
    var buttons = Array.prototype.slice.call(document.querySelectorAll('[data-compare-product]'));
    var page = document.querySelector('[data-compare-page]');
    if(!buttons.length && !page) return;

    var STORAGE_KEY = 'rf_equipment_compare_v1';
    var MAX_ITEMS = 4;

    function readSelection(){
      try {
        var value = JSON.parse(window.localStorage.getItem(STORAGE_KEY) || '[]');
        if(!Array.isArray(value)) return [];
        return value.filter(function(item){
          return item && typeof item.id === 'string' && typeof item.category === 'string' && typeof item.title === 'string';
        }).slice(0, MAX_ITEMS);
      } catch(err) { return []; }
    }

    function saveSelection(items){
      selection = items.slice(0, MAX_ITEMS);
      try { window.localStorage.setItem(STORAGE_KEY, JSON.stringify(selection)); } catch(err) {}
      updateButtons();
      updateTray();
      renderPage();
    }

    function make(tag, className, text){
      var node = document.createElement(tag);
      if(className) node.className = className;
      if(text !== undefined) node.textContent = text;
      return node;
    }

    var selection = readSelection();
    var tray = null;
    var trayCount = null;
    var trayStatus = null;
    var trayLink = null;

    function ensureTray(){
      if(!buttons.length || tray) return;
      tray = make('aside', 'compare-tray');
      tray.setAttribute('aria-live', 'polite');
      var copy = make('div', 'compare-tray-copy');
      trayCount = make('strong', '', '0 products selected');
      trayStatus = make('span', '', 'Select 2 to 4 products from this category.');
      copy.appendChild(trayCount);
      copy.appendChild(trayStatus);
      var actions = make('div', 'compare-tray-actions');
      var clear = make('button', 'compare-clear', 'Clear');
      clear.type = 'button';
      clear.addEventListener('click', function(){ saveSelection([]); });
      trayLink = make('a', 'btn btn-solid compare-open', 'Compare');
      trayLink.href = '/compare.html';
      trayLink.addEventListener('click', function(e){
        if(selection.length < 2) e.preventDefault();
      });
      actions.appendChild(clear);
      actions.appendChild(trayLink);
      tray.appendChild(copy);
      tray.appendChild(actions);
      document.body.appendChild(tray);
    }

    function updateButtons(){
      buttons.forEach(function(button){
        var product;
        try { product = JSON.parse(button.getAttribute('data-compare-product') || '{}'); } catch(err) { return; }
        var selected = selection.some(function(item){ return item.id === product.id; });
        button.classList.toggle('is-selected', selected);
        button.setAttribute('aria-pressed', selected ? 'true' : 'false');
        button.textContent = selected ? 'Selected' : 'Compare';
      });
    }

    function updateTray(message){
      ensureTray();
      if(!tray) return;
      tray.classList.toggle('is-visible', selection.length > 0);
      trayCount.textContent = selection.length + ' product' + (selection.length === 1 ? '' : 's') + ' selected';
      var categoryName = selection.length ? (selection[0].categoryLabel || selection[0].category || 'products') : 'products';
      trayStatus.textContent = message || (selection.length < 2 ? 'Select at least one more product.' : 'Ready to compare ' + categoryName.toLowerCase() + '.');
      var ready = selection.length >= 2;
      trayLink.classList.toggle('is-disabled', !ready);
      trayLink.setAttribute('aria-disabled', ready ? 'false' : 'true');
    }

    buttons.forEach(function(button){
      button.addEventListener('click', function(){
        var product;
        try { product = JSON.parse(button.getAttribute('data-compare-product') || '{}'); } catch(err) { return; }
        var index = selection.findIndex(function(item){ return item.id === product.id; });
        if(index !== -1){
          selection.splice(index, 1);
          saveSelection(selection);
          return;
        }
        if(selection.length && selection[0].category !== product.category){
          selection = [product];
          saveSelection(selection);
          updateTray('New category started. Select another ' + product.categoryLabel.toLowerCase() + '.');
          return;
        }
        if(selection.length >= MAX_ITEMS){
          updateTray('Maximum reached: remove one product before adding another.');
          return;
        }
        selection.push(product);
        saveSelection(selection);
      });
    });

    function addFact(card, label, value){
      var row = make('div', 'compare-fact');
      row.appendChild(make('span', '', label));
      row.appendChild(make('strong', '', value));
      card.appendChild(row);
    }

    function renderPage(){
      if(!page) return;
      while(page.firstChild) page.removeChild(page.firstChild);
      if(!selection.length){
        var empty = make('div', 'compare-empty');
        empty.appendChild(make('h2', '', 'No products selected yet.'));
        empty.appendChild(make('p', '', 'Open an equipment category and select between two and four products marked “Compare”.'));
        var browse = make('a', 'btn btn-solid', 'Browse equipment');
        browse.href = 'equipment.html';
        empty.appendChild(browse);
        page.appendChild(empty);
        return;
      }

      var heading = make('div', 'compare-page-head');
      var titleWrap = make('div');
      titleWrap.appendChild(make('div', 'label', selection[0].competition || 'Current competition'));
      titleWrap.appendChild(make('h2', '', (selection[0].categoryLabel || selection[0].category) + ' comparison'));
      heading.appendChild(titleWrap);
      var clearAll = make('button', 'compare-clear', 'Clear comparison');
      clearAll.type = 'button';
      clearAll.addEventListener('click', function(){ saveSelection([]); });
      heading.appendChild(clearAll);
      page.appendChild(heading);

      if(selection.length < 2){
        page.appendChild(make('p', 'compare-hint', 'Select at least one more product from the same category to complete the comparison.'));
      }

      var grid = make('div', 'compare-grid');
      selection.forEach(function(product){
        var card = make('article', 'compare-card');
        var remove = make('button', 'compare-remove', 'Remove');
        remove.type = 'button';
        remove.setAttribute('aria-label', 'Remove ' + product.title + ' from comparison');
        remove.addEventListener('click', function(){
          saveSelection(selection.filter(function(item){ return item.id !== product.id; }));
        });
        card.appendChild(remove);
        if(product.image && product.image.indexOf('/assets/img/equipment/') === 0){
          var image = document.createElement('img');
          image.src = product.image;
          image.alt = product.title;
          image.loading = 'lazy';
          card.appendChild(image);
        } else {
          card.appendChild(make('div', 'compare-placeholder', 'RF'));
        }
        card.appendChild(make('div', 'label', product.brand || product.categoryLabel));
        card.appendChild(make('h3', '', product.title));
        addFact(card, 'Tracked riders', String(product.riderCount || 0));
        addFact(card, 'Competition points', String(product.points || 0));
        addFact(card, 'Teams', (product.teams || []).join(', ') || '—');

        var riders = make('div', 'compare-riders');
        riders.appendChild(make('span', '', 'Riders'));
        var riderLinks = make('div');
        (product.riders || []).forEach(function(rider){
          if(!rider || typeof rider.url !== 'string' || rider.url.indexOf('/riders/') !== 0) return;
          var link = make('a', '', rider.name || 'Rider');
          link.href = rider.url;
          riderLinks.appendChild(link);
        });
        if(!riderLinks.childNodes.length) riderLinks.appendChild(make('em', '', 'No rider linked'));
        riders.appendChild(riderLinks);
        card.appendChild(riders);

        if(product.productUrl && /^https?:\/\//.test(product.productUrl)){
          var source = make('a', 'shop-btn compare-source', 'Product details');
          source.href = product.productUrl;
          source.target = '_blank';
          source.rel = 'noopener sponsored';
          card.appendChild(source);
        }
        grid.appendChild(card);
      });
      page.appendChild(grid);
    }

    updateButtons();
    updateTray();
    renderPage();
  });

  // Keep the latest race winners for the first visit of each local day. Every
  // following navigation or reload rotates both riders and their shared kit.
  safe('daily-promo-rotation', function(){
    var strip = document.querySelector('[data-promo-prefix]');
    if(!strip) return;
    var now = new Date();
    var today = [now.getFullYear(), String(now.getMonth() + 1).padStart(2, '0'), String(now.getDate()).padStart(2, '0')].join('-');
    var storageKey = 'rf-promo-first-visit';
    try {
      if(localStorage.getItem(storageKey) !== today){
        localStorage.setItem(storageKey, today);
        return;
      }
    } catch(err) {
      return;
    }

    var data = window.RF_PROMO_POOL || {};
        var riders = Array.isArray(data.riders) ? data.riders : [];
        var women = riders.filter(function(rider){ return rider.gender === 'Women Elite'; });
        var men = riders.filter(function(rider){ return rider.gender === 'Men Elite'; });
        var womenCard = strip.querySelector('[data-promo-role="women"]');
        var menCard = strip.querySelector('[data-promo-role="men"]');
        var equipmentCard = strip.querySelector('[data-promo-role="equipment"]');
        if(!women.length || !men.length || !womenCard || !menCard || !equipmentCard) return;

        function choose(pool, excludedSlug){
          var choices = pool.filter(function(item){ return item.slug !== excludedSlug; });
          if(!choices.length) choices = pool;
          return choices[Math.floor(Math.random() * choices.length)];
        }
        function setMedia(card, source, fallback){
          var media = card.querySelector('.promo-card-media');
          if(!media) return;
          media.textContent = '';
          if(source){
            var image = document.createElement('img');
            image.src = source;
            image.alt = '';
            image.loading = 'lazy';
            image.width = 180;
            image.height = 180;
            media.appendChild(image);
          } else {
            var placeholder = document.createElement('span');
            placeholder.className = 'promo-initials';
            placeholder.setAttribute('aria-hidden', 'true');
            placeholder.textContent = fallback;
            media.appendChild(placeholder);
          }
        }
        function updateRider(card, rider, label){
          var words = rider.name.trim().split(/\s+/);
          var initials = (words[0] ? words[0][0] : '') + (words.length > 1 ? words[words.length - 1][0] : '');
          setMedia(card, rider.photo, initials.toUpperCase());
          card.querySelector('.direct-ad-disclosure').textContent = label;
          card.querySelector('strong').textContent = rider.name;
          card.querySelector('p').textContent = rider.team;
          var link = card.querySelector('a');
          link.href = rider.href;
          link.innerHTML = 'View profile <span aria-hidden="true">→</span>';
        }

        var woman = choose(women, womenCard.getAttribute('data-current-slug'));
        var man = choose(men, menCard.getAttribute('data-current-slug'));
        updateRider(womenCard, woman, 'Random Women');
        updateRider(menCard, man, 'Random Men');

        var womanProducts = {};
        (woman.equipment || []).forEach(function(item){ womanProducts[item.key] = item; });
        var common = (man.equipment || []).filter(function(item){ return womanProducts[item.key]; });
        var productPool = common.length ? common : (woman.equipment || []).concat(man.equipment || []);
        if(productPool.length){
          var product = productPool[Math.floor(Math.random() * productPool.length)];
          var categoryLabels = {
            BrakeLever: 'Brake Lever',
            CHAIN: 'Chain',
            Disk: 'Brake Disc',
            DropperPost: 'Dropper Post',
            GRIP: 'Grip',
            RearShock: 'Rear Shock'
          };
          var categoryLabel = categoryLabels[product.category] || product.category;
          setMedia(equipmentCard, product.photo, '+');
          var equipmentDisclosure = equipmentCard.querySelector('.direct-ad-disclosure');
          equipmentDisclosure.textContent = '';
          equipmentDisclosure.appendChild(document.createTextNode(common.length ? 'Common equipment' : 'Random equipment'));
          equipmentDisclosure.appendChild(document.createTextNode(' · '));
          equipmentDisclosure.appendChild(document.createTextNode(categoryLabel));
          equipmentCard.querySelector('strong').textContent = [product.brand, product.model].filter(Boolean).join(' ');
          equipmentCard.querySelector('p').textContent = common.length ? 'Used by both selected riders.' : 'Used by one of the selected riders.';
          var equipmentLink = equipmentCard.querySelector('a');
          equipmentLink.href = product.href;
          equipmentLink.innerHTML = 'Explore category <span aria-hidden="true">→</span>';
        }
  });

})();
