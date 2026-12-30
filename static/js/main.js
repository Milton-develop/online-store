(function () {
  'use strict';

  const CART_KEY = 'amara_request_cart_v1';
  const MAX_QTY = 20;

  const SVG_CHECK = '<svg class="icon icon-sm toast__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7.5"/></svg>';
  const SVG_ALERT = '<svg class="icon icon-sm toast__icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v4.5M12 16h.01"/></svg>';
  const SVG_TRASH = '<svg class="icon icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16M9 7V4.5h6V7m-8.5 0 .8 12.5h9.4L17.5 7M10 11v5m4-5v5"/></svg>';

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function formatGhs(value) {
    const num = Number(value) || 0;
    const isWhole = Math.abs(num - Math.round(num)) < 0.005;
    const formatted = isWhole
      ? num.toLocaleString('en-US', { maximumFractionDigits: 0 })
      : num.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return 'GH₵ ' + formatted;
  }

  function clampQty(val) {
    const n = parseInt(val, 10);
    if (isNaN(n)) return 1;
    return Math.max(1, Math.min(MAX_QTY, n));
  }

  /* ------------------------------------------------------------------------
     Toasts & Modals (exposed via window.AmaraUI for admin.js)
     ------------------------------------------------------------------------ */
  function toast(message, type) {
    const region = document.getElementById('toast-region');
    if (!region) return;
    const t = el('div', 'toast toast--' + (type === 'error' ? 'error' : 'success'));
    t.setAttribute('role', type === 'error' ? 'alert' : 'status');
    t.innerHTML = type === 'error' ? SVG_ALERT : SVG_CHECK;
    t.appendChild(el('span', null, message));
    region.appendChild(t);
    setTimeout(() => {
      t.classList.add('is-leaving');
      setTimeout(() => t.remove(), 240);
    }, 3800);
  }

  let lastModalTrigger = null;

  function lockBodyScroll() {
    document.body.classList.add('no-scroll');
  }

  function maybeUnlockBodyScroll() {
    const anyModal = Array.from(document.querySelectorAll('.modal')).some((m) => !m.hidden);
    const anyDrawer = !!document.querySelector('.drawer.is-open');
    const adminSidebarOpen = document.querySelector('.admin-sidebar.is-open');
    if (!anyModal && !anyDrawer && !adminSidebarOpen) {
      document.body.classList.remove('no-scroll');
    }
  }

  function openModal(modalEl) {
    if (!modalEl || !modalEl.hidden) return;
    lastModalTrigger = document.activeElement;
    modalEl.hidden = false;
    modalEl.setAttribute('aria-hidden', 'false');
    lockBodyScroll();
    const panel = modalEl.querySelector('.modal__panel') || modalEl;
    setTimeout(() => panel.focus(), 20);
  }

  function closeModal(modalEl) {
    if (!modalEl || modalEl.hidden) return;
    modalEl.hidden = true;
    modalEl.setAttribute('aria-hidden', 'true');
    maybeUnlockBodyScroll();
    if (lastModalTrigger && document.contains(lastModalTrigger)) {
      try { lastModalTrigger.focus({ preventScroll: true }); } catch (_e) { /* ignore */ }
    }
  }

  window.AmaraUI = {
    toast,
    formatGhs,
    openModal,
    closeModal,
    lockBodyScroll,
    maybeUnlockBodyScroll,
  };

  document.addEventListener('click', (e) => {
    const closer = e.target.closest('[data-close-modal]');
    if (closer) {
      const modal = closer.closest('.modal');
      if (modal) closeModal(modal);
      return;
    }

    const sizeGuideBtn = e.target.closest('[data-open-size-guide]');
    if (sizeGuideBtn) {
      const modal = document.getElementById('size-guide-modal');
      if (modal) openModal(modal);
    }
  });

  /* ------------------------------------------------------------------------
     Drawers (mobile nav & request cart)
     ------------------------------------------------------------------------ */
  const pageOverlay = document.getElementById('page-overlay');
  const mobileMenuBtn = document.getElementById('mobile-menu-btn');
  const cartOpenBtn = document.getElementById('cart-open-btn');
  const mobileDrawer = document.getElementById('mobile-nav-drawer');
  const cartDrawer = document.getElementById('cart-drawer');
  let lastDrawerTrigger = null;

  function openDrawer(drawer) {
    if (!drawer || !pageOverlay) return;
    document.querySelectorAll('.drawer.is-open').forEach((d) => {
      if (d !== drawer) {
        d.classList.remove('is-open');
        d.setAttribute('aria-hidden', 'true');
      }
    });
    lastDrawerTrigger = document.activeElement;
    pageOverlay.hidden = false;
    requestAnimationFrame(() => pageOverlay.classList.add('is-visible'));
    drawer.classList.add('is-open');
    drawer.setAttribute('aria-hidden', 'false');
    lockBodyScroll();
    if (drawer === mobileDrawer && mobileMenuBtn) mobileMenuBtn.setAttribute('aria-expanded', 'true');
    if (drawer === cartDrawer && cartOpenBtn) cartOpenBtn.setAttribute('aria-expanded', 'true');
    const closeBtn = drawer.querySelector('[data-close-drawers]');
    if (closeBtn) setTimeout(() => closeBtn.focus({ preventScroll: true }), 60);
  }

  function closeDrawers(restoreFocus) {
    let wasOpen = false;
    document.querySelectorAll('.drawer.is-open').forEach((d) => {
      wasOpen = true;
      d.classList.remove('is-open');
      d.setAttribute('aria-hidden', 'true');
    });
    if (mobileMenuBtn) mobileMenuBtn.setAttribute('aria-expanded', 'false');
    if (cartOpenBtn) cartOpenBtn.setAttribute('aria-expanded', 'false');
    if (pageOverlay) {
      pageOverlay.classList.remove('is-visible');
      setTimeout(() => {
        if (!document.querySelector('.drawer.is-open')) pageOverlay.hidden = true;
      }, 280);
    }
    maybeUnlockBodyScroll();
    if (wasOpen && restoreFocus !== false && lastDrawerTrigger && document.contains(lastDrawerTrigger)) {
      try { lastDrawerTrigger.focus({ preventScroll: true }); } catch (_e) { /* ignore */ }
    }
  }

  if (mobileMenuBtn && mobileDrawer) {
    mobileMenuBtn.addEventListener('click', () => openDrawer(mobileDrawer));
  }
  if (cartOpenBtn && cartDrawer) {
    cartOpenBtn.addEventListener('click', () => openDrawer(cartDrawer));
  }
  if (pageOverlay) {
    pageOverlay.addEventListener('click', () => closeDrawers());
  }
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-close-drawers]')) closeDrawers();
    const mobileLink = e.target.closest('#mobile-nav-drawer a');
    if (mobileLink) closeDrawers(false);
  });

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
      const openModals = Array.from(document.querySelectorAll('.modal')).filter((m) => !m.hidden);
      if (openModals.length) {
        closeModal(openModals[openModals.length - 1]);
      } else {
        closeDrawers();
      }
    } else if (e.key === 'Tab') {
      const openModals = Array.from(document.querySelectorAll('.modal')).filter((m) => !m.hidden);
      const activeContainer = openModals.length
        ? openModals[openModals.length - 1]
        : document.querySelector('.drawer.is-open');
      if (!activeContainer) return;
      const focusables = Array.from(
        activeContainer.querySelectorAll('a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])')
      ).filter((n) => n.offsetParent !== null);
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  });

  /* ------------------------------------------------------------------------
     Flash messages & Copy buttons
     ------------------------------------------------------------------------ */
  document.addEventListener('click', (e) => {
    const closeBtn = e.target.closest('[data-flash-close]');
    if (closeBtn) {
      const flash = closeBtn.closest('.flash');
      if (flash) flash.remove();
    }
  });

  document.querySelectorAll('.flash--success').forEach((flash) => {
    setTimeout(() => {
      if (document.contains(flash)) flash.remove();
    }, 8000);
  });

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (_err) {
      /* fall through to legacy copy */
    }
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      const ok = document.execCommand('copy');
      ta.remove();
      return ok;
    } catch (_e) {
      return false;
    }
  }

  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-copy], [data-copy-text]');
    if (!btn) return;
    const text = btn.hasAttribute('data-copy') ? btn.getAttribute('data-copy') : btn.getAttribute('data-copy-text');
    if (!text) return;
    const ok = await copyText(text);
    const labelSpan = btn.querySelector('span');
    if (ok) {
      if (labelSpan) {
        if (!btn.dataset.origLabel) btn.dataset.origLabel = labelSpan.textContent;
        labelSpan.textContent = 'Copied!';
        clearTimeout(btn._copyTimer);
        btn._copyTimer = setTimeout(() => {
          labelSpan.textContent = btn.dataset.origLabel;
        }, 1800);
      } else {
        toast('Copied to clipboard.');
      }
    } else {
      toast('Could not copy automatically. Please select and copy manually.', 'error');
    }
  });

  /* ------------------------------------------------------------------------
     localStorage Request Cart
     ------------------------------------------------------------------------ */
  function itemKey(it) {
    return [String(it.product_id), it.size || '', it.colour || ''].join('|');
  }

  function sanitiseItem(raw) {
    if (!raw || typeof raw !== 'object') return null;
    const pid = parseInt(raw.product_id, 10);
    if (!pid || pid <= 0) return null;
    const price = Number(raw.price);
    return {
      product_id: pid,
      name: String(raw.name || 'Product'),
      price: Number.isFinite(price) && price >= 0 ? price : 0,
      image: typeof raw.image === 'string' ? raw.image : '',
      url: typeof raw.url === 'string' ? raw.url : '/product/' + pid,
      size: typeof raw.size === 'string' ? raw.size : '',
      colour: typeof raw.colour === 'string' ? raw.colour : '',
      quantity: clampQty(raw.quantity || 1),
    };
  }

  function getCart() {
    try {
      const raw = localStorage.getItem(CART_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      if (!Array.isArray(parsed)) return [];
      return parsed.map(sanitiseItem).filter(Boolean);
    } catch (_e) {
      return [];
    }
  }

  function saveCart(items) {
    try {
      localStorage.setItem(CART_KEY, JSON.stringify(items));
    } catch (_e) {
      toast('Could not save your request list in this browser.', 'error');
    }
    refreshCartUI();
  }

  if (document.body.dataset.page === 'order-success' && document.getElementById('order-ref-code')) {
    try { localStorage.removeItem(CART_KEY); } catch (_e) { /* ignore */ }
  }

  function addToCart(product, size, colour, quantity) {
    const items = getCart();
    const candidate = sanitiseItem({
      product_id: product.id,
      name: product.name,
      price: product.price,
      image: product.image,
      url: product.url,
      size: size || '',
      colour: colour || '',
      quantity: clampQty(quantity || 1),
    });
    if (!candidate) return;
    const key = itemKey(candidate);
    const existing = items.find((it) => itemKey(it) === key);
    if (existing) {
      existing.quantity = Math.min(MAX_QTY, existing.quantity + candidate.quantity);
    } else {
      items.push(candidate);
    }
    saveCart(items);
  }

  function changeCartQty(key, delta) {
    const items = getCart();
    const target = items.find((it) => itemKey(it) === key);
    if (!target) return;
    const next = target.quantity + delta;
    if (next < 1) {
      removeCartItem(key);
      return;
    }
    target.quantity = Math.min(MAX_QTY, next);
    saveCart(items);
  }

  function setCartQty(key, value) {
    const items = getCart();
    const target = items.find((it) => itemKey(it) === key);
    if (!target) return;
    target.quantity = clampQty(value);
    saveCart(items);
  }

  function removeCartItem(key) {
    const items = getCart().filter((it) => itemKey(it) !== key);
    saveCart(items);
  }

  function clearCart() {
    saveCart([]);
  }

  function cartSubtotal(items) {
    return items.reduce((sum, it) => sum + it.price * it.quantity, 0);
  }

  function buildCartItemNode(it, isPage) {
    const key = itemKey(it);
    const li = el('li', 'cart-item' + (isPage ? ' cart-item--page' : ''));
    const img = document.createElement('img');
    img.className = 'cart-item__img';
    img.src = it.image || '/static/images/placeholder.svg';
    img.alt = it.name;
    img.width = isPage ? 92 : 74;
    img.height = isPage ? 115 : 92;
    li.appendChild(img);

    const info = el('div', 'cart-item__info');
    const nameLink = el('a', 'cart-item__name', it.name);
    nameLink.href = it.url || '/product/' + it.product_id;
    info.appendChild(nameLink);

    const variants = [];
    if (it.size) variants.push('Size: ' + it.size);
    if (it.colour) variants.push('Colour: ' + it.colour);
    info.appendChild(el('span', 'cart-item__variants', variants.length ? variants.join('  ·  ') : 'Standard'));

    const controls = el('div', 'cart-item__controls');
    const stepper = el('div', 'qty-stepper qty-stepper--sm');
    const minus = el('button');
    minus.type = 'button';
    minus.setAttribute('data-cart-minus', '');
    minus.dataset.key = key;
    minus.setAttribute('aria-label', 'Decrease quantity of ' + it.name);
    minus.innerHTML = '<svg class="icon icon-xs" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M5 12h14"/></svg>';

    const input = document.createElement('input');
    input.type = 'number';
    input.min = '1';
    input.max = String(MAX_QTY);
    input.value = String(it.quantity);
    input.className = 'cart-qty-input';
    input.setAttribute('data-cart-qty-input', '');
    input.dataset.key = key;
    input.setAttribute('aria-label', 'Quantity for ' + it.name);

    const plus = el('button');
    plus.type = 'button';
    plus.setAttribute('data-cart-plus', '');
    plus.dataset.key = key;
    plus.setAttribute('aria-label', 'Increase quantity of ' + it.name);
    plus.innerHTML = '<svg class="icon icon-xs" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>';

    stepper.appendChild(minus);
    stepper.appendChild(input);
    stepper.appendChild(plus);
    controls.appendChild(stepper);

    const unitPrice = el('span', 'cart-item__unit-price', formatGhs(it.price) + ' each');
    controls.appendChild(unitPrice);
    info.appendChild(controls);
    li.appendChild(info);

    const right = el('div', 'cart-item__right');
    right.appendChild(el('span', 'cart-item__line-total', formatGhs(it.price * it.quantity)));
    const removeBtn = el('button', 'cart-item__remove');
    removeBtn.type = 'button';
    removeBtn.setAttribute('data-cart-remove', '');
    removeBtn.dataset.key = key;
    removeBtn.setAttribute('aria-label', 'Remove ' + it.name + ' from request list');
    removeBtn.innerHTML = SVG_TRASH;
    right.appendChild(removeBtn);
    li.appendChild(right);

    return li;
  }

  function buildEmptyCartBlock(isDrawer) {
    const wrap = el('div', 'drawer-empty' + (isDrawer ? '' : ' cart-page-empty'));
    wrap.innerHTML = '<div class="drawer-empty__icon"><svg class="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5.5 8.5h13l-1 11.5h-11l-1-11.5Z"/><path d="M9 8.5V6a3 3 0 0 1 6 0v2.5"/></svg></div>';
    wrap.appendChild(el('h2', 'drawer-empty__title', 'Your request list is empty'));
    wrap.appendChild(el('p', 'drawer-empty__text', 'Browse our curated pieces and add the ones you love. No payment is taken online.'));
    const cta = el('a', 'btn btn-primary', 'Browse the shop');
    cta.href = '/shop';
    if (isDrawer) {
      wrap.appendChild(cta);
    } else {
      const actions = el('div', 'empty-state__actions');
      actions.style.marginTop = '20px';
      actions.appendChild(cta);
      const customLink = el('a', 'btn btn-outline');
      customLink.href = '/custom-request';
      customLink.textContent = 'Request a custom item';
      actions.appendChild(customLink);
      wrap.appendChild(actions);
    }
    return wrap;
  }

  function updateHeaderCounts(items) {
    const count = items.reduce((sum, it) => sum + it.quantity, 0);
    document.querySelectorAll('[data-cart-count]').forEach((badge) => {
      badge.textContent = String(count);
      badge.classList.toggle('has-items', count > 0);
      badge.setAttribute('aria-label', count + ' items in request list');
    });
    document.querySelectorAll('[data-cart-count-label]').forEach((label) => {
      label.textContent = count + (count === 1 ? ' item' : ' items') + ' selected';
    });
  }

  function renderCartDrawer(items) {
    const body = document.getElementById('cart-drawer-items');
    const footer = document.getElementById('cart-drawer-footer');
    if (!body || !footer) return;
    body.replaceChildren();
    footer.replaceChildren();

    if (!items.length) {
      body.appendChild(buildEmptyCartBlock(true));
      return;
    }

    const ul = el('ul', 'cart-item-list');
    items.forEach((it) => ul.appendChild(buildCartItemNode(it, false)));
    body.appendChild(ul);

    const subtotalRow = el('div', 'cart-drawer-subtotal');
    subtotalRow.appendChild(el('span', null, 'Estimated items total'));
    subtotalRow.appendChild(el('strong', null, formatGhs(cartSubtotal(items))));
    footer.appendChild(subtotalRow);
    footer.appendChild(el('p', 'cart-drawer-note', 'Delivery fee is confirmed on WhatsApp. No payment taken online.'));

    const checkoutLink = el('a', 'btn btn-primary btn-block', 'Continue to order request');
    checkoutLink.href = '/checkout';
    footer.appendChild(checkoutLink);

    const viewLink = el('a', 'btn btn-outline btn-block mt-sm', 'View full request list');
    viewLink.href = '/request-cart';
    footer.appendChild(viewLink);
  }

  function renderCartPage(items) {
    const listContainer = document.getElementById('cart-page-items');
    const summaryContainer = document.getElementById('cart-page-summary');
    const clearBtn = document.getElementById('clear-cart-btn');
    if (!listContainer || !summaryContainer) return;

    if (clearBtn) clearBtn.hidden = items.length === 0;
    listContainer.replaceChildren();
    summaryContainer.replaceChildren();

    if (!items.length) {
      listContainer.appendChild(buildEmptyCartBlock(false));
      const head = el('div', 'summary-card__head');
      head.appendChild(el('h2', null, 'Summary'));
      summaryContainer.appendChild(head);
      summaryContainer.appendChild(el('p', 'muted-sm', 'Your items and estimated totals will appear here once you add something from the shop.'));
      return;
    }

    const card = el('div', 'summary-card cart-page-list-card');
    const head = el('div', 'summary-card__head');
    head.appendChild(el('h2', null, 'Selected pieces (' + items.reduce((s, i) => s + i.quantity, 0) + ')'));
    card.appendChild(head);
    const ul = el('ul', 'cart-item-list');
    items.forEach((it) => ul.appendChild(buildCartItemNode(it, true)));
    card.appendChild(ul);
    listContainer.appendChild(card);

    const sumHead = el('div', 'summary-card__head');
    sumHead.appendChild(el('h2', null, 'Request summary'));
    summaryContainer.appendChild(sumHead);

    const totals = el('dl', 'summary-totals');
    const row1 = el('div');
    row1.appendChild(el('dt', null, 'Estimated items total'));
    row1.appendChild(el('dd', null, formatGhs(cartSubtotal(items))));
    totals.appendChild(row1);
    const row2 = el('div');
    row2.appendChild(el('dt', null, 'Delivery fee'));
    row2.appendChild(el('dd', null, 'Confirmed on WhatsApp'));
    totals.appendChild(row2);
    summaryContainer.appendChild(totals);

    summaryContainer.appendChild(el('p', 'field-hint mt-sm', 'Prices are our advertised estimates. Your final total is confirmed with you on WhatsApp before payment.'));

    const cta = el('a', 'btn btn-primary btn-lg btn-block mt-md', 'Proceed to submit request');
    cta.href = '/checkout';
    summaryContainer.appendChild(cta);
  }

  function renderCheckout(items) {
    const body = document.getElementById('checkout-summary-body');
    const input = document.getElementById('cart-data-input');
    const fields = document.getElementById('checkout-fields');
    const emptyNotice = document.getElementById('checkout-empty-notice');
    if (!body || !input) return;

    const payload = items.map((it) => ({
      product_id: it.product_id,
      size: it.size,
      colour: it.colour,
      quantity: it.quantity,
    }));
    input.value = JSON.stringify(payload);

    body.replaceChildren();
    if (fields) fields.hidden = items.length === 0;
    if (emptyNotice) emptyNotice.hidden = items.length > 0;

    if (!items.length) {
      body.appendChild(el('p', 'loading-note', 'Your request list is currently empty.'));
      return;
    }

    items.forEach((it) => {
      const key = itemKey(it);
      const row = el('div', 'checkout-item');
      const img = document.createElement('img');
      img.src = it.image || '/static/images/placeholder.svg';
      img.alt = it.name;
      row.appendChild(img);

      const info = el('div');
      info.appendChild(el('p', 'checkout-item__name', it.name));
      const metaParts = [];
      if (it.size) metaParts.push('Size ' + it.size);
      if (it.colour) metaParts.push(it.colour);
      info.appendChild(el('p', 'checkout-item__meta', metaParts.join(' · ') || 'Standard option'));

      const rowBar = el('div', 'checkout-item__row');
      const stepper = el('div', 'qty-stepper qty-stepper--sm');
      const minus = el('button', null, '−');
      minus.type = 'button';
      minus.setAttribute('data-cart-minus', '');
      minus.dataset.key = key;
      minus.setAttribute('aria-label', 'Decrease quantity');
      const val = el('span', 'checkout-qty-val', String(it.quantity));
      val.style.cssText = 'min-width:28px;text-align:center;font-weight:600;font-size:13px;';
      const plus = el('button', null, '+');
      plus.type = 'button';
      plus.setAttribute('data-cart-plus', '');
      plus.dataset.key = key;
      plus.setAttribute('aria-label', 'Increase quantity');
      stepper.appendChild(minus);
      stepper.appendChild(val);
      stepper.appendChild(plus);

      const rightSide = el('div');
      rightSide.style.cssText = 'display:flex;flex-direction:column;align-items:flex-end;gap:4px;';
      rightSide.appendChild(el('strong', null, formatGhs(it.price * it.quantity)));
      const rm = el('button', 'checkout-item__remove', 'Remove');
      rm.type = 'button';
      rm.setAttribute('data-cart-remove', '');
      rm.dataset.key = key;
      rightSide.appendChild(rm);

      rowBar.appendChild(stepper);
      rowBar.appendChild(rightSide);
      info.appendChild(rowBar);
      row.appendChild(info);
      body.appendChild(row);
    });

    const foot = el('div', 'checkout-summary-foot');
    const totals = el('dl', 'summary-totals');
    totals.style.marginTop = '0';
    const r1 = el('div');
    r1.appendChild(el('dt', null, 'Items subtotal'));
    r1.appendChild(el('dd', null, formatGhs(cartSubtotal(items))));
    const r2 = el('div');
    r2.appendChild(el('dt', null, 'Delivery'));
    r2.appendChild(el('dd', null, 'Confirmed on WhatsApp'));
    const r3 = el('div', 'summary-totals__grand');
    r3.appendChild(el('dt', null, 'Est. items total'));
    r3.appendChild(el('dd', null, formatGhs(cartSubtotal(items))));
    totals.appendChild(r1);
    totals.appendChild(r2);
    totals.appendChild(r3);
    foot.appendChild(totals);
    body.appendChild(foot);
  }

  function refreshCartUI() {
    const items = getCart();
    updateHeaderCounts(items);
    renderCartDrawer(items);
    if (document.getElementById('cart-page-items')) renderCartPage(items);
    if (document.getElementById('checkout-summary-body')) renderCheckout(items);
  }

  document.addEventListener('click', (e) => {
    const minus = e.target.closest('[data-cart-minus]');
    if (minus) {
      changeCartQty(minus.dataset.key, -1);
      return;
    }
    const plus = e.target.closest('[data-cart-plus]');
    if (plus) {
      changeCartQty(plus.dataset.key, 1);
      return;
    }
    const remove = e.target.closest('[data-cart-remove]');
    if (remove) {
      removeCartItem(remove.dataset.key);
      toast('Removed from your request list.');
    }
  });

  document.addEventListener('change', (e) => {
    const qtyInput = e.target.closest('[data-cart-qty-input]');
    if (qtyInput) setCartQty(qtyInput.dataset.key, qtyInput.value);
  });

  window.addEventListener('storage', (e) => {
    if (e.key === CART_KEY) refreshCartUI();
  });

  const clearCartBtn = document.getElementById('clear-cart-btn');
  if (clearCartBtn) {
    const originalText = clearCartBtn.textContent;
    clearCartBtn.addEventListener('click', () => {
      if (clearCartBtn.dataset.confirming === '1') {
        clearCart();
        clearCartBtn.dataset.confirming = '';
        clearCartBtn.textContent = originalText;
        toast('Your request list has been cleared.');
      } else {
        clearCartBtn.dataset.confirming = '1';
        clearCartBtn.textContent = 'Tap again to confirm clearing all items';
        setTimeout(() => {
          clearCartBtn.dataset.confirming = '';
          clearCartBtn.textContent = originalText;
        }, 3500);
      }
    });
  }

  refreshCartUI();

  /* ------------------------------------------------------------------------
     Shop toolbar autosubmit & search icon
     ------------------------------------------------------------------------ */
  document.addEventListener('change', (e) => {
    const auto = e.target.closest('[data-autosubmit]');
    if (auto && auto.form) {
      if (typeof auto.form.requestSubmit === 'function') auto.form.requestSubmit();
      else auto.form.submit();
    }
  });

  const searchLink = document.getElementById('header-search-link');
  if (searchLink) {
    searchLink.addEventListener('click', (e) => {
      const input = document.getElementById('search-input');
      if (input) {
        e.preventDefault();
        input.scrollIntoView({ behavior: 'smooth', block: 'center' });
        input.focus({ preventScroll: true });
      }
    });
  }
  if (window.location.hash === '#search-input') {
    const input = document.getElementById('search-input');
    if (input) input.focus();
  }

  /* ------------------------------------------------------------------------
     Product Detail Page
     ------------------------------------------------------------------------ */
  const pdpDataEl = document.getElementById('product-detail-data');
  if (pdpDataEl) {
    let pdp = null;
    try { pdp = JSON.parse(pdpDataEl.textContent); } catch (_e) { pdp = null; }
    if (pdp) {
      const mainImage = document.getElementById('pdp-main-image');
      const thumbs = document.querySelectorAll('[data-gallery-thumb]');
      thumbs.forEach((thumb) => {
        thumb.addEventListener('click', () => {
          if (mainImage) {
            mainImage.src = thumb.dataset.full;
            mainImage.alt = thumb.dataset.label || pdp.name;
          }
          thumbs.forEach((t) => {
            const active = t === thumb;
            t.classList.toggle('is-active', active);
            t.setAttribute('aria-pressed', active ? 'true' : 'false');
          });
        });
      });

      let selectedColour = (pdp.colours && pdp.colours[0]) || '';
      let selectedSize = '';
      const colourLabel = document.getElementById('selected-colour-label');
      document.querySelectorAll('[data-colour]').forEach((chip) => {
        chip.addEventListener('click', () => {
          selectedColour = chip.dataset.colour || '';
          if (colourLabel) colourLabel.textContent = selectedColour;
          document.querySelectorAll('[data-colour]').forEach((c) => {
            const on = c === chip;
            c.classList.toggle('is-selected', on);
            c.setAttribute('aria-pressed', on ? 'true' : 'false');
          });
        });
      });

      const sizeError = document.getElementById('size-error');
      document.querySelectorAll('[data-size]').forEach((chip) => {
        chip.addEventListener('click', () => {
          selectedSize = chip.dataset.size || '';
          document.querySelectorAll('[data-size]').forEach((c) => {
            const on = c === chip;
            c.classList.toggle('is-selected', on);
            c.setAttribute('aria-pressed', on ? 'true' : 'false');
          });
          if (sizeError) sizeError.hidden = true;
        });
      });

      const qtyInput = document.getElementById('pdp-qty');
      const qtyMinus = document.querySelector('[data-qty-minus]');
      const qtyPlus = document.querySelector('[data-qty-plus]');
      const getQty = () => (qtyInput ? clampQty(qtyInput.value) : 1);
      if (qtyMinus) {
        qtyMinus.addEventListener('click', () => {
          if (qtyInput) qtyInput.value = String(Math.max(1, getQty() - 1));
        });
      }
      if (qtyPlus) {
        qtyPlus.addEventListener('click', () => {
          if (qtyInput) qtyInput.value = String(Math.min(MAX_QTY, getQty() + 1));
        });
      }
      if (qtyInput) {
        qtyInput.addEventListener('change', () => { qtyInput.value = String(getQty()); });
      }

      const addBtn = document.getElementById('add-to-request-btn');
      if (addBtn) {
        addBtn.addEventListener('click', () => {
          if (pdp.availability === 'out_of_stock') return;
          if (pdp.sizes && pdp.sizes.length > 0 && !selectedSize) {
            if (sizeError) sizeError.hidden = false;
            const group = document.getElementById('size-group');
            if (group) group.scrollIntoView({ behavior: 'smooth', block: 'center' });
            const firstSize = document.querySelector('[data-size]');
            if (firstSize) setTimeout(() => firstSize.focus({ preventScroll: true }), 250);
            toast('Please select a size first.', 'error');
            return;
          }
          addToCart(pdp, selectedSize, selectedColour, getQty());
          toast('Added “' + pdp.name + '” to your request list.');
          if (cartDrawer) openDrawer(cartDrawer);
        });
      }
    }
  }

  /* ------------------------------------------------------------------------
     Checkout form handling
     ------------------------------------------------------------------------ */
  const checkoutForm = document.getElementById('checkout-form');
  if (checkoutForm) {
    checkoutForm.addEventListener('submit', (e) => {
      const items = getCart();
      const input = document.getElementById('cart-data-input');
      if (input) {
        input.value = JSON.stringify(items.map((it) => ({
          product_id: it.product_id,
          size: it.size,
          colour: it.colour,
          quantity: it.quantity,
        })));
      }
      if (!items.length) {
        e.preventDefault();
        const notice = document.getElementById('checkout-empty-notice');
        if (notice) {
          notice.hidden = false;
          notice.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        toast('Your request list is empty. Add an item before submitting.', 'error');
        return;
      }
      if (!checkoutForm.checkValidity()) {
        e.preventDefault();
        checkoutForm.reportValidity();
        return;
      }
      const submitBtn = document.getElementById('submit-order-btn');
      if (submitBtn) {
        submitBtn.setAttribute('aria-busy', 'true');
        setTimeout(() => {
          submitBtn.disabled = true;
          submitBtn.textContent = 'Submitting your request…';
        }, 0);
      }
    });

    const errSummary = document.getElementById('form-error-summary');
    if (errSummary) {
      setTimeout(() => {
        errSummary.focus({ preventScroll: true });
        errSummary.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 80);
    }
  }

  /* ------------------------------------------------------------------------
     Custom request form (preview + client validation)
     ------------------------------------------------------------------------ */
  const customForm = document.getElementById('custom-request-form');
  if (customForm) {
    const screenshotInput = document.getElementById('screenshot');
    const previewImg = document.getElementById('screenshot-preview-img');
    const placeholderIcon = document.getElementById('screenshot-placeholder-icon');
    const fileLabel = document.getElementById('screenshot-file-label');
    const dropzone = document.getElementById('screenshot-dropzone');
    const urlInput = document.getElementById('product_url');

    function renderScreenshotPreview() {
      if (!screenshotInput || !previewImg) return;
      const file = screenshotInput.files && screenshotInput.files[0];
      if (previewImg._blobUrl) {
        URL.revokeObjectURL(previewImg._blobUrl);
        previewImg._blobUrl = null;
      }
      if (file) {
        if (file.size > 8 * 1024 * 1024) {
          screenshotInput.value = '';
          previewImg.hidden = true;
          if (placeholderIcon) placeholderIcon.hidden = false;
          if (fileLabel) fileLabel.textContent = 'Tap to upload a screenshot';
          toast('That image is larger than 8MB. Please choose a smaller screenshot.', 'error');
          return;
        }
        const url = URL.createObjectURL(file);
        previewImg._blobUrl = url;
        previewImg.src = url;
        previewImg.hidden = false;
        if (placeholderIcon) placeholderIcon.hidden = true;
        if (fileLabel) fileLabel.textContent = 'Selected: ' + file.name + ' (tap to change)';
      } else {
        previewImg.hidden = true;
        if (placeholderIcon) placeholderIcon.hidden = false;
        if (fileLabel) fileLabel.textContent = 'Tap to upload a screenshot';
      }
    }

    if (screenshotInput) screenshotInput.addEventListener('change', renderScreenshotPreview);

    if (dropzone && screenshotInput) {
      dropzone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropzone.classList.add('is-dragover');
      });
      dropzone.addEventListener('dragleave', () => dropzone.classList.remove('is-dragover'));
      dropzone.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('is-dragover');
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
          try {
            screenshotInput.files = e.dataTransfer.files;
            screenshotInput.dispatchEvent(new Event('change', { bubbles: true }));
          } catch (_err) { /* fallback to picker */ }
        }
      });
    }

    function clearInlineCustomErrors() {
      customForm.querySelectorAll('.js-custom-field-error').forEach((n) => n.remove());
    }

    function showFieldError(input, message) {
      if (!input) return;
      const err = el('p', 'field-error js-custom-field-error', message);
      err.setAttribute('role', 'alert');
      input.setAttribute('aria-invalid', 'true');
      input.insertAdjacentElement('afterend', err);
    }

    customForm.addEventListener('submit', (e) => {
      clearInlineCustomErrors();
      if (urlInput) urlInput.removeAttribute('aria-invalid');

      const urlVal = urlInput ? urlInput.value.trim() : '';
      const hasFile = !!(screenshotInput && screenshotInput.files && screenshotInput.files.length);

      if (!urlVal && !hasFile) {
        e.preventDefault();
        showFieldError(urlInput, 'Please paste a product link or upload a screenshot so we can see the item you want.');
        if (urlInput) {
          urlInput.focus();
          urlInput.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
        toast('Add a link or screenshot to identify your item.', 'error');
        return;
      }

      if (urlVal) {
        const candidate = /^https?:\/\//i.test(urlVal) ? urlVal : 'https://' + urlVal;
        try {
          const parsed = new URL(candidate);
          if (!parsed.hostname.includes('.')) throw new Error('bad host');
        } catch (_err) {
          e.preventDefault();
          showFieldError(urlInput, 'Please enter a valid product link, e.g. https://www.shein.com/...');
          if (urlInput) urlInput.focus();
          toast('That product link does not look valid.', 'error');
          return;
        }
      }

      if (!customForm.checkValidity()) {
        e.preventDefault();
        customForm.reportValidity();
        return;
      }

      const submitBtn = document.getElementById('submit-custom-btn');
      if (submitBtn) {
        submitBtn.setAttribute('aria-busy', 'true');
        setTimeout(() => {
          submitBtn.disabled = true;
          submitBtn.textContent = 'Sending your custom request…';
        }, 0);
      }
    });

    const customErrSummary = document.getElementById('form-error-summary');
    if (customErrSummary) {
      setTimeout(() => {
        customErrSummary.focus({ preventScroll: true });
        customErrSummary.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }, 80);
    }
  }
})();
