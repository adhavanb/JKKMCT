(() => {
  const html = document.documentElement;
  html.classList.add('js-ready');

  const syncButtons = (lang) => {
    document.querySelectorAll('[data-lang-btn]').forEach((btn) => {
      btn.setAttribute('aria-pressed', btn.getAttribute('data-lang-btn') === lang ? 'true' : 'false');
    });
  };

  // Strict single-language switching + cookie persistence + clean reload for full-site auto-translation
  const setLang = (lang, shouldReload = false) => {
    const clean = lang === 'ta' ? 'ta' : 'en';
    const current = html.getAttribute('data-lang') || 'en';
    html.setAttribute('data-lang', clean);
    html.setAttribute('lang', clean);
    try {
      localStorage.setItem('jkkmct_lang', clean);
      document.cookie = `jkkmct_lang=${clean}; path=/; max-age=31536000; SameSite=Lax`;
    } catch (_) {}
    syncButtons(clean);
    if (shouldReload && clean !== current) {
      try { sessionStorage.setItem('jkkmct_lang_switch', '1'); } catch (_) {}
      const url = new URL(window.location.href);
      url.searchParams.set('lang', clean);
      window.location.href = url.toString();
    }
  };

  try {
    const urlLang = new URLSearchParams(window.location.search).get('lang');
    const saved = localStorage.getItem('jkkmct_lang');
    if (urlLang === 'en' || urlLang === 'ta') {
      setLang(urlLang, false);
    } else if (saved === 'en' || saved === 'ta') {
      const serverLang = html.getAttribute('data-lang') || 'en';
      if (saved !== serverLang) {
        setLang(saved, true);
      } else {
        setLang(saved, false);
      }
    } else {
      syncButtons(html.getAttribute('data-lang') || 'en');
    }
  } catch (_) {}

  document.addEventListener('click', (e) => {
    const langBtn = e.target.closest('[data-lang-btn]');
    if (langBtn) {
      e.preventDefault();
      setLang(langBtn.getAttribute('data-lang-btn'), true);
      return;
    }

    // Programme finder two-pane preview
    const progBtn = e.target.closest('[data-prog-trigger]');
    if (progBtn) {
      const targetId = progBtn.getAttribute('data-prog-trigger');
      document.querySelectorAll('[data-prog-trigger]').forEach((b) => {
        b.setAttribute('aria-selected', b === progBtn ? 'true' : 'false');
      });
      document.querySelectorAll('[data-prog-panel]').forEach((panel) => {
        panel.hidden = panel.getAttribute('data-prog-panel') !== targetId;
      });
      return;
    }

    // Mobile drawer
    if (e.target.closest('[data-drawer-open]')) {
      const drawer = document.getElementById('mobile-drawer');
      if (drawer) drawer.hidden = false;
      return;
    }
    if (e.target.closest('[data-drawer-close]')) {
      const drawer = document.getElementById('mobile-drawer');
      if (drawer) drawer.hidden = true;
      return;
    }

    // Accessible desktop dropdown toggle on click/Enter/Space
    const dropBtn = e.target.closest('.nav-dropdown > button[aria-haspopup]');
    if (dropBtn) {
      const wrapper = dropBtn.closest('.nav-dropdown');
      const isExpanded = dropBtn.getAttribute('aria-expanded') === 'true';
      document.querySelectorAll('.nav-dropdown').forEach((d) => {
        if (d !== wrapper) {
          d.classList.remove('is-open');
          const b = d.querySelector('button[aria-haspopup]');
          if (b) b.setAttribute('aria-expanded', 'false');
        }
      });
      if (wrapper) {
        wrapper.classList.toggle('is-open', !isExpanded);
        dropBtn.setAttribute('aria-expanded', String(!isExpanded));
      }
      return;
    } else if (!e.target.closest('.nav-dropdown')) {
      document.querySelectorAll('.nav-dropdown.is-open').forEach((d) => {
        d.classList.remove('is-open');
        const b = d.querySelector('button[aria-haspopup]');
        if (b) b.setAttribute('aria-expanded', 'false');
      });
    }

    // Collapsible WhatsApp helper
    const waToggle = e.target.closest('#whatsapp-toggle');
    if (waToggle) {
      const card = document.getElementById('whatsapp-card');
      if (card) {
        const opening = card.classList.contains('hidden');
        card.classList.toggle('hidden', !opening);
        waToggle.setAttribute('aria-expanded', String(opening));
      }
      return;
    }
    if (e.target.closest('#whatsapp-card-close')) {
      const card = document.getElementById('whatsapp-card');
      const btn = document.getElementById('whatsapp-toggle');
      if (card) card.classList.add('hidden');
      if (btn) btn.setAttribute('aria-expanded', 'false');
      return;
    }

    // Search modal
    if (e.target.closest('[data-search-open]')) {
      const dlg = document.getElementById('search-palette');
      const input = document.getElementById('cmd-search-input');
      if (dlg && typeof dlg.showModal === 'function') {
        dlg.showModal();
        setTimeout(() => {
          if (input) { input.focus(); input.select(); }
        }, 50);
      }
      return;
    }
    if (e.target.closest('[data-search-close]')) {
      const dlg = document.getElementById('search-palette');
      if (dlg && typeof dlg.close === 'function') dlg.close();
      return;
    }
  });

  // Ctrl+K / Cmd+K shortcut for search palette
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
      e.preventDefault();
      const dlg = document.getElementById('search-palette');
      const input = document.getElementById('cmd-search-input');
      if (dlg && typeof dlg.showModal === 'function') {
        if (dlg.open) {
          dlg.close();
        } else {
          dlg.showModal();
          setTimeout(() => {
            if (input) { input.focus(); input.select(); }
          }, 50);
        }
      }
    }
    if (e.key === 'Escape') {
      const drawer = document.getElementById('mobile-drawer');
      if (drawer && !drawer.hidden) drawer.hidden = true;
      document.querySelectorAll('.nav-dropdown').forEach((d) => {
        d.classList.remove('is-open');
        const b = d.querySelector('button[aria-haspopup]');
        if (b) b.setAttribute('aria-expanded', 'false');
      });
      const waCard = document.getElementById('whatsapp-card');
      const waBtn = document.getElementById('whatsapp-toggle');
      if (waCard && !waCard.classList.contains('hidden')) {
        waCard.classList.add('hidden');
        if (waBtn) waBtn.setAttribute('aria-expanded', 'false');
      }
    }
  });

  // ==================== MASTER COMMAND PALETTE LIVE SEARCH ====================
  const searchDlg = document.getElementById('search-palette');
  const searchInput = document.getElementById('cmd-search-input');
  const searchLiveResults = document.getElementById('search-live-results');
  const searchDefaultPrompts = document.getElementById('search-default-prompts');
  let searchDebounceTimer = null;
  let activeResultIndex = -1;

  function highlightMatches(text, query) {
    if (!query || !text) return text || '';
    const cleanQ = query.trim().replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(`(${cleanQ})`, 'gi');
    return text.replace(regex, '<mark class="bg-gold/30 text-navy-900 font-bold px-0.5 rounded">$1</mark>');
  }

  function performLiveSearch(q) {
    const trimmed = (q || '').trim();
    if (!trimmed) {
      if (searchLiveResults) searchLiveResults.style.display = 'none';
      if (searchDefaultPrompts) searchDefaultPrompts.style.display = 'block';
      activeResultIndex = -1;
      return;
    }

    if (searchDefaultPrompts) searchDefaultPrompts.style.display = 'none';
    if (searchLiveResults) {
      searchLiveResults.style.display = 'block';
      searchLiveResults.innerHTML = `
        <div class="py-6 text-center text-ink-muted text-xs flex items-center justify-center gap-2">
          <svg class="animate-spin h-4 w-4 text-gold" fill="none" viewBox="0 0 24 24">
            <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
            <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path>
          </svg>
          Searching campus records...
        </div>
      `;
    }

    fetch(`/search/api/?q=${encodeURIComponent(trimmed)}`)
      .then(res => res.json())
      .then(data => {
        if (!searchLiveResults) return;
        const results = data.results || [];
        const count = data.total_count || 0;
        const suggestions = data.suggestions || [];

        if (results.length === 0) {
          let suggHtml = '';
          if (suggestions.length > 0) {
            suggHtml = `
              <div class="mt-4 pt-3 border-t border-gray-100 text-left">
                <p class="text-[11px] font-bold text-navy-900/70 uppercase mb-2">Did you mean or try searching:</p>
                <div class="flex flex-wrap gap-1.5">
                  ${suggestions.map(s => `<button type="button" data-quick-search="${s}" class="px-2.5 py-1 rounded-full bg-navy-50 hover:bg-gold/20 text-navy-800 text-xs font-semibold border border-navy-100 transition-colors">${s}</button>`).join('')}
                </div>
              </div>
            `;
          }
          searchLiveResults.innerHTML = `
            <div class="py-6 text-center text-ink-muted text-xs">
              <p class="font-bold text-sm text-navy-900 mb-1">No exact results found for "${trimmed}"</p>
              <p>Try searching for courses (CSE, AI, Mech), facilities (Hostel, Bus), or admissions.</p>
              ${suggHtml}
            </div>
          `;
          activeResultIndex = -1;
          return;
        }

        let html = `
          <div class="flex items-center justify-between pb-2 mb-2 text-xs font-semibold text-navy-900 border-b border-gray-100">
            <span>Found ${count} matching records</span>
            <a href="/search/?q=${encodeURIComponent(trimmed)}" class="text-gold hover:underline text-[11px] font-bold">View all ${count} results →</a>
          </div>
          <div class="space-y-1.5" id="search-result-items">
        `;

        results.forEach((item, idx) => {
          const highlightedTitle = highlightMatches(item.title, trimmed);
          html += `
            <a href="${item.url}" data-result-idx="${idx}" class="search-result-item group block p-2.5 rounded-[8px] hover:bg-gold/10 focus:bg-gold/15 border border-transparent hover:border-gold/30 transition-all text-left focus:outline-none">
              <div class="flex items-center justify-between gap-2 mb-1">
                <span class="font-bold text-xs sm:text-sm text-navy-900 group-hover:text-gold transition-colors">${highlightedTitle}</span>
                <span class="text-[10px] px-2 py-0.5 rounded-full font-mono font-bold bg-navy-100 text-navy-800 flex-shrink-0">${item.badge}</span>
              </div>
              <p class="text-[11px] sm:text-xs text-ink-muted line-clamp-1">${item.subtitle || item.description}</p>
            </a>
          `;
        });

        html += '</div>';
        searchLiveResults.innerHTML = html;
        activeResultIndex = -1;
      })
      .catch(() => {
        if (searchLiveResults) {
          searchLiveResults.innerHTML = '<div class="py-4 text-center text-xs text-ink-muted">Error querying search. Please try again.</div>';
        }
      });
  }

  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      clearTimeout(searchDebounceTimer);
      const val = e.target.value;
      searchDebounceTimer = setTimeout(() => {
        performLiveSearch(val);
      }, 100);
    });

    searchInput.addEventListener('keydown', (e) => {
      const items = searchDlg ? searchDlg.querySelectorAll('.search-result-item') : [];
      if (!items.length) return;

      if (e.key === 'ArrowDown') {
        e.preventDefault();
        activeResultIndex = (activeResultIndex + 1) % items.length;
        items[activeResultIndex].focus();
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        if (activeResultIndex > 0) {
          activeResultIndex--;
          items[activeResultIndex].focus();
        } else {
          activeResultIndex = -1;
          searchInput.focus();
        }
      }
    });
  }

  if (searchDlg) {
    searchDlg.addEventListener('keydown', (e) => {
      const items = searchDlg.querySelectorAll('.search-result-item');
      if (!items.length) return;

      if (document.activeElement && document.activeElement.classList.contains('search-result-item')) {
        let currentIdx = parseInt(document.activeElement.getAttribute('data-result-idx') || '0', 10);
        if (e.key === 'ArrowDown') {
          e.preventDefault();
          const nextIdx = (currentIdx + 1) % items.length;
          items[nextIdx].focus();
        } else if (e.key === 'ArrowUp') {
          e.preventDefault();
          if (currentIdx > 0) {
            items[currentIdx - 1].focus();
          } else {
            if (searchInput) searchInput.focus();
          }
        }
      }
    });

    searchDlg.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-quick-search]');
      if (btn && searchInput) {
        const query = btn.getAttribute('data-quick-search');
        searchInput.value = query;
        performLiveSearch(query);
        searchInput.focus();
      }
      if (e.target === searchDlg) {
        if (typeof searchDlg.close === 'function') searchDlg.close();
      }
    });
  }

  // ==================== SLIDE POPUP POSTER (AUTO + MANUAL SLIDER) ====================
  const posterModal = document.getElementById('slide-popup-poster');
  const posterCard = document.getElementById('slide-poster-card');
  const posterBackdrop = document.getElementById('slide-poster-backdrop');
  const closePosterBtn = document.getElementById('close-slide-poster');
  const dismissPosterLink = document.getElementById('dismiss-slide-poster-link');
  const prevPosterBtn = document.getElementById('poster-prev-btn');
  const nextPosterBtn = document.getElementById('poster-next-btn');
  const sliderBox = document.getElementById('poster-slider-container');
  let currentPosterSlide = 0;
  let posterAutoTimer = null;
  const POSTER_INTERVAL = 4500; // 4.5 seconds auto-slide

  function getPosterSlides() {
    return document.querySelectorAll('.poster-slide');
  }

  function getPosterDots() {
    return document.querySelectorAll('.poster-dot');
  }

  function goToPosterSlide(index) {
    const slides = getPosterSlides();
    const dots = getPosterDots();
    if (!slides.length) return;

    currentPosterSlide = (index + slides.length) % slides.length;

    slides.forEach((slide, idx) => {
      if (idx === currentPosterSlide) {
        slide.classList.remove('hidden');
        slide.classList.add('block');
      } else {
        slide.classList.remove('block');
        slide.classList.add('hidden');
      }
    });

    dots.forEach((dot, idx) => {
      if (idx === currentPosterSlide) {
        dot.classList.remove('bg-white/50', 'w-2');
        dot.classList.add('bg-gold', 'w-6');
      } else {
        dot.classList.remove('bg-gold', 'w-6');
        dot.classList.add('bg-white/50', 'w-2');
      }
    });
  }

  function startPosterAutoTimer() {
    stopPosterAutoTimer();
    const slides = getPosterSlides();
    if (slides.length > 1) {
      posterAutoTimer = setInterval(() => {
        goToPosterSlide(currentPosterSlide + 1);
      }, POSTER_INTERVAL);
    }
  }

  function stopPosterAutoTimer() {
    if (posterAutoTimer) {
      clearInterval(posterAutoTimer);
      posterAutoTimer = null;
    }
  }

  if (nextPosterBtn) {
    nextPosterBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      goToPosterSlide(currentPosterSlide + 1);
      startPosterAutoTimer();
    });
  }

  if (prevPosterBtn) {
    prevPosterBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      goToPosterSlide(currentPosterSlide - 1);
      startPosterAutoTimer();
    });
  }

  // Dot clicks
  document.addEventListener('click', (e) => {
    const dot = e.target.closest('.poster-dot');
    if (dot) {
      e.stopPropagation();
      const idx = parseInt(dot.getAttribute('data-dot-index') || '0', 10);
      goToPosterSlide(idx);
      startPosterAutoTimer();
    }
  });

  // Pause on hover
  if (sliderBox) {
    sliderBox.addEventListener('mouseenter', stopPosterAutoTimer);
    sliderBox.addEventListener('mouseleave', startPosterAutoTimer);
  }

  // Touch swipe support on mobile
  let touchX = 0;
  if (sliderBox) {
    sliderBox.addEventListener('touchstart', (e) => {
      touchX = e.changedTouches[0].screenX;
    }, { passive: true });

    sliderBox.addEventListener('touchend', (e) => {
      const diff = e.changedTouches[0].screenX - touchX;
      if (diff < -35) {
        goToPosterSlide(currentPosterSlide + 1);
        startPosterAutoTimer();
      } else if (diff > 35) {
        goToPosterSlide(currentPosterSlide - 1);
        startPosterAutoTimer();
      }
    }, { passive: true });
  }

  function canShowPoster() {
    return true;
  }

  function showSlidePoster(force = false) {
    if (!posterModal || !posterCard) return;
    if (!force && !canShowPoster()) return;

    goToPosterSlide(0);
    posterModal.hidden = false;
    posterModal.classList.remove('opacity-0', 'pointer-events-none');
    posterModal.classList.add('opacity-100');
    setTimeout(() => {
      posterCard.classList.remove('translate-y-8', 'scale-95');
      posterCard.classList.add('translate-y-0', 'scale-100');
    }, 60);
    startPosterAutoTimer();
  }

  function hideSlidePoster(neverAgain = false) {
    if (!posterModal || !posterCard) return;
    if (neverAgain) {
      try { localStorage.setItem('jkkmct_poster_hide_forever', '1'); } catch (_) {}
    }
    stopPosterAutoTimer();
    posterCard.classList.remove('translate-y-0', 'scale-100');
    posterCard.classList.add('translate-y-8', 'scale-95');
    posterModal.classList.remove('opacity-100');
    posterModal.classList.add('opacity-0', 'pointer-events-none');
    setTimeout(() => { posterModal.hidden = true; }, 280);
  }

  const dontShowPosterBtn = document.getElementById('poster-dont-show-again');
  if (dontShowPosterBtn) {
    dontShowPosterBtn.addEventListener('click', () => hideSlidePoster(true));
  }
  if (closePosterBtn) closePosterBtn.addEventListener('click', () => hideSlidePoster(false));
  if (dismissPosterLink) dismissPosterLink.addEventListener('click', () => hideSlidePoster(false));
  if (posterBackdrop) posterBackdrop.addEventListener('click', () => hideSlidePoster(false));
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && posterModal && !posterModal.classList.contains('pointer-events-none')) {
      hideSlidePoster(false);
    }
    // Keyboard arrow keys for poster navigation
    if (posterModal && !posterModal.classList.contains('pointer-events-none')) {
      if (e.key === 'ArrowRight') {
        goToPosterSlide(currentPosterSlide + 1);
        startPosterAutoTimer();
      } else if (e.key === 'ArrowLeft') {
        goToPosterSlide(currentPosterSlide - 1);
        startPosterAutoTimer();
      }
    }
  });

  // Intercept Home links: if already on '/', scroll to top smoothly without refreshing;
  // if navigating from another page to '/', mark internal nav so preloader & popup don't re-trigger.
  document.addEventListener('click', (e) => {
    const link = e.target.closest('a[href]');
    if (!link) return;
    if (link.target === '_blank' || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    try {
      const targetUrl = new URL(link.href, window.location.origin);
      if (targetUrl.origin !== window.location.origin) return;
      if (targetUrl.pathname === '/' && !targetUrl.search && !targetUrl.hash) {
        if (window.location.pathname === '/') {
          e.preventDefault();
          window.scrollTo({ top: 0, behavior: 'smooth' });
        } else {
          try { sessionStorage.setItem('jkkmct_nav_home', '1'); } catch (_) {}
        }
      }
    } catch (_) {}
  });

  // One-time editorial reveal
  const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  const markPreloaderDone = () => {
    if (window.__jkkmctPreloaderDone) return;
    window.__jkkmctPreloaderDone = true;
    document.dispatchEvent(new CustomEvent('jkkmct:preloader-done'));
  };

  const navEntry = (window.performance && performance.getEntriesByType)
    ? performance.getEntriesByType('navigation')[0]
    : null;
  const navType = navEntry ? navEntry.type : '';
  let fromHomeClick = false;
  let justSwitchedLang = false;
  let fromStandalonePreloader = false;
  try {
    fromHomeClick = sessionStorage.getItem('jkkmct_nav_home') === '1';
    sessionStorage.removeItem('jkkmct_nav_home');
    justSwitchedLang = sessionStorage.getItem('jkkmct_lang_switch') === '1';
    sessionStorage.removeItem('jkkmct_lang_switch');
    fromStandalonePreloader = sessionStorage.getItem('jkkmct_from_preloader') === '1';
    sessionStorage.removeItem('jkkmct_from_preloader');
  } catch (_) {}

  const skipIntroOnInternalNav = (navType !== 'reload') && (fromHomeClick || navType === 'back_forward');
  const shouldSkipPopup = skipIntroOnInternalNav || justSwitchedLang;

  // Silent video preloader overlay — plays on load/refresh, skips on Home click / back-forward / EN-TA switch
  const preloader = document.getElementById('site-preloader');
  if (preloader) {
    let dismissed = false;
    let fallbackTimer = null;
    const dismissPreloader = () => {
      if (dismissed) return;
      dismissed = true;
      if (fallbackTimer) clearTimeout(fallbackTimer);
      markPreloaderDone();
      preloader.classList.add('opacity-0');
      setTimeout(() => {
        preloader.hidden = true;
        preloader.remove();
        if (!shouldSkipPopup) {
          setTimeout(() => showSlidePoster(false), 300);
        }
      }, 280);
    };

    if (prefersReduced || justSwitchedLang || fromStandalonePreloader || skipIntroOnInternalNav) {
      preloader.remove();
      markPreloaderDone();
      if (!shouldSkipPopup) {
        setTimeout(() => showSlidePoster(false), 500);
      }
    } else {
      preloader.hidden = false;
      const vid = document.getElementById('home-preloader-video');
      const bar = document.getElementById('home-preloader-bar');
      preloader.addEventListener('click', (e) => {
        if (e.target.closest('[data-preloader-skip]')) dismissPreloader();
      });
      if (vid) {
        vid.muted = true;
        try { vid.currentTime = 0; } catch (_) {}
        vid.addEventListener('timeupdate', () => {
          if (bar && vid.duration && isFinite(vid.duration)) {
            const pct = Math.min(100, Math.round((vid.currentTime / vid.duration) * 100));
            bar.style.width = pct + '%';
          }
        });
        vid.addEventListener('loadedmetadata', () => {
          if (vid.duration && isFinite(vid.duration)) {
            if (fallbackTimer) clearTimeout(fallbackTimer);
            fallbackTimer = setTimeout(dismissPreloader, Math.ceil(vid.duration * 1000) + 800);
          }
        });
        vid.addEventListener('ended', () => {
          if (bar) bar.style.width = '100%';
          setTimeout(dismissPreloader, 200);
        });
        vid.addEventListener('error', dismissPreloader);
        vid.play().catch(dismissPreloader);
      }
      fallbackTimer = setTimeout(dismissPreloader, 9000);
    }
  } else if (posterModal && !shouldSkipPopup) {
    markPreloaderDone();
    setTimeout(() => showSlidePoster(false), 600);
  } else {
    markPreloaderDone();
  }

  // Back-to-top visibility + dismissible DPDP cookie notice
  const backToTop = document.getElementById('back-to-top-btn');
  if (backToTop) {
    const syncTopBtn = () => {
      if (window.scrollY > 360) {
        backToTop.classList.remove('hidden');
        backToTop.classList.add('inline-flex');
      } else {
        backToTop.classList.add('hidden');
        backToTop.classList.remove('inline-flex');
      }
    };
    window.addEventListener('scroll', syncTopBtn, { passive: true });
    syncTopBtn();
  }

  const cookieNotice = document.getElementById('cookie-notice');
  const cookieAccept = document.getElementById('cookie-accept-btn');
  if (cookieNotice && cookieAccept) {
    try {
      if (localStorage.getItem('jkkmct_cookie_ok') !== '1') {
        cookieNotice.classList.remove('hidden');
      }
      cookieAccept.addEventListener('click', () => {
        try { localStorage.setItem('jkkmct_cookie_ok', '1'); } catch (_) {}
        cookieNotice.classList.add('hidden');
      });
    } catch (_) {}
  }
  const reveals = document.querySelectorAll('.reveal-once');
  if (prefersReduced || !('IntersectionObserver' in window)) {
    reveals.forEach((el) => el.setAttribute('data-revealed', 'true'));
  } else {
    const io = new IntersectionObserver((entries, observer) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.setAttribute('data-revealed', 'true');
          observer.unobserve(entry.target);
        }
      });
    }, { threshold: 0.12 });
    reveals.forEach((el) => {
      el.setAttribute('data-revealed', 'false');
      io.observe(el);
    });
  }
  // Lightweight 3D perspective tilt for cards with [data-tilt-3d]
  if (!prefersReduced) {
    document.querySelectorAll('[data-tilt-3d]').forEach((card) => {
      card.style.transition = 'transform 220ms cubic-bezier(0.16, 1, 0.3, 1), box-shadow 220ms ease';
      card.addEventListener('pointermove', (e) => {
        const rect = card.getBoundingClientRect();
        const x = (e.clientX - rect.left) / rect.width - 0.5;
        const y = (e.clientY - rect.top) / rect.height - 0.5;
        card.style.transform = `perspective(900px) rotateX(${(-y * 6).toFixed(2)}deg) rotateY(${(x * 7).toFixed(2)}deg) translateY(-3px)`;
      });
      card.addEventListener('pointerleave', () => {
        card.style.transform = '';
      });
    });

    // GSAP ScrollTrigger staggered card reveals & counters
    window.addEventListener('DOMContentLoaded', () => {
      if (!window.gsap || !window.ScrollTrigger) return;
      window.gsap.registerPlugin(window.ScrollTrigger);

      document.querySelectorAll('[data-gsap-stagger]').forEach((group) => {
        const items = group.querySelectorAll('[data-gsap-card]');
        if (!items.length) return;
        window.gsap.from(items, {
          opacity: 0,
          y: 22,
          scale: 0.97,
          duration: 0.55,
          stagger: 0.06,
          ease: 'power2.out',
          clearProps: 'transform,opacity',
          scrollTrigger: {
            trigger: group,
            start: 'top 86%',
            once: true,
          },
        });
      });

      document.querySelectorAll('[data-gsap-counter]').forEach((el) => {
        const target = parseInt(el.getAttribute('data-gsap-counter') || '0', 10);
        if (!target) return;
        const obj = { val: 0 };
        window.gsap.to(obj, {
          val: target,
          duration: 1.2,
          ease: 'power2.out',
          scrollTrigger: {
            trigger: el,
            start: 'top 88%',
            once: true,
          },
          onUpdate: () => {
            el.textContent = Math.round(obj.val).toLocaleString();
          },
        });
      });
    });
  }
})();

