(() => {
  'use strict';

  /* ---------- «Цена недели»: данные из promo/price-of-week.js ---------- */
  function initPromo() {
    const cities = window.PUSHOK_PROMO && window.PUSHOK_PROMO.cities;
    if (!cities) return;

    const tabs = Array.from(document.querySelectorAll('.promo-tab'));
    const ticket = document.getElementById('promo-ticket');
    if (!tabs.length || !ticket) return;

    const els = {
      date: document.getElementById('promo-date'),
      media: document.getElementById('promo-media'),
      excerpt: document.getElementById('promo-excerpt'),
      meta: document.getElementById('promo-meta'),
      post: document.getElementById('promo-post'),
      community: document.getElementById('promo-community'),
      communityLabel: document.getElementById('promo-community-label'),
    };

    const available = tabs.map((tab) => tab.dataset.city).filter((key) => Boolean(cities[key]));
    if (!available.length) return;

    let current = available.includes('yuryuzan') ? 'yuryuzan' : available[0];

    const renderMedia = (entry) => {
      els.media.replaceChildren();
      const images = Array.isArray(entry.images) ? entry.images : [];
      if (!images.length) {
        const empty = document.createElement('div');
        empty.className = 'ticket-empty';
        const paw = document.createElement('img');
        paw.src = 'assets/pushok-logo-blue.png';
        paw.alt = '';
        paw.width = 1198;
        paw.height = 710;
        const text = document.createElement('span');
        text.textContent = 'Фото акции — в посте во «ВКонтакте»';
        empty.append(paw, text);
        els.media.append(empty);
        return;
      }
      images.forEach((src, index) => {
        const img = document.createElement('img');
        img.className = 'ticket-photo';
        img.src = src;
        img.alt = `Фото ${index + 1} акции «Цена недели» — ${entry.name}`;
        img.loading = 'lazy';
        img.decoding = 'async';
        els.media.append(img);
      });
    };

    const render = (key, animate) => {
      const entry = cities[key];
      if (!entry) return;
      current = key;

      tabs.forEach((tab) => {
        const active = tab.dataset.city === key;
        tab.classList.toggle('is-active', active);
        tab.setAttribute('aria-selected', active ? 'true' : 'false');
        tab.tabIndex = active ? 0 : -1;
      });

      ticket.setAttribute('aria-labelledby', `promo-tab-${key}`);
      const count = Array.isArray(entry.images) ? entry.images.length : 0;
      const fallbackLayout = count >= 3 ? 'strip' : count === 1 ? 'single' : count === 0 ? 'none' : 'pair-portrait';
      ticket.dataset.layout = entry.layout || fallbackLayout;

      els.date.textContent = entry.dateLabel || '';
      els.excerpt.textContent = entry.excerpt || 'Выгодные предложения для ваших питомцев уже в магазине.';
      els.meta.textContent = entry.dateLabel ? `${entry.name} · ${entry.dateLabel}` : entry.name || '';

      if (entry.url) {
        els.post.href = entry.url;
        els.post.hidden = false;
      } else {
        els.post.hidden = true;
      }

      if (entry.community) {
        els.community.href = entry.community;
        els.communityLabel.textContent =
          entry.communityLabel || entry.community.replace(/^https?:\/\//, '').replace(/\/$/, '');
      }

      renderMedia(entry);

      if (animate) {
        ticket.classList.remove('is-swap');
        void ticket.offsetWidth;
        ticket.classList.add('is-swap');
      }
    };

    tabs.forEach((tab) => {
      const key = tab.dataset.city;
      if (!cities[key]) {
        tab.hidden = true;
        return;
      }

      tab.addEventListener('click', () => {
        if (key !== current) render(key, true);
      });

      tab.addEventListener('keydown', (event) => {
        if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return;
        event.preventDefault();
        const enabled = tabs.filter((item) => !item.hidden);
        const index = enabled.indexOf(tab);
        let nextIndex = index;
        if (event.key === 'ArrowLeft') nextIndex = (index - 1 + enabled.length) % enabled.length;
        if (event.key === 'ArrowRight') nextIndex = (index + 1) % enabled.length;
        if (event.key === 'Home') nextIndex = 0;
        if (event.key === 'End') nextIndex = enabled.length - 1;
        const next = enabled[nextIndex];
        next.focus();
        if (next.dataset.city !== current) render(next.dataset.city, true);
      });
    });

    render(current, false);
  }

  /* ---------- Чек-листы: полноэкранный просмотр вместо новой вкладки ---------- */
  function initGuides() {
    const modal = document.getElementById('guide-modal');
    const cards = Array.from(document.querySelectorAll('.guide-card[data-guide]'));
    if (!modal || !cards.length || typeof modal.showModal !== 'function') return;

    const guides = cards.map((card) => {
      const thumb = card.querySelector('img');
      return {
        id: card.dataset.guide,
        title: card.dataset.title || (card.querySelector('.guide-name') && card.querySelector('.guide-name').textContent.trim()) || 'Чек-лист',
        pdf: card.getAttribute('href') || `assets/checklists/${card.dataset.guide}.pdf`,
        image: `assets/checklists/${card.dataset.guide}-lg.webp`,
        alt: (thumb && thumb.alt) || 'Чек-лист для питомцев',
      };
    });

    const ui = {
      eyebrow: document.getElementById('guide-modal-eyebrow'),
      title: document.getElementById('guide-modal-title'),
      img: document.getElementById('guide-modal-img'),
      pdf: document.getElementById('guide-modal-pdf'),
    };
    if (!ui.title || !ui.img || !ui.pdf) return;

    let index = 0;

    const preload = (i) => {
      const item = guides[(i + guides.length) % guides.length];
      if (!item) return;
      const image = new Image();
      image.src = item.image;
    };

    const show = (nextIndex) => {
      index = (nextIndex + guides.length) % guides.length;
      const guide = guides[index];
      if (ui.eyebrow) ui.eyebrow.textContent = `Чек-лист для питомцев · ${index + 1} из ${guides.length}`;
      ui.title.textContent = guide.title;
      ui.img.src = guide.image;
      ui.img.alt = guide.alt;
      ui.pdf.href = guide.pdf;
      ui.pdf.setAttribute('download', `pushok-checklist-${guide.id}.pdf`);
      preload(index - 1);
      preload(index + 1);
    };

    const open = (i) => {
      show(i);
      document.documentElement.classList.add('modal-open');
      modal.showModal();
    };

    cards.forEach((card, i) => {
      card.addEventListener('click', (event) => {
        if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        open(i);
      });
    });

    modal.addEventListener('close', () => {
      document.documentElement.classList.remove('modal-open');
    });

    modal.querySelectorAll('[data-guide-close]').forEach((button) => {
      button.addEventListener('click', () => modal.close());
    });

    modal.querySelectorAll('[data-guide-step]').forEach((button) => {
      button.addEventListener('click', () => {
        const step = Number(button.dataset.guideStep) || 0;
        if (step) show(index + step);
      });
    });

    modal.addEventListener('keydown', (event) => {
      if (event.key === 'ArrowLeft') {
        event.preventDefault();
        show(index - 1);
      } else if (event.key === 'ArrowRight') {
        event.preventDefault();
        show(index + 1);
      } else if (event.key === 'Home') {
        event.preventDefault();
        show(0);
      } else if (event.key === 'End') {
        event.preventDefault();
        show(guides.length - 1);
      }
    });

    const stage = modal.querySelector('.guide-modal-stage');
    if (stage) {
      stage.addEventListener('click', (event) => {
        if (event.target === stage) modal.close();
      });
    }
  }

  initPromo();
  initGuides();
})();
