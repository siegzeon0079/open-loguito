"""Client-side controls embedded in generated HTML dossiers."""

from __future__ import annotations

_JS = """
(function () {
  var root = document.documentElement;
  function readPref(k, fb) {
    try { return localStorage.getItem(k) || fb; } catch (e) { return fb; }
  }
  function writePref(k, v) {
    try { localStorage.setItem(k, v); } catch (e) {}
  }
  var isEmbedded = false;
  try { isEmbedded = window.self !== window.top; } catch (e) { isEmbedded = true; }
  if (isEmbedded) root.setAttribute('data-embedded', 'true');
  function setActiveTab(id) {
    document.querySelectorAll('.tab-btn').forEach(function (b) {
      b.classList.toggle('active', b.getAttribute('data-tab') === id);
    });
    document.querySelectorAll('.panel').forEach(function (p) {
      p.classList.toggle('active', p.id === id);
    });
  }
  document.querySelectorAll('.tab-btn').forEach(function (b) {
    b.addEventListener('click', function () { setActiveTab(b.getAttribute('data-tab')); });
  });
  function toggleTheme() {
    var next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    if (!isEmbedded) writePref('open_zba_theme', next);
  }
  var themeBtn = document.getElementById('theme-toggle');
  if (themeBtn) themeBtn.addEventListener('click', toggleTheme);
  var compactThemeBtn = document.getElementById('compact-theme-toggle');
  if (compactThemeBtn) compactThemeBtn.addEventListener('click', toggleTheme);
  function applyLayout(mode, persist) {
    root.setAttribute('data-layout', mode);
    if (persist && !isEmbedded) writePref('open_zba_layout', mode);
    document.querySelectorAll('[data-set-layout]').forEach(function (x) {
      x.classList.toggle('active', x.getAttribute('data-set-layout') === mode);
    });
  }
  document.querySelectorAll('[data-set-layout]').forEach(function (b) {
    b.addEventListener('click', function () {
      applyLayout(b.getAttribute('data-set-layout'), true);
    });
  });
  document.querySelectorAll('.compact-nav a[href^="#"]').forEach(function (link) {
    link.addEventListener('click', function (e) {
      var id = link.getAttribute('href').slice(1);
      var target = document.getElementById(id);
      if (!target) return;
      e.preventDefault();
      target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    });
  });
  var i18n = {
    en: {
      tab_blocks: 'Blocks & Diagrams', tab_symbols: 'Symbol Table',
      tab_xref: 'Cross-Reference', tab_lint: 'Lint',
      tab_hardware: 'Hardware', tab_export: 'Export',
      nav_overview: 'Overview',
      theme: 'Toggle Theme', classic: 'Classic', compact: 'Compact',
      download_svg: 'Download SVG', save_png: 'Save PNG', copy_png: 'Copy PNG',
      copy_st: 'Copy ST', download_st: 'Download .st',
      copy_il: 'Copy IL', download_il: 'Download .il',
      sfc_inferred: 'SFC (Inferred)',
      fit: 'Fit', zoom100: '100%', lad_not_conv: 'Native FBD only \\u2014 not faithfully convertible to LAD',
      fbd_nets: 'Networks',
      copied_png: 'Copied!', copied_st: 'Copied!', copy_blocked: 'Clipboard blocked',
      download_csv: 'Download hardware.csv', download_json: 'Download JSON',
      kpi_format: 'Format', kpi_version: 'Version', kpi_blocks: 'Blocks',
      kpi_connections: 'Connections', kpi_comments: 'Comments', kpi_udfs: 'UDFs',
      kpi_devices: 'Devices', kpi_diagnostics: 'Diagnostics',
      dossier_meta: 'open-zba ISA-101 Dossier',
      kpi_blocks_lbl: 'Blocks', kpi_symbols_lbl: 'Symbols', kpi_wires_lbl: 'Wires',
      kpi_errors_lbl: 'Errors', kpi_warnings_lbl: 'Warnings', kpi_info_lbl: 'Info',
      project_summary: 'Project Summary', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Metadata Only', lbl_diagrams: 'Diagrams', lbl_vm_mappings: 'VM Mappings',
      card_blocks: 'Blocks', card_messages: 'Message Texts (LCD / TDE)',
      card_vm: 'VM Mappings', card_settings: 'Settings (Redacted)',
      card_xref: 'Cross-Reference (Wires & Connections)',
      card_history: 'Drawing History',
      card_hw: 'DEVICES & MODULES', card_diagnostics: 'Diagnostics & Lint',
      card_ctrl_profile: 'CONTROLLER & I/O UTILIZATION', lbl_family: 'Family',
      lbl_ip: 'IP Address', lbl_subnet_gw: 'Subnet / Gateway',
      hw_expansion: 'Expansion Required', hw_base_unit: 'Base Unit',
      hw_cloud_on: 'Cloud Enabled', hw_cloud_off: 'Cloud Off',
      card_eth_s7: 'ETHERNET / S7 CONNECTIONS', card_topology: 'NETWORK TOPOLOGY',
      be_title: 'BLOCK EXPLORER', be_filter: 'Filter blocks...',
      be_diagrams: 'Diagrams', be_blocks: 'Blocks', be_udfs: 'UDFs',
      be_devices: 'Network Devices',
      be_empty_oa004: 'No blocks (OA004 metadata-only)',
      be_empty: 'No blocks extracted'
    },
    es: {
      tab_blocks: 'Bloques y Diagramas', tab_symbols: 'Tabla de Símbolos',
      tab_xref: 'Referencias Cruzadas', tab_lint: 'Lint',
      tab_hardware: 'Hardware', tab_export: 'Exportar',
      nav_overview: 'Resumen',
      theme: 'Cambiar Tema', classic: 'Clásico', compact: 'Compacto',
      download_svg: 'Descargar SVG', fit: 'Ajustar', zoom100: '100%',
      copy_st: 'Copiar ST', download_st: 'Descargar .st',
      copy_il: 'Copiar IL', download_il: 'Descargar .il',
      sfc_inferred: 'SFC (Inferido)',
      fbd_nets: 'Redes',
      lad_not_conv: 'Solo FBD nativo \\u2014 no convertible fielmente a LAD', save_png: 'Guardar PNG', copy_png: 'Copiar PNG',
      copied_png: '¡Copiado!', copied_st: '¡Copiado!', copy_blocked: 'Portapapeles bloqueado',
      download_csv: 'Descargar hardware.csv', download_json: 'Descargar JSON',
      kpi_format: 'Formato', kpi_version: 'Versión', kpi_blocks: 'Bloques',
      kpi_connections: 'Conexiones', kpi_comments: 'Comentarios', kpi_udfs: 'UDFs',
      kpi_devices: 'Dispositivos', kpi_diagnostics: 'Diagnóstico',
      dossier_meta: 'Dossier ISA-101 open-zba',
      kpi_blocks_lbl: 'Bloques', kpi_symbols_lbl: 'Símbolos', kpi_wires_lbl: 'Conexiones',
      kpi_errors_lbl: 'Errores', kpi_warnings_lbl: 'Advertencias', kpi_info_lbl: 'Info',
      project_summary: 'Resumen del Proyecto', lbl_hardware: 'Hardware',
      lbl_metadata_only: 'Solo Metadatos', lbl_diagrams: 'Diagramas', lbl_vm_mappings: 'Mapeos VM',
      card_blocks: 'Bloques', card_messages: 'Textos de Mensaje (LCD / TDE)',
      card_vm: 'Mapeos VM', card_settings: 'Configuración (Redactada)',
      card_xref: 'Referencias Cruzadas (Cables y Conexiones)',
      card_history: 'Historial del Proyecto',
      card_hw: 'DISPOSITIVOS Y MÓDULOS', card_diagnostics: 'Diagnóstico y Lint',
      card_ctrl_profile: 'CONTROLADOR Y USO DE E/S', lbl_family: 'Familia',
      lbl_ip: 'Dirección IP', lbl_subnet_gw: 'Subred / Puerta de enlace',
      hw_expansion: 'Requiere Expansión', hw_base_unit: 'Unidad Base',
      hw_cloud_on: 'Nube Activa', hw_cloud_off: 'Nube Inactiva',
      card_eth_s7: 'CONEXIONES ETHERNET / S7', card_topology: 'TOPOLOGÍA DE RED',
      be_title: 'EXPLORADOR DE BLOQUES', be_filter: 'Filtrar bloques...',
      be_diagrams: 'Diagramas', be_blocks: 'Bloques', be_udfs: 'UDFs',
      be_devices: 'Dispositivos de Red',
      be_empty_oa004: 'Sin bloques (solo metadatos OA004)',
      be_empty: 'Sin bloques extraídos'
    }
  };
  function applyLang(lang, persist) {
    root.setAttribute('lang', lang);
    if (persist && !isEmbedded) writePref('open_zba_lang', lang);
    document.querySelectorAll('[data-set-lang]').forEach(function (x) {
      x.classList.toggle('active', x.getAttribute('data-set-lang') === lang);
    });
    var dict = i18n[lang] || i18n.en;
    document.querySelectorAll('[data-i18n]').forEach(function (el) {
      var key = el.getAttribute('data-i18n');
      if (dict[key]) el.textContent = dict[key];
    });
    document.querySelectorAll('[data-en][data-es]').forEach(function (el) {
      var val = el.getAttribute(lang === 'es' ? 'data-es' : 'data-en');
      if (val !== null) el.textContent = val;
    });
    document.querySelectorAll('[data-i18n-title]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-title');
      if (dict[key]) el.setAttribute('title', dict[key]);
    });
    document.querySelectorAll('[data-i18n-placeholder]').forEach(function (el) {
      var key = el.getAttribute('data-i18n-placeholder');
      if (dict[key]) el.setAttribute('placeholder', dict[key]);
    });
  }
  document.querySelectorAll('[data-set-lang]').forEach(function (b) {
    b.addEventListener('click', function () {
      applyLang(b.getAttribute('data-set-lang'), true);
    });
  });
  if (!isEmbedded) {
    var sTheme = readPref('open_zba_theme', 'light') === 'dark' ? 'dark' : 'light';
    var sLayout = readPref('open_zba_layout', 'classic') === 'compact' ? 'compact' : 'classic';
    var sLang = readPref('open_zba_lang', 'en') === 'es' ? 'es' : 'en';
    root.setAttribute('data-theme', sTheme);
    applyLayout(sLayout, false);
    applyLang(sLang, false);
  }
  var beFilter = document.getElementById('be-filter');
  if (beFilter) {
    beFilter.addEventListener('input', function () {
      var q = beFilter.value.trim().toLowerCase();
      document.querySelectorAll('.be-item').forEach(function (item) {
        var text = (item.getAttribute('data-search') || item.textContent || '').toLowerCase();
        item.style.display = (!q || text.indexOf(q) !== -1) ? 'flex' : 'none';
      });
    });
  }
  var beDetail = document.getElementById('be-detail');
  document.querySelectorAll('.be-item').forEach(function (item) {
    item.addEventListener('click', function () {
      document.querySelectorAll('.be-item').forEach(function (x) { x.classList.remove('active'); });
      item.classList.add('active');
      var targetId = item.getAttribute('data-target-card');
      if (targetId) {
        var card = document.getElementById(targetId);
        if (card) card.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
      var info = item.getAttribute('data-detail');
      if (beDetail && info) {
        beDetail.textContent = info;
        beDetail.classList.add('visible');
      } else if (beDetail) {
        beDetail.classList.remove('visible');
      }
    });
  });
  // Click-to-jump from embedded UDF block nodes to their extracted sub-diagram
  document.querySelectorAll('[data-jump-diagram]').forEach(function (el) {
    el.addEventListener('click', function () {
      var name = el.getAttribute('data-jump-diagram');
      if (!name) return;
      var targetCard = null;
      document.querySelectorAll('.card[data-diagram-name]').forEach(function (c) {
        if (c.getAttribute('data-diagram-name') === name) targetCard = c;
      });
      if (targetCard) {
        targetCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
        var tid = targetCard.id;
        document.querySelectorAll('.be-item').forEach(function (x) {
          x.classList.toggle('active', x.getAttribute('data-target-card') === tid);
        });
      }
    });
  });
  // FBD <-> Networks <-> LAD <-> ST view toggle per diagram card
  document.querySelectorAll('[data-toggle-view]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var mode = btn.getAttribute('data-toggle-view');
      var card = btn.closest('.card');
      if (!card) return;
      card.classList.toggle('show-alt', mode === 'alt');
      card.classList.toggle('show-nets', mode === 'nets');
      card.classList.toggle('show-sfc', mode === 'sfc');
      card.classList.toggle('show-st', mode === 'st');
      card.classList.toggle('show-il', mode === 'il');
      card.querySelectorAll('[data-toggle-view]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-toggle-view') === mode);
      });
    });
  });
  // Fit | 100% zoom toggle per diagram card (default Fit)
  document.querySelectorAll('[data-zoom]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      if (!card) return;
      var z = btn.getAttribute('data-zoom');
      card.classList.toggle('zoom-100', z === '100');
      card.querySelectorAll('[data-zoom]').forEach(function (x) {
        x.classList.toggle('active', x.getAttribute('data-zoom') === z);
      });
    });
  });
  // Pure client-side SVG -> 2x HiDPI PNG rasterizer (Save PNG & Copy PNG)
  function svgToPngBlob(card, cb) {
    var activeWrap = card.classList.contains('show-nets')
      ? card.querySelector('.svg-view-nets')
      : card.classList.contains('show-alt')
        ? card.querySelector('.svg-view-alt')
        : card.classList.contains('show-sfc')
          ? card.querySelector('.svg-view-sfc')
          : card.querySelector('.svg-view-native');
    var svg = activeWrap ? activeWrap.querySelector('svg') : card.querySelector('svg');
    if (!svg) return;
    var vb = (svg.getAttribute('viewBox') || '').split(/\\s+/).map(Number);
    var w = (vb.length === 4 && vb[2] > 0) ? vb[2] : (svg.getBoundingClientRect().width || 800);
    var h = (vb.length === 4 && vb[3] > 0) ? vb[3] : (svg.getBoundingClientRect().height || 400);
    var isDark = root.getAttribute('data-theme') === 'dark';
    var cs = getComputedStyle(root);
    var clone = svg.cloneNode(true);
    var raw = new XMLSerializer().serializeToString(clone);
    var tokens = ['--svg-bg','--svg-box','--svg-box-hdr','--svg-box-stroke','--svg-rail','--svg-wire','--svg-sym','--svg-var-lbl','--svg-pin-lbl'];
    tokens.forEach(function (t) {
      var val = cs.getPropertyValue(t).trim();
      if (val) raw = raw.split('var(' + t + ',').join(val + '/*');
    });
    var bgFill = isDark ? '#2D3540' : '#FFFFFF';
    var img = new Image();
    var svgBlob = new Blob([new XMLSerializer().serializeToString(svg)], { type: 'image/svg+xml;charset=utf-8' });
    var url = URL.createObjectURL(svgBlob);
    img.onload = function () {
      var scale = 2;
      var canvas = document.createElement('canvas');
      canvas.width = Math.ceil(w * scale);
      canvas.height = Math.ceil(h * scale);
      var ctx = canvas.getContext('2d');
      ctx.fillStyle = bgFill;
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.scale(scale, scale);
      ctx.drawImage(img, 0, 0, w, h);
      URL.revokeObjectURL(url);
      canvas.toBlob(function (blob) { if (blob) cb(blob); }, 'image/png');
    };
    img.onerror = function () { URL.revokeObjectURL(url); };
    img.src = url;
  }
  document.querySelectorAll('[data-save-png]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      var pngName = btn.getAttribute('data-save-png') || 'diagram.png';
      if (!card) return;
      svgToPngBlob(card, function (blob) {
        var a = document.createElement('a');
        var u = URL.createObjectURL(blob);
        a.href = u; a.download = pngName;
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(function () { URL.revokeObjectURL(u); }, 1000);
      });
    });
  });
  document.querySelectorAll('[data-copy-png]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var card = btn.closest('.card');
      if (!card) return;
      var lang = root.getAttribute('lang') || 'en';
      var dict = i18n[lang] || i18n.en;
      var orig = btn.textContent;
      svgToPngBlob(card, function (blob) {
        if (navigator.clipboard && window.ClipboardItem) {
          navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]).then(function () {
            btn.textContent = dict.copied_png;
            setTimeout(function () { btn.textContent = orig; }, 1400);
          }).catch(function () {
            btn.textContent = dict.copy_blocked;
            setTimeout(function () { btn.textContent = orig; }, 1600);
          });
        } else {
          btn.textContent = dict.copy_blocked;
          setTimeout(function () { btn.textContent = orig; }, 1600);
        }
      });
    });
  });
  document.querySelectorAll('[data-copy-st]').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var targetId = btn.getAttribute('data-copy-st');
      var target = targetId ? document.getElementById(targetId) : null;
      if (!target) return;
      var text = target.textContent || '';
      var lang = root.getAttribute('lang') || 'en';
      var dict = i18n[lang] || i18n.en;
      var orig = btn.textContent;
      function finish(ok) {
        btn.textContent = ok ? dict.copied_st : dict.copy_blocked;
        setTimeout(function () { btn.textContent = orig; }, 1400);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { finish(true); }).catch(function () { finish(false); });
      } else {
        finish(false);
      }
    });
  });
})();
"""