/* About & Governance interactive filters and roadmap */
(() => {
  const activeLanguage = document.documentElement.getAttribute('data-lang') === 'ta' ? 'ta' : 'en';
  document.querySelectorAll('[data-placeholder-en]').forEach((input) => {
    const placeholder = input.getAttribute('data-placeholder-' + activeLanguage);
    if (placeholder) input.setAttribute('placeholder', placeholder);
  });

  const setFilterChip = (chip, on) => {
    chip.classList.toggle('bg-navy-900', on);
    chip.classList.toggle('text-white', on);
    chip.classList.toggle('border', !on);
    chip.classList.toggle('border-[var(--rule-light)]', !on);
    chip.classList.toggle('bg-white', !on);
    chip.classList.toggle('text-navy-900', !on);
    chip.classList.toggle('hover:border-gold', !on);
    chip.setAttribute('aria-pressed', on ? 'true' : 'false');
  };

  const committeeSearch = document.querySelector('[data-committee-search]');
  const committeeCards = Array.from(document.querySelectorAll('[data-committee-card]'));
  if (committeeSearch && committeeCards.length) {
    const committeeChips = Array.from(document.querySelectorAll('[data-committee-filter]'));
    const committeeCount = document.getElementById('committee-count');
    const committeeEmpty = document.querySelector('[data-committee-empty]');
    let activeFilter = 'all';

    const applyCommitteeFilter = () => {
      const query = committeeSearch.value.trim().toLowerCase();
      let visible = 0;

      committeeCards.forEach((card) => {
        const hasMembers = card.getAttribute('data-has-members') === '1';
        const filterMatch = activeFilter === 'all'
          || (activeFilter === 'members' && hasMembers)
          || (activeFilter === 'charter' && !hasMembers);
        const textMatch = !query || card.textContent.toLowerCase().includes(query);
        const show = filterMatch && textMatch;
        card.classList.toggle('hidden', !show);
        if (show) visible += 1;
      });

      if (committeeCount) committeeCount.textContent = String(visible);
      if (committeeEmpty) committeeEmpty.classList.toggle('hidden', visible !== 0);
    };

    committeeChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        activeFilter = chip.getAttribute('data-committee-filter') || 'all';
        committeeChips.forEach((item) => setFilterChip(item, item === chip));
        applyCommitteeFilter();
      });
    });
    committeeSearch.addEventListener('input', applyCommitteeFilter);
    applyCommitteeFilter();
  }

  const docSearch = document.querySelector('[data-doc-search]');
  const docSections = Array.from(document.querySelectorAll('[data-doc-section]'));
  const docItems = Array.from(document.querySelectorAll('[data-doc-item]'));
  if (docSearch && docSections.length && docItems.length) {
    const docChips = Array.from(document.querySelectorAll('[data-doc-filter]'));
    const docCount = document.getElementById('doc-count');
    const docEmpty = document.querySelector('[data-documents-empty]');
    let activeFilter = 'all';

    const applyDocumentFilter = () => {
      const query = docSearch.value.trim().toLowerCase();
      let visible = 0;

      docItems.forEach((item) => {
        const section = item.closest('[data-doc-section]');
        const sectionKey = section ? section.getAttribute('data-doc-section') : '';
        const categoryMatch = activeFilter === 'all' || sectionKey === activeFilter;
        const textMatch = !query || item.textContent.toLowerCase().includes(query);
        const show = categoryMatch && textMatch;
        item.classList.toggle('hidden', !show);
        if (show) visible += 1;
      });

      docSections.forEach((section) => {
        const sectionItems = Array.from(section.querySelectorAll('[data-doc-item]'));
        const anyVisible = sectionItems.some((item) => !item.classList.contains('hidden'));
        section.classList.toggle('hidden', !anyVisible);
      });

      if (docCount) docCount.textContent = String(visible);
      if (docEmpty) docEmpty.classList.toggle('hidden', visible !== 0);
    };

    docChips.forEach((chip) => {
      chip.addEventListener('click', () => {
        activeFilter = chip.getAttribute('data-doc-filter') || 'all';
        docChips.forEach((item) => setFilterChip(item, item === chip));
        applyDocumentFilter();
      });
    });
    docSearch.addEventListener('input', applyDocumentFilter);
    applyDocumentFilter();
  }

  const roadmap = document.querySelector('[data-roadmap]');
  if (roadmap && window.gsap && window.ScrollTrigger) {
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduceMotion) {
      window.gsap.registerPlugin(window.ScrollTrigger);
      roadmap.style.setProperty('--roadmap-progress', '0');
      window.gsap.to(roadmap, {
        '--roadmap-progress': 1,
        ease: 'none',
        scrollTrigger: {
          trigger: roadmap,
          start: 'top 72%',
          end: 'bottom 62%',
          scrub: 0.8,
        },
      });
    }
  }
})();

