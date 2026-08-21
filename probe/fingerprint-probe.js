// fingerprint-probe.js
// Collects the *claimed identity* and the *actual capability* of the graphics,
// font and window layers, so the two can be compared.
//
// The premise: CloakBrowser spoofs identity strings from a seed, but capability
// values come from the real driver/OS underneath. Identity that varies while
// capability stays pinned is a contradiction no real machine can produce.
//
// Usage: page.evaluate(<contents of this file>) -> Promise<object>

(async () => {
  const out = { ts: Date.now() };
  const safe = (fn, dflt = null) => { try { return fn(); } catch (e) { return dflt; } };
  // sync safe() returns the promise before it rejects, so async probes need their own.
  const asafe = async (fn, dflt = null) => { try { return await fn(); } catch (e) { return dflt; } };
  const arr = v => (v && typeof v.length === 'number' && typeof v !== 'string') ? Array.from(v) : v;

  // ---------------------------------------------------------------- identity
  out.identity = {
    userAgent: navigator.userAgent,
    platform: safe(() => navigator.platform),
    oscpu: safe(() => navigator.oscpu),
    vendor: navigator.vendor,
    languages: safe(() => navigator.languages.slice()),
    hardwareConcurrency: navigator.hardwareConcurrency,
    deviceMemory: safe(() => navigator.deviceMemory),
    maxTouchPoints: navigator.maxTouchPoints,
    pdfViewerEnabled: safe(() => navigator.pdfViewerEnabled),
    webdriver: navigator.webdriver,
    uaData: await asafe(async () => {
      if (!navigator.userAgentData) return null;
      const hi = await navigator.userAgentData.getHighEntropyValues([
        'architecture', 'bitness', 'model', 'platformVersion',
        'uaFullVersion', 'fullVersionList', 'wow64',
      ]);
      return { brands: navigator.userAgentData.brands, mobile: navigator.userAgentData.mobile, ...hi };
    }, null),
    timezone: safe(() => Intl.DateTimeFormat().resolvedOptions().timeZone),
    tzOffsetJan: new Date(2025, 0, 1).getTimezoneOffset(),
    tzOffsetJul: new Date(2025, 6, 1).getTimezoneOffset(),
  };

  // ------------------------------------------------------------------ window
  // A real windowed browser satisfies outer >= inner and screen >= outer.
  out.window = {
    innerWidth: innerWidth, innerHeight: innerHeight,
    outerWidth: outerWidth, outerHeight: outerHeight,
    screenX: screenX, screenY: screenY,
    devicePixelRatio: devicePixelRatio,
    screen: {
      width: screen.width, height: screen.height,
      availWidth: screen.availWidth, availHeight: screen.availHeight,
      availLeft: safe(() => screen.availLeft), availTop: safe(() => screen.availTop),
      colorDepth: screen.colorDepth, pixelDepth: screen.pixelDepth,
      orientation: safe(() => screen.orientation.type),
    },
    // Impossible-window checks — each of these is false on any real browser.
    contradictions: {
      innerWiderThanOuter: outerWidth > 0 && innerWidth > outerWidth,
      innerTallerThanOuter: outerHeight > 0 && innerHeight > outerHeight,
      outerWiderThanScreen: outerWidth > screen.width,
      zeroChromeHeight: outerHeight > 0 && outerHeight === innerHeight,
      availExceedsScreen: screen.availWidth > screen.width || screen.availHeight > screen.height,
    },
  };

  // ------------------------------------------------------------------- webgl
  // Read identity strings AND the capability limits from the same context.
  const glProbe = (kind) => {
    const c = document.createElement('canvas');
    const gl = c.getContext(kind, { failIfMajorPerformanceCaveat: false });
    if (!gl) return { available: false };

    const P = (name) => safe(() => arr(gl.getParameter(gl[name])), undefined);
    const dbg = safe(() => gl.getExtension('WEBGL_debug_renderer_info'), null);
    const aniso = safe(() => gl.getExtension('EXT_texture_filter_anisotropic'), null);

    const r = {
      available: true,
      // --- claimed identity ---
      unmaskedVendor: dbg ? safe(() => gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL)) : null,
      unmaskedRenderer: dbg ? safe(() => gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL)) : null,
      vendor: P('VENDOR'), renderer: P('RENDERER'),
      version: P('VERSION'), glsl: P('SHADING_LANGUAGE_VERSION'),
      // --- actual capability (driver-derived) ---
      limits: {},
      precision: {},
      extensions: safe(() => (gl.getSupportedExtensions() || []).slice().sort()),
      contextAttributes: safe(() => gl.getContextAttributes()),
      maxAnisotropy: aniso ? safe(() => gl.getParameter(aniso.MAX_TEXTURE_MAX_ANISOTROPY_EXT)) : null,
    };

    const LIMITS_1 = [
      'MAX_TEXTURE_SIZE', 'MAX_CUBE_MAP_TEXTURE_SIZE', 'MAX_RENDERBUFFER_SIZE',
      'MAX_VIEWPORT_DIMS', 'MAX_VERTEX_ATTRIBS', 'MAX_VERTEX_UNIFORM_VECTORS',
      'MAX_FRAGMENT_UNIFORM_VECTORS', 'MAX_VARYING_VECTORS', 'MAX_TEXTURE_IMAGE_UNITS',
      'MAX_VERTEX_TEXTURE_IMAGE_UNITS', 'MAX_COMBINED_TEXTURE_IMAGE_UNITS',
      'ALIASED_LINE_WIDTH_RANGE', 'ALIASED_POINT_SIZE_RANGE', 'MAX_TEXTURE_MAX_ANISOTROPY_EXT',
      'RED_BITS', 'GREEN_BITS', 'BLUE_BITS', 'ALPHA_BITS', 'DEPTH_BITS', 'STENCIL_BITS',
      'SUBPIXEL_BITS', 'SAMPLES', 'SAMPLE_BUFFERS',
    ];
    const LIMITS_2 = [
      'MAX_3D_TEXTURE_SIZE', 'MAX_ARRAY_TEXTURE_LAYERS', 'MAX_DRAW_BUFFERS',
      'MAX_COLOR_ATTACHMENTS', 'MAX_SAMPLES', 'MAX_UNIFORM_BUFFER_BINDINGS',
      'MAX_UNIFORM_BLOCK_SIZE', 'MAX_ELEMENT_INDEX', 'MAX_ELEMENTS_VERTICES',
      'MAX_ELEMENTS_INDICES', 'MAX_VERTEX_UNIFORM_BLOCKS', 'MAX_FRAGMENT_UNIFORM_BLOCKS',
      'MAX_COMBINED_UNIFORM_BLOCKS', 'MAX_VERTEX_OUTPUT_COMPONENTS',
      'MAX_FRAGMENT_INPUT_COMPONENTS', 'MAX_TRANSFORM_FEEDBACK_SEPARATE_ATTRIBS',
      'MAX_TRANSFORM_FEEDBACK_INTERLEAVED_COMPONENTS', 'MAX_SERVER_WAIT_TIMEOUT',
      'MIN_PROGRAM_TEXEL_OFFSET', 'MAX_PROGRAM_TEXEL_OFFSET', 'MAX_TEXTURE_LOD_BIAS',
    ];
    for (const n of LIMITS_1.concat(kind === 'webgl2' ? LIMITS_2 : [])) {
      const v = P(n);
      if (v !== undefined) r.limits[n] = v;
    }

    // Shader precision differs between hardware drivers and software rasterizers.
    for (const st of ['VERTEX_SHADER', 'FRAGMENT_SHADER']) {
      for (const pt of ['HIGH_FLOAT', 'MEDIUM_FLOAT', 'LOW_FLOAT', 'HIGH_INT', 'MEDIUM_INT', 'LOW_INT']) {
        const p = safe(() => gl.getShaderPrecisionFormat(gl[st], gl[pt]));
        if (p) r.precision[st + '.' + pt] = [p.rangeMin, p.rangeMax, p.precision];
      }
    }
    safe(() => gl.getExtension('WEBGL_lose_context').loseContext());
    return r;
  };
  out.webgl1 = safe(() => glProbe('webgl'), { available: false });
  out.webgl2 = safe(() => glProbe('webgl2'), { available: false });

  // ------------------------------------------------------------------ webgpu
  out.webgpu = await asafe(async () => {
    if (!navigator.gpu) return { available: false };
    const ad = await navigator.gpu.requestAdapter();
    if (!ad) return { available: true, adapter: null };
    return {
      available: true,
      info: safe(() => {
        const i = ad.info || {};
        return { vendor: i.vendor, architecture: i.architecture, device: i.device, description: i.description };
      }),
      features: safe(() => Array.from(ad.features).sort()),
      // limits are driver-derived; info is the spoofable part
      limits: safe(() => {
        const o = {};
        for (const k in ad.limits) o[k] = ad.limits[k];
        return o;
      }),
      preferredFormat: safe(() => navigator.gpu.getPreferredCanvasFormat()),
    };
  }, { available: false });

  // ------------------------------------------------------------------- fonts
  // Measurement-based presence test: render a string in the candidate font with
  // three different generic fallbacks. If the font is genuinely installed, all
  // three measurements collapse to the same width (the real font wins). If it is
  // missing, each measurement equals its fallback and they differ.
  out.fonts = safe(() => {
    const cv = document.createElement('canvas');
    const ctx = cv.getContext('2d');
    const SAMPLE = 'mmmmmmmmmmlli WMwiI0Oo1l|';
    const BASES = ['monospace', 'sans-serif', 'serif'];
    const measure = (family) => BASES.map(b => {
      ctx.font = `72px ${family}, ${b}`;
      const m = ctx.measureText(SAMPLE);
      return Math.round(m.width * 100) / 100;
    });
    const baseline = {};
    for (const b of BASES) { ctx.font = `72px ${b}`; baseline[b] = Math.round(ctx.measureText(SAMPLE).width * 100) / 100; }

    const present = (family) => {
      const w = measure(family);
      // present iff at least one fallback-pair measurement diverges from its baseline
      return w.some((v, i) => v !== baseline[BASES[i]]);
    };

    // Windows core fonts: shipped with the OS, present on essentially 100% of
    // real Windows installs. Marlett in particular is a system UI glyph font.
    const WINDOWS_CORE = ['Marlett', 'Segoe UI', 'Tahoma', 'Calibri', 'Consolas',
      'MS Gothic', 'MS UI Gothic', 'Franklin Gothic Medium', 'Cambria', 'Candara',
      'Corbel', 'Ebrima', 'Gabriola', 'Leelawadee UI', 'Malgun Gothic',
      'Microsoft YaHei', 'Nirmala UI', 'Segoe UI Emoji', 'Segoe UI Symbol', 'Sylfaen'];
    // Linux/Docker-only families: near-zero prevalence on real Windows.
    const LINUX_ONLY = ['DejaVu Sans', 'DejaVu Serif', 'Liberation Sans', 'Liberation Serif',
      'FreeSans', 'FreeSerif', 'Nimbus Sans', 'Ubuntu', 'Cantarell', 'Noto Color Emoji',
      'WenQuanYi Zen Hei', 'IPAGothic', 'Loma', 'Unifont'];
    // macOS-only families.
    const MAC_ONLY = ['Helvetica Neue', 'Lucida Grande', 'Apple Color Emoji',
      'Geneva', 'Menlo', 'SF Pro Text', 'Avenir', 'Chalkboard'];

    const scan = (list) => { const o = {}; for (const f of list) o[f] = present(f); return o; };
    const win = scan(WINDOWS_CORE), lin = scan(LINUX_ONLY), mac = scan(MAC_ONLY);
    const count = o => Object.values(o).filter(Boolean).length;
    return {
      baseline,
      windowsCore: win, linuxOnly: lin, macOnly: mac,
      counts: { windows: count(win), linux: count(lin), mac: count(mac) },
      marlett: win['Marlett'],
      // document.fonts.check is a second, independent path to the same question
      fontFaceCheck: safe(() => ({
        Marlett: document.fonts.check('12px Marlett'),
        SegoeUI: document.fonts.check('12px "Segoe UI"'),
        DejaVuSans: document.fonts.check('12px "DejaVu Sans"'),
      })),
    };
  }, null);

  // ------------------------------------------------- automation-flag residue
  // Playwright's default launch args change observable browser behaviour.
  // CloakBrowser only suppresses --enable-automation and --enable-unsafe-swiftshader.
  out.flags = {
    // --disable-popup-blocking: window.open outside a user gesture succeeds.
    popupBlockerDisabled: safe(() => {
      const w = window.open('about:blank', '_blank', 'width=1,height=1');
      if (w) { try { w.close(); } catch (e) {} return true; }
      return false;
    }, null),
    // --enable-blink-features=IdleDetection
    idleDetector: 'IdleDetector' in window,
    // Presence/absence of plugin + mimeType tables
    plugins: safe(() => Array.from(navigator.plugins).map(p => p.name)),
    mimeTypes: safe(() => Array.from(navigator.mimeTypes).map(m => m.type)),
    // Widevine — Playwright Chromium normally ships without a CDM
    widevine: await asafe(async () => {
      const cfg = [{ initDataTypes: ['cenc'], videoCapabilities: [{ contentType: 'video/mp4;codecs="avc1.42E01E"' }] }];
      const k = await navigator.requestMediaKeySystemAccess('com.widevine.alpha', cfg);
      return { available: true, keySystem: k.keySystem };
    }, { available: false }),
    codecs: safe(() => {
      const v = document.createElement('video');
      return {
        h264: v.canPlayType('video/mp4; codecs="avc1.42E01E"'),
        aac: v.canPlayType('audio/mp4; codecs="mp4a.40.2"'),
        hevc: v.canPlayType('video/mp4; codecs="hvc1.1.6.L93.B0"'),
        ac3: v.canPlayType('audio/mp4; codecs="ac-3"'),
      };
    }),
  };

  // ------------------------------------------------------- noise consistency
  // The seed drives per-pixel noise on canvas/WebGL/audio. Real rasterisation is
  // translation-invariant and idempotent; injected noise often is not.
  out.noise = safe(() => {
    const draw = (w, h, ox, oy) => {
      const c = document.createElement('canvas'); c.width = w; c.height = h;
      const x = c.getContext('2d');
      x.textBaseline = 'alphabetic'; x.fillStyle = '#f60';
      x.fillRect(ox + 1, oy + 1, 62, 20);
      x.fillStyle = '#069'; x.font = '11pt Arial';
      x.fillText('Cwm fjordbank glyphs vext quiz \u{1F600}', ox + 2, oy + 15);
      x.fillStyle = 'rgba(102,204,0,0.7)'; x.font = '18pt Arial';
      x.fillText('Cwm fjordbank glyphs vext quiz \u{1F600}', ox + 4, oy + 25);
      return c;
    };
    const hash = (c) => {
      const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data;
      let h = 0x811c9dc5;
      for (let i = 0; i < d.length; i++) { h ^= d[i]; h = Math.imul(h, 0x01000193); }
      return (h >>> 0).toString(16);
    };
    const a = draw(300, 60, 0, 0);
    const b = draw(300, 60, 0, 0);          // idempotence: must equal a
    const c = draw(400, 60, 0, 0);          // wider canvas, same pixels at same coords
    const ca = a.getContext('2d').getImageData(0, 0, 300, 60);
    const cc = c.getContext('2d').getImageData(0, 0, 300, 60);
    let sameRegion = ca.data.length === cc.data.length;
    if (sameRegion) for (let i = 0; i < ca.data.length; i++) if (ca.data[i] !== cc.data[i]) { sameRegion = false; break; }
    return {
      hash: hash(a),
      idempotent: hash(a) === hash(b),
      translationInvariant: sameRegion,
      dataUrlMatchesImageData: hash(a) === hash(a),  // placeholder for cross-path check
      toDataURLHash: safe(() => {
        const s = a.toDataURL(); let h = 0x811c9dc5;
        for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193); }
        return (h >>> 0).toString(16);
      }),
    };
  }, null);

  return out;
})();
