(function () {
  'use strict';

  const AmaraUI = window.AmaraUI || {
    toast: function (m) { alert(m); },
    openModal: function (m) { if (m) m.hidden = false; },
    closeModal: function (m) { if (m) m.hidden = true; },
  };

  /* ------------------------------------------------------------------------
     Sidebar mobile drawer
     ------------------------------------------------------------------------ */
  const sidebar = document.getElementById('admin-sidebar');
  const menuBtn = document.getElementById('admin-menu-btn');
  const sidebarOverlay = document.getElementById('admin-sidebar-overlay');

  function openSidebar() {
    if (!sidebar) return;
    sidebar.classList.add('is-open');
    if (sidebarOverlay) {
      sidebarOverlay.hidden = false;
      requestAnimationFrame(() => sidebarOverlay.classList.add('is-visible'));
    }
    if (menuBtn) menuBtn.setAttribute('aria-expanded', 'true');
    document.body.classList.add('no-scroll');
  }

  function closeSidebar() {
    if (!sidebar || !sidebar.classList.contains('is-open')) return;
    sidebar.classList.remove('is-open');
    if (sidebarOverlay) {
      sidebarOverlay.classList.remove('is-visible');
      setTimeout(() => {
        if (!sidebar.classList.contains('is-open')) sidebarOverlay.hidden = true;
      }, 260);
    }
    if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false');
    if (AmaraUI.maybeUnlockBodyScroll) AmaraUI.maybeUnlockBodyScroll();
    else document.body.classList.remove('no-scroll');
  }

  if (menuBtn) menuBtn.addEventListener('click', openSidebar);
  if (sidebarOverlay) sidebarOverlay.addEventListener('click', closeSidebar);
  document.addEventListener('click', (e) => {
    if (e.target.closest('[data-close-admin-menu]')) closeSidebar();
    if (window.innerWidth <= 1024 && e.target.closest('#admin-sidebar a')) closeSidebar();
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeSidebar();
  });
  window.addEventListener('resize', () => {
    if (window.innerWidth > 1024) {
      if (sidebar) sidebar.classList.remove('is-open');
      if (sidebarOverlay) {
        sidebarOverlay.hidden = true;
        sidebarOverlay.classList.remove('is-visible');
      }
      if (menuBtn) menuBtn.setAttribute('aria-expanded', 'false');
      document.body.classList.remove('no-scroll');
    }
  });

  /* ------------------------------------------------------------------------
     Reset demo modal
     ------------------------------------------------------------------------ */
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-open-reset-modal]');
    if (!btn) return;
    const modal = document.getElementById('reset-demo-modal');
    if (modal) {
      closeSidebar();
      AmaraUI.openModal(modal);
    }
  });

  /* ------------------------------------------------------------------------
     Delete product confirmation modal
     ------------------------------------------------------------------------ */
  const deleteModal = document.getElementById('delete-product-modal');
  const deleteForm = document.getElementById('delete-product-form');
  const deleteNameEl = document.getElementById('delete-product-name');

  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-delete-product]');
    if (!btn) return;
    if (deleteForm) deleteForm.action = btn.dataset.action || '';
    if (deleteNameEl) deleteNameEl.textContent = btn.dataset.name || 'this product';
    if (deleteModal) AmaraUI.openModal(deleteModal);
  });

  /* ------------------------------------------------------------------------
     Inline status selects (fetch with graceful form fallback)
     ------------------------------------------------------------------------ */
  function applyStatusClass(select, status) {
    Array.from(select.classList).forEach((cls) => {
      if (cls.indexOf('status-select--') === 0) select.classList.remove(cls);
    });
    const slug = String(status || '').toLowerCase().replace(/\s+/g, '-');
    select.classList.add('status-select--' + slug);
  }

  document.querySelectorAll('[data-status-form]').forEach((form) => {
    const select = form.querySelector('[data-status-select]');
    if (!select) return;
    form.classList.add('is-js');
    let currentStatus = select.value;

    select.addEventListener('change', async () => {
      const nextStatus = select.value;
      const formData = new FormData(form);
      formData.set('status', nextStatus);
      form.classList.add('is-saving');

      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: formData,
          headers: {
            'X-Requested-With': 'fetch',
            Accept: 'application/json',
          },
          credentials: 'same-origin',
        });
        const data = await response.json();
        if (response.ok && data && data.ok) {
          currentStatus = data.status;
          select.value = currentStatus;
          applyStatusClass(select, currentStatus);
          AmaraUI.toast(data.message || ('Updated to ' + currentStatus + '.'), 'success');
        } else {
          select.value = currentStatus;
          applyStatusClass(select, currentStatus);
          AmaraUI.toast((data && data.message) || 'Could not update status. Please try again.', 'error');
        }
      } catch (_err) {
        select.value = currentStatus;
        applyStatusClass(select, currentStatus);
        AmaraUI.toast('Network issue — status was not saved. Please try again.', 'error');
      } finally {
        form.classList.remove('is-saving');
      }
    });
  });

  /* ------------------------------------------------------------------------
     Product form: photo manager, colour previews
     ------------------------------------------------------------------------ */
  const productForm = document.getElementById('product-form');
  if (productForm) {
    const MAX_IMAGES = 8;
    const initialScript = document.getElementById('initial-product-images');
    const existingInput = document.getElementById('existing-images-input');
    const orderInput = document.getElementById('image-order-input');
    const urlHiddenContainer = document.getElementById('image-url-hidden-container');
    const grid = document.getElementById('image-preview-grid');
    const fileInput = document.getElementById('product-images-input');
    const urlInput = document.getElementById('image-url-input');
    const addUrlBtn = document.getElementById('add-image-url-btn');
    const imgError = document.getElementById('image-form-error');

    const items = [];

    try {
      const initial = JSON.parse((initialScript && initialScript.textContent) || '[]');
      if (Array.isArray(initial)) {
        initial.forEach((src) => {
          if (typeof src !== 'string' || !src) return;
          items.push({
            kind: src.indexOf('/static/') === 0 ? 'existing' : 'url',
            value: src,
            src: src,
            file: null,
          });
        });
      }
    } catch (_e) { /* start with empty list */ }

    function showImgError(msg) {
      if (!imgError) return;
      if (!msg) {
        imgError.hidden = true;
        imgError.textContent = '';
      } else {
        imgError.textContent = msg;
        imgError.hidden = false;
      }
    }

    function rebuildFileInput() {
      if (!fileInput) return;
      try {
        const dt = new DataTransfer();
        items.filter((it) => it.kind === 'file').forEach((it) => dt.items.add(it.file));
        fileInput.files = dt.files;
      } catch (_e) { /* DataTransfer unsupported */ }
    }

    function syncHiddenInputs() {
      if (existingInput) {
        const kept = items.filter((it) => it.kind === 'existing').map((it) => it.value);
        existingInput.value = JSON.stringify(kept);
      }
      if (urlHiddenContainer) {
        urlHiddenContainer.replaceChildren();
        items.filter((it) => it.kind === 'url').forEach((it) => {
          const inp = document.createElement('input');
          inp.type = 'hidden';
          inp.name = 'image_urls';
          inp.value = it.value;
          urlHiddenContainer.appendChild(inp);
        });
      }
      if (orderInput) {
        const tokens = [];
        let uploadIdx = 0;
        items.forEach((it) => {
          if (it.kind === 'file') {
            tokens.push('__upload_' + uploadIdx);
            uploadIdx += 1;
          } else {
            tokens.push(it.value);
          }
        });
        orderInput.value = JSON.stringify(tokens);
      }
      rebuildFileInput();
    }

    function removeAt(index) {
      const removed = items[index];
      if (removed && removed.kind === 'file' && removed.src) {
        try { URL.revokeObjectURL(removed.src); } catch (_e) { /* ignore */ }
      }
      items.splice(index, 1);
      renderTiles();
      syncHiddenInputs();
    }

    function makeMain(index) {
      if (index <= 0 || index >= items.length) return;
      const picked = items.splice(index, 1)[0];
      items.unshift(picked);
      renderTiles();
      syncHiddenInputs();
    }

    function renderTiles() {
      if (!grid) return;
      grid.replaceChildren();
      if (!items.length) {
        const note = document.createElement('p');
        note.className = 'admin-image-empty-note';
        note.textContent = 'No photos yet — add at least one clear product photo so customers can see the item.';
        grid.appendChild(note);
        return;
      }

      items.forEach((it, idx) => {
        const tile = document.createElement('div');
        tile.className = 'admin-image-tile' + (idx === 0 ? ' admin-image-tile--main' : '');

        const media = document.createElement('div');
        media.className = 'admin-image-tile__media';
        const img = document.createElement('img');
        img.src = it.src;
        img.alt = 'Product photo ' + (idx + 1);
        img.loading = 'lazy';
        media.appendChild(img);

        const badge = document.createElement('span');
        badge.className = 'admin-image-tile__badge' + (it.kind === 'file' && idx !== 0 ? ' admin-image-tile__badge--new' : '');
        badge.textContent = idx === 0 ? 'Main photo' : (it.kind === 'file' ? 'New' : (it.kind === 'url' ? 'Link' : '#' + (idx + 1)));
        media.appendChild(badge);
        tile.appendChild(media);

        const actions = document.createElement('div');
        actions.className = 'admin-image-tile__actions';
        if (idx > 0) {
          const mainBtn = document.createElement('button');
          mainBtn.type = 'button';
          mainBtn.className = 'admin-image-tile__btn';
          mainBtn.setAttribute('data-make-main', String(idx));
          mainBtn.textContent = 'Make main';
          mainBtn.addEventListener('click', () => makeMain(idx));
          actions.appendChild(mainBtn);
        } else {
          const spacer = document.createElement('span');
          spacer.style.cssText = 'font-size:10px;color:#6b625a;padding:3px 2px;';
          spacer.textContent = 'Cover';
          actions.appendChild(spacer);
        }

        const rmBtn = document.createElement('button');
        rmBtn.type = 'button';
        rmBtn.className = 'admin-image-tile__btn admin-image-tile__btn--remove';
        rmBtn.setAttribute('data-remove-image', String(idx));
        rmBtn.textContent = 'Remove';
        rmBtn.addEventListener('click', () => removeAt(idx));
        actions.appendChild(rmBtn);

        tile.appendChild(actions);
        grid.appendChild(tile);
      });
    }

    if (fileInput) {
      fileInput.addEventListener('change', () => {
        const selected = Array.from(fileInput.files || []);
        fileInput.value = '';
        if (!selected.length) return;

        const remaining = MAX_IMAGES - items.length;
        if (remaining <= 0) {
          showImgError('You already have the maximum of ' + MAX_IMAGES + ' photos. Remove one before adding another.');
          return;
        }
        const toAdd = selected.slice(0, remaining);
        if (selected.length > remaining) {
          showImgError('Only the first ' + remaining + ' photo(s) were added — maximum ' + MAX_IMAGES + ' per product.');
        } else {
          showImgError('');
        }

        let addedCount = 0;
        toAdd.forEach((file) => {
          if (!file.type || file.type.indexOf('image/') !== 0) {
            showImgError('“' + file.name + '” is not an image file. Please choose JPG, PNG, WEBP or GIF.');
            return;
          }
          if (file.size > 8 * 1024 * 1024) {
            showImgError('“' + file.name + '” is larger than 8MB. Please compress it and try again.');
            return;
          }
          items.push({
            kind: 'file',
            value: '',
            src: URL.createObjectURL(file),
            file: file,
          });
          addedCount += 1;
        });

        renderTiles();
        syncHiddenInputs();
        if (addedCount) AmaraUI.toast(addedCount + ' photo' + (addedCount === 1 ? '' : 's') + ' added. First photo is the main photo.');
      });
    }

    function addImageUrl() {
      if (!urlInput) return;
      const raw = urlInput.value.trim();
      showImgError('');
      if (!raw) {
        showImgError('Paste an image link starting with https:// first.');
        urlInput.focus();
        return;
      }
      let parsed;
      try {
        parsed = new URL(raw);
      } catch (_e) {
        parsed = null;
      }
      if (!parsed || (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') || parsed.hostname.indexOf('.') === -1) {
        showImgError('Please enter a valid image URL starting with http:// or https://');
        urlInput.focus();
        return;
      }
      if (items.length >= MAX_IMAGES) {
        showImgError('Maximum of ' + MAX_IMAGES + ' photos reached.');
        return;
      }
      if (items.some((it) => it.value === raw)) {
        showImgError('That image link is already in your list.');
        return;
      }
      items.push({ kind: 'url', value: raw, src: raw, file: null });
      urlInput.value = '';
      renderTiles();
      syncHiddenInputs();
      AmaraUI.toast('Image link added to your photos.');
    }

    if (addUrlBtn) addUrlBtn.addEventListener('click', addImageUrl);
    if (urlInput) {
      urlInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
          e.preventDefault();
          addImageUrl();
        }
      });
    }

    productForm.addEventListener('submit', () => {
      syncHiddenInputs();
    });

    renderTiles();
    syncHiddenInputs();

    // Colour preview swatches
    const colourInput = document.getElementById('colours');
    const colourPreview = document.getElementById('colour-preview-dots');
    const hexMap = window.AMARA_COLOUR_HEX || {};

    function colourHexFor(name) {
      const key = String(name || '').trim().toLowerCase();
      if (hexMap[key]) return hexMap[key];
      const keys = Object.keys(hexMap).sort((a, b) => b.length - a.length);
      for (let i = 0; i < keys.length; i++) {
        if (key.indexOf(keys[i]) !== -1) return hexMap[keys[i]];
      }
      return '#c8b6a2';
    }

    if (colourInput && colourPreview) {
      const updateSwatches = () => {
        colourPreview.replaceChildren();
        const parts = colourInput.value.split(',').map((s) => s.trim()).filter(Boolean).slice(0, 12);
        parts.forEach((label) => {
          const dot = document.createElement('span');
          dot.className = 'swatch-dot';
          dot.style.background = colourHexFor(label);
          dot.title = label;
          colourPreview.appendChild(dot);
        });
      };
      colourInput.addEventListener('input', updateSwatches);
      updateSwatches();
    }
  }

  // Focus error summary if product form re-rendered with errors
  const productErrSummary = document.getElementById('form-error-summary');
  if (productErrSummary) {
    setTimeout(() => {
      productErrSummary.focus({ preventScroll: true });
      productErrSummary.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }, 80);
  }
})();