document.addEventListener('DOMContentLoaded', () => {
  document.querySelectorAll('.structured-text').forEach((el) => {
    const raw = (el.textContent || '').trim();
    if (!raw) return;
    const lines = raw.split('\n').map((l) => l.trim()).filter(Boolean);
    if (!lines.length) return;

    let html = '';
    let bullets = [];
    const flushBullets = () => {
      if (!bullets.length) return;
      html += '<ul class="space-y-2 my-3">' + bullets.map((b) => `
        <li class="flex items-start gap-2.5 p-2.5 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0]">
          <span class="w-2 h-2 rounded-full bg-[#F59E0B] mt-2 shrink-0"></span>
          <span class="text-sm text-[#1E293B] leading-relaxed">${b}</span>
        </li>
      `).join('') + '</ul>';
      bullets = [];
    };

    lines.forEach((line) => {
      const bulletMatch = line.match(/^(?:=>|•|\*|-)\s*(.+)$/);
      if (bulletMatch) {
        bullets.push(bulletMatch[1].trim());
        return;
      }
      flushBullets();
      const isHeading = /:-$|:$/.test(line) || (line.length > 4 && line.length <= 70 && line === line.toUpperCase() && /[A-Z]/.test(line));
      if (isHeading) {
        html += `<h4 class="mt-5 mb-2 border-l-4 border-[#F59E0B] pl-3 font-display font-bold text-sm sm:text-base text-[#1F2A44]">${line.replace(/:-$/, ':')}</h4>`;
      } else {
        html += `<p class="text-sm text-[#1E293B] leading-relaxed mb-2">${line}</p>`;
      }
    });
    flushBullets();
    el.innerHTML = html;
  });
});

document.addEventListener('DOMContentLoaded', () => {
  const board = document.getElementById('campus-nav-board');
  const overlay = document.getElementById('fullpage-menu-overlay');
  const trigger = document.getElementById('side-menu-trigger');
  if (!board || !overlay) return;

  const isReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const isTouch = window.matchMedia('(pointer: coarse)').matches;

  if (!isReduced && !isTouch) {
    let dragging = false;
    let startX = 0, startY = 0;
    let rotX = 20, rotZ = -5;
    const applyBoardTransform = () => {
      if (window.innerWidth < 768) {
        board.style.transform = '';
      } else {
        board.style.transform = `rotateX(${rotX}deg) rotateZ(${rotZ}deg) scale(0.98)`;
      }
    };
    board.addEventListener('pointerdown', (e) => {
      if (e.target.closest('a, button')) return;
      dragging = true;
      startX = e.clientX;
      startY = e.clientY;
      board.style.transition = 'none';
    });
    window.addEventListener('pointermove', (e) => {
      if (!dragging) return;
      const dx = e.clientX - startX;
      const dy = e.clientY - startY;
      startX = e.clientX;
      startY = e.clientY;
      rotZ = Math.max(-25, Math.min(25, rotZ + dx * 0.15));
      rotX = Math.max(0, Math.min(35, rotX - dy * 0.15));
      applyBoardTransform();
    });
    window.addEventListener('pointerup', () => {
      if (!dragging) return;
      dragging = false;
      board.style.transition = '';
    });
    board.addEventListener('dblclick', () => {
      rotX = 20;
      rotZ = -5;
      applyBoardTransform();
    });
  }

  if (trigger && !isReduced) {
    trigger.addEventListener('click', () => {
      const cards = board.querySelectorAll('.campus-nav-card');
      cards.forEach((card, i) => {
        card.style.opacity = '0';
        card.style.transform = 'translateY(16px)';
        setTimeout(() => {
          card.style.opacity = '';
          card.style.transform = '';
        }, 120 + i * 45);
      });
    });
  }
});
