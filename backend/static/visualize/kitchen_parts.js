// Real-looking cabinet parts for the 3D views: door fronts (slab, shaker,
// fluted, glass), handles, carcass, worktop with a sink cut-out, sink and tap,
// hob, chimney hood and fridge. Ported from the kitchen render generator
// (datasets/home_kitchens/synthetic/generator/kitchen_scene.js) so the measure
// page shows the same cabinets as the training renders.
//
// Works with the global THREE build. Sizes come in mm (layout.js units) and
// are built in a wall's own frame: x along the wall, y up, z into the room.
(function (root) {
  // The visualizer's own choices (visualize.py) → materials.
  const FINISH = {
    white_matte: { kind: 'paint', color: '#ecebe6' },
    sage_green: { kind: 'paint', color: '#94a08c' },
    navy: { kind: 'paint', color: '#27374f' },
    light_oak: { kind: 'wood', color: '#cbb08a' },
    walnut: { kind: 'wood', color: '#694830' },
    charcoal: { kind: 'paint', color: '#3a3b3d' },
  };
  const DOOR = { shaker: 'shaker', flat_modern: 'slab', fluted: 'fluted', glass_display: 'slab' };
  const HANDLE = {
    brushed_brass: { kind: 'bar', color: '#b48a4a', metal: 0.9, rough: 0.3 },
    matte_black: { kind: 'bar', color: '#1d1d1f', metal: 0.6, rough: 0.45 },
    stainless: { kind: 'bar', color: '#c9ccd0', metal: 0.9, rough: 0.3 },
    none: { kind: 'gola' },
  };
  const DEFAULT_LOOK = { style: 'flat_modern', finish: 'white_matte', countertop: 'white_quartz', hardware: 'stainless' };

  const PLINTH = 0.1, TOP = 0.03, DOOR_T = 0.018, GAP = 0.0035;

  function create(THREE, look) {
    look = Object.assign({}, DEFAULT_LOOK, look || {});
    if (!FINISH[look.finish]) look.finish = DEFAULT_LOOK.finish;
    if (!DOOR[look.style]) look.style = DEFAULT_LOOK.style;
    if (!HANDLE[look.hardware]) look.hardware = DEFAULT_LOOK.hardware;

    // Same random numbers every time, so the wood grain doesn't jump while typing.
    let seed = 20261130;
    const rnd = () => { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
    const R = (a, b) => a + (b - a) * rnd();
    const pick = a => a[Math.floor(rnd() * a.length)];

    // ─── Textures (drawn on a canvas) ───
    const hx = h => { const n = parseInt(h.slice(1), 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; };
    const rgba = (c, f = 1, a = 1) => `rgba(${Math.min(255, c[0] * f) | 0},${Math.min(255, c[1] * f) | 0},${Math.min(255, c[2] * f) | 0},${a})`;
    function canvasTex(size, draw) {
      const c = document.createElement('canvas'); c.width = c.height = size;
      draw(c.getContext('2d'), size);
      const t = new THREE.CanvasTexture(c);
      t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8;
      if ('colorSpace' in t) t.colorSpace = THREE.SRGBColorSpace;
      return t;
    }
    const woodTex = hex => canvasTex(512, (g, s) => {
      const b = hx(hex); g.fillStyle = rgba(b); g.fillRect(0, 0, s, s);
      for (let i = 0; i < 16; i++) { g.fillStyle = rgba(b, R(0.88, 1.1), 0.18); g.fillRect(rnd() * s, 0, R(8, 40), s); }
      for (let i = 0; i < 240; i++) {
        const x = rnd() * s; g.strokeStyle = rgba(b, R(0.72, 0.95), R(0.15, 0.45)); g.lineWidth = R(0.5, 2.2);
        g.beginPath(); g.moveTo(x, 0); g.bezierCurveTo(x + R(-9, 9), s * 0.33, x + R(-9, 9), s * 0.66, x + R(-4, 4), s); g.stroke();
      }
    });
    const speckTex = (hex, specks, n) => canvasTex(512, (g, s) => {
      g.fillStyle = hex; g.fillRect(0, 0, s, s);
      for (const [col, frac] of specks) {
        g.fillStyle = col;
        for (let i = 0; i < n * frac; i++) { g.globalAlpha = R(0.35, 0.9); g.beginPath(); g.arc(rnd() * s, rnd() * s, R(0.4, 2.2), 0, 7); g.fill(); }
      }
      g.globalAlpha = 1;
    });
    const concreteTex = hex => canvasTex(512, (g, s) => {
      const b = hx(hex); g.fillStyle = rgba(b); g.fillRect(0, 0, s, s);
      for (let i = 0; i < 120; i++) { const x = rnd() * s, y = rnd() * s, r = R(20, 90), f = R(0.9, 1.1); const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, rgba(b, f, 0.25)); gr.addColorStop(1, rgba(b, f, 0)); g.fillStyle = gr; g.fillRect(x - r, y - r, 2 * r, 2 * r); }
      for (let i = 0; i < 3000; i++) { g.fillStyle = rgba(b, R(0.75, 1.2), 0.5); g.fillRect(rnd() * s, rnd() * s, 1, 1); }
    });
    const blockTex = hex => canvasTex(512, (g, s) => {  // butcher block: narrow glued strips
      const b = hx(hex); const n = 10;
      for (let i = 0; i < n; i++) {
        g.fillStyle = rgba(b, R(0.85, 1.12)); g.fillRect(0, i * s / n, s, s / n);
        for (let k = 0; k < 20; k++) { g.strokeStyle = rgba(b, R(0.7, 0.95), 0.3); g.lineWidth = R(0.5, 1.5); const y = i * s / n + rnd() * s / n; g.beginPath(); g.moveTo(0, y); g.bezierCurveTo(s * 0.3, y + R(-2, 2), s * 0.6, y + R(-2, 2), s, y); g.stroke(); }
        g.fillStyle = 'rgba(60,40,20,0.35)'; g.fillRect(0, i * s / n, s, 1.5);
      }
    });

    // ─── Materials ───
    const keep = m => { m.userData.keep = true; return m; };  // shared: not disposed with the meshes
    const std = o => keep(new THREE.MeshStandardMaterial(o));
    const phys = o => keep(new THREE.MeshPhysicalMaterial(o));
    const M = {
      steel: std({ color: '#c9ccd0', metalness: 0.9, roughness: 0.3 }),
      chrome: std({ color: '#eeeeee', metalness: 1.0, roughness: 0.12 }),
      sinkSteel: std({ color: '#cfd2d5', metalness: 0.85, roughness: 0.28, side: THREE.DoubleSide }),
      blackGlass: phys({ color: '#0b0b0c', roughness: 0.06, metalness: 0.1, clearcoat: 1, clearcoatRoughness: 0.03 }),
      castIron: std({ color: '#1a1a1a', roughness: 0.6, metalness: 0.4 }),
      darkGap: std({ color: '#141414', roughness: 0.9 }),
      glass: phys({ color: '#d7e3e1', transparent: true, opacity: 0.35, roughness: 0.05 }),
      fridge: std({ color: '#c4c7ca', metalness: 0.75, roughness: 0.3 }),
      plinth: std({ color: '#2a2a2a', roughness: 0.7 }),
    };
    const fin = FINISH[look.finish];
    const doorMat = fin.kind === 'wood' ? std({ map: woodTex(fin.color), roughness: 0.55 }) : std({ color: fin.color, roughness: 0.58 });
    const carcMat = doorMat.clone(); carcMat.color = doorMat.color.clone().multiplyScalar(0.45); keep(carcMat);
    if (carcMat.map) carcMat.map = doorMat.map;
    const h = HANDLE[look.hardware];
    const handleMat = h.kind === 'bar' ? std({ color: h.color, metalness: h.metal, roughness: h.rough }) : null;
    const TOPS = {
      white_quartz: { tex: () => speckTex('#efeeea', [['#d8d4cc', 0.55], ['#ffffff', 0.25], ['#b9b3a9', 0.2]], 2600), span: 0.6, mat: { roughness: 0.22, clearcoat: 0.4 } },
      black_granite: { tex: () => speckTex('#19191a', [['#3b3b3e', 0.6], ['#8d8a85', 0.3], ['#c4ad78', 0.1]], 5200), span: 0.6, mat: { roughness: 0.12, clearcoat: 0.8 } },
      oak_butcher: { tex: () => blockTex('#b98a5a'), span: 0.9, mat: { roughness: 0.5 } },
      concrete: { tex: () => concreteTex('#9a9893'), span: 1.2, mat: { roughness: 0.65 } },
    };
    const topDef = TOPS[look.countertop] || TOPS.white_quartz;
    const topTex = topDef.tex();
    const topCache = new Map();
    function topMat(w, d) {
      const k = `${w.toFixed(2)}x${d.toFixed(2)}`;
      if (!topCache.has(k)) { const t = topTex.clone(); t.repeat.set(w / topDef.span, d / topDef.span); t.needsUpdate = true; topCache.set(k, phys({ map: t, ...topDef.mat })); }
      return topCache.get(k);
    }

    // ─── Mesh helpers ───
    function box(w, hh, d, mat, x, y, z, parent) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(Math.max(w, 0.001), Math.max(hh, 0.001), Math.max(d, 0.001)), mat);
      m.position.set(x, y, z); parent.add(m); return m;
    }
    function cyl(rt, rb, hh, mat, x, y, z, parent, seg = 24) {
      const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, hh, seg), mat); m.position.set(x, y, z); parent.add(m); return m;
    }

    function handle(parent, x, y, z, orient, len = 0.16) {
      if (!handleMat) return;
      const lw = orient === 'v' ? 0.012 : len, lh = orient === 'v' ? len : 0.012, off = len / 2 - 0.015;
      box(lw, lh, 0.012, handleMat, x, y, z + 0.03, parent);
      if (orient === 'v') { box(0.01, 0.01, 0.028, handleMat, x, y - off, z + 0.014, parent); box(0.01, 0.01, 0.028, handleMat, x, y + off, z + 0.014, parent); }
      else { box(0.01, 0.01, 0.028, handleMat, x - off, y, z + 0.014, parent); box(0.01, 0.01, 0.028, handleMat, x + off, y, z + 0.014, parent); }
    }
    // One door or drawer front. hinge: 'L' / 'R' for doors, 'D' for drawers.
    function front(parent, x0, w, y0, hh, z, hinge, isWall, style) {
      const fw = w - 2 * GAP, fh = hh - 2 * GAP, cx = x0 + w / 2, cy = y0 + hh / 2, mat = doorMat;
      if (style === 'glass') {
        const st = 0.055;
        box(fw, st, DOOR_T, mat, cx, cy + fh / 2 - st / 2, z + DOOR_T / 2, parent); box(fw, st, DOOR_T, mat, cx, cy - fh / 2 + st / 2, z + DOOR_T / 2, parent);
        box(st, fh, DOOR_T, mat, cx - fw / 2 + st / 2, cy, z + DOOR_T / 2, parent); box(st, fh, DOOR_T, mat, cx + fw / 2 - st / 2, cy, z + DOOR_T / 2, parent);
        box(fw - 2 * st, fh - 2 * st, 0.004, M.glass, cx, cy, z + 0.008, parent).renderOrder = 2;
      } else if (style === 'shaker') {
        const st = Math.min(0.065, fw * 0.18);
        box(fw, fh, 0.012, mat, cx, cy, z + 0.006, parent);
        box(fw, st, DOOR_T + 0.002, mat, cx, cy + fh / 2 - st / 2, z + DOOR_T / 2, parent); box(fw, st, DOOR_T + 0.002, mat, cx, cy - fh / 2 + st / 2, z + DOOR_T / 2, parent);
        box(st, fh - 2 * st, DOOR_T + 0.002, mat, cx - fw / 2 + st / 2, cy, z + DOOR_T / 2, parent); box(st, fh - 2 * st, DOOR_T + 0.002, mat, cx + fw / 2 - st / 2, cy, z + DOOR_T / 2, parent);
      } else {
        box(fw, fh, DOOR_T, mat, cx, cy, z + DOOR_T / 2, parent);
        if (style === 'fluted' && hinge !== 'D') { const n = Math.floor(fw / 0.026); for (let i = 0; i < n; i++) cyl(0.009, 0.009, fh - 0.02, mat, cx - fw / 2 + 0.013 + i * (fw / n), cy, z + DOOR_T, parent, 8); }
      }
      const zf = z + DOOR_T;
      if (hinge === 'D') handle(parent, cx, cy + fh / 2 - 0.045, zf, 'h', Math.min(0.32, fw * 0.5));
      else handle(parent, hinge === 'L' ? cx + fw / 2 - 0.04 : cx - fw / 2 + 0.04, isWall ? cy - fh / 2 + 0.1 : cy + fh / 2 - 0.1, zf, 'v');
    }
    function fronts(parent, x0, w, y0, hh, z, layout, isWall, style) {
      const plain = style === 'fluted' ? 'slab' : style;  // drawers stay flat
      if (layout === 'door1') front(parent, x0, w, y0, hh, z, 'R', isWall, style);
      else if (layout === 'door2') { front(parent, x0, w / 2, y0, hh, z, 'L', isWall, style); front(parent, x0 + w / 2, w / 2, y0, hh, z, 'R', isWall, style); }
      else if (layout === 'drawer3') { const a = hh * 0.24, b = (hh - a) / 2; front(parent, x0, w, y0 + hh - a, a, z, 'D', false, plain); front(parent, x0, w, y0 + b, b, z, 'D', false, plain); front(parent, x0, w, y0, b, z, 'D', false, plain); }
      else if (layout === 'drawer_door') { const a = hh * 0.22; front(parent, x0, w, y0 + hh - a, a, z, 'D', false, plain); fronts(parent, x0, w, y0, hh - a, z, w > 0.5 ? 'door2' : 'door1', false, style); }
    }

    // ─── Whole units ───
    const doorStyle = DOOR[look.style];
    const gola = h.kind === 'gola';
    let count = 0;
    function base(parent, u, counterMm) {
      const x0 = u.x / 1000, w = u.width / 1000, d = u.depth / 1000, counter = counterMm / 1000;
      const carc = counter - PLINTH - TOP, fz = d - 0.01, fh = gola ? carc - 0.035 : carc;
      if (u.kind === 'fridge') return fridge(parent, x0, w);
      box(w, PLINTH, d - 0.06, M.plinth, x0 + w / 2, PLINTH / 2, (d - 0.06) / 2, parent);
      box(w - 0.002, carc, d - 0.01, carcMat, x0 + w / 2, PLINTH + carc / 2, (d - 0.01) / 2, parent);
      if (gola) box(w, 0.035, 0.03, M.darkGap, x0 + w / 2, PLINTH + carc - 0.0175, d - 0.012, parent);
      if (u.kind === 'filler') { box(w - 2 * GAP, fh, DOOR_T, doorMat, x0 + w / 2, PLINTH + fh / 2, fz + DOOR_T / 2, parent); return; }
      if (u.kind === 'corner') {
        // The blind part sits behind the next wall's cabinets; only the rest gets a door.
        const open = Math.max(0.3, w - d);
        fronts(parent, x0, open, PLINTH, fh, fz, open > 0.5 ? 'door2' : 'door1', false, doorStyle);
        box(w - open, fh, DOOR_T, doorMat, x0 + open + (w - open) / 2, PLINTH + fh / 2, fz + DOOR_T / 2, parent);
        return;
      }
      if (u.kind === 'sink') { fronts(parent, x0, w, PLINTH, fh, fz, w > 0.5 ? 'door2' : 'door1', false, doorStyle); return; }
      if (u.kind === 'hob') { fronts(parent, x0, w, PLINTH, fh, fz, 'drawer3', false, doorStyle); hob(parent, x0 + w / 2, d / 2, counter); return; }
      const k = count++ % 3;
      fronts(parent, x0, w, PLINTH, fh, fz, w <= 0.6 && k === 1 ? 'drawer3' : w < 0.45 ? 'door1' : k === 2 ? 'drawer_door' : 'door2', false, doorStyle);
    }
    function upper(parent, u, counterMm, ceilingMm) {
      const x0 = u.x / 1000, w = u.width / 1000, d = u.depth / 1000, y0 = u.bottom / 1000, hh = u.height / 1000;
      if (u.kind === 'hood') return hood(parent, x0 + w / 2, counterMm / 1000, Math.max(y0 + hh, (ceilingMm || 0) / 1000));
      box(w - 0.002, hh, d, carcMat, x0 + w / 2, y0 + hh / 2, d / 2, parent);
      box(0.016, hh, d, doorMat, x0 + 0.008, y0 + hh / 2, d / 2, parent); box(0.016, hh, d, doorMat, x0 + w - 0.008, y0 + hh / 2, d / 2, parent);
      box(w - 0.002, 0.016, d, doorMat, x0 + w / 2, y0 + 0.008, d / 2, parent);
      if (u.kind === 'filler') { box(w - 2 * GAP, hh, DOOR_T, doorMat, x0 + w / 2, y0 + hh / 2, d + DOOR_T / 2, parent); return; }
      fronts(parent, x0, w, y0, hh, d, w > 0.5 ? 'door2' : 'door1', true, look.style === 'glass_display' ? 'glass' : doorStyle);
    }

    // Worktop over each run of base cabinets, with a cut-out, bowl and tap at each sink.
    function worktop(parent, units, counterMm) {
      const counter = counterMm / 1000, y = counter - TOP / 2;
      const segs = [];
      units.filter(u => u.kind !== 'fridge').forEach(u => {
        const a = u.x / 1000, b = (u.x + u.width) / 1000, d = u.depth / 1000;
        const last = segs[segs.length - 1];
        if (last && Math.abs(last.b - a) < 0.002) { last.b = b; last.d = Math.max(last.d, d); last.units.push(u); }
        else segs.push({ a, b, d, units: [u] });
      });
      segs.forEach(s => {
        const z1 = s.d + 0.02;
        const piece = (a, b, za, zb) => { if (b - a < 0.002 || zb - za < 0.002) return; box(b - a, TOP, zb - za, topMat(b - a, zb - za), (a + b) / 2, y, (za + zb) / 2, parent); };
        let cur = s.a;
        s.units.filter(u => u.kind === 'sink').forEach(u => {
          const c = (u.x + u.width / 2) / 1000, sw = Math.min(u.width / 1000 - 0.12, 0.6), ha = c - sw / 2, hb = c + sw / 2;
          const sz0 = 0.1, sz1 = sz0 + 0.42;
          piece(cur, ha, 0, z1); piece(ha, hb, 0, sz0); piece(ha, hb, sz1, z1); cur = hb;
          sinkBowl(parent, ha, hb, sz0, sz1, 0.21, counter);
          tap(parent, c, sz0 - 0.05, counter);
        });
        piece(cur, s.b, 0, z1);
      });
    }
    function sinkBowl(parent, x0, x1, z0, z1, depth, counter) {
      const w = x1 - x0, d = z1 - z0, cx = (x0 + x1) / 2, cz = (z0 + z1) / 2, yb = counter - depth;
      box(w, 0.004, d, M.sinkSteel, cx, yb, cz, parent);
      box(w, depth, 0.004, M.sinkSteel, cx, yb + depth / 2, z0, parent); box(w, depth, 0.004, M.sinkSteel, cx, yb + depth / 2, z1, parent);
      box(0.004, depth, d, M.sinkSteel, x0, yb + depth / 2, cz, parent); box(0.004, depth, d, M.sinkSteel, x1, yb + depth / 2, cz, parent);
      cyl(0.035, 0.035, 0.006, M.steel, cx, yb + 0.004, cz, parent, 20);
    }
    function tap(parent, x, z, counter) {
      cyl(0.022, 0.026, 0.05, M.chrome, x, counter + 0.025, z, parent, 20);
      cyl(0.013, 0.013, 0.3, M.chrome, x, counter + 0.2, z, parent, 16);
      const arc = new THREE.Mesh(new THREE.TorusGeometry(0.085, 0.013, 12, 24, Math.PI), M.chrome);
      arc.position.set(x, counter + 0.35, z + 0.085); arc.rotation.y = Math.PI / 2; parent.add(arc);
      cyl(0.016, 0.013, 0.05, M.chrome, x, counter + 0.33, z + 0.17, parent, 16);
    }
    function burner(parent, x, z, r, counter) {
      cyl(r * 0.95, r, 0.018, M.castIron, x, counter + 0.017, z, parent, 28);
      const ring = new THREE.Mesh(new THREE.TorusGeometry(r * 1.55, 0.006, 6, 32), M.castIron);
      ring.rotation.x = Math.PI / 2; ring.position.set(x, counter + 0.045, z); parent.add(ring);
      for (let i = 0; i < 5; i++) { const a = (i / 5) * Math.PI * 2; box(r, 0.01, 0.008, M.castIron, x + Math.cos(a) * r * 1.2, counter + 0.048, z + Math.sin(a) * r * 1.2, parent).rotation.y = -a; }
    }
    function hob(parent, cx, cz, counter) {  // gas on black glass, the usual Malaysian hob
      const w = 0.76, d = 0.45;
      box(w, 0.008, d, M.blackGlass, cx, counter + 0.004, cz, parent);
      burner(parent, cx - w * 0.24, cz - 0.02, 0.07, counter); burner(parent, cx + w * 0.24, cz - 0.02, 0.05, counter);
      for (const k of [-0.07, 0.07]) cyl(0.02, 0.022, 0.025, M.steel, cx + k, counter + 0.02, cz + d / 2 - 0.05, parent, 20);
    }
    function hood(parent, cx, counter, top) {
      const y0 = counter + 0.68, hw = 0.9, hd = 0.5;
      box(hw, 0.05, hd, M.steel, cx, y0 + 0.025, hd / 2, parent);
      const geo = new THREE.CylinderGeometry(0.35 / Math.SQRT2, 1 / Math.SQRT2, 1, 4, 1); geo.rotateY(Math.PI / 4);
      const fr = new THREE.Mesh(geo, M.steel); fr.scale.set(hw, 0.24, hd); fr.position.set(cx, y0 + 0.17, hd / 2); parent.add(fr);
      if (top > y0 + 0.3) box(0.3, top - (y0 + 0.29), 0.26, M.steel, cx, (top + y0 + 0.29) / 2, 0.14, parent);
      box(hw - 0.1, 0.004, hd - 0.08, M.darkGap, cx, y0 - 0.001, hd / 2, parent);
    }
    function fridge(parent, x0, w) {
      const hh = 1.8, d = 0.68, cx = x0 + w / 2, m = M.fridge;
      box(w - 0.01, hh - 0.02, d - 0.04, m, cx, 0.02 + (hh - 0.02) / 2, (d - 0.04) / 2, parent);
      const zf = d - 0.04 + 0.025, split = 0.02 + hh * 0.7;
      box(w - 0.02, split - 0.04, 0.05, m, cx, 0.02 + (split - 0.02) / 2, zf, parent);
      box(w - 0.02, hh - split - 0.02, 0.05, m, cx, split + (hh - split) / 2, zf, parent);
      box(0.016, 0.45, 0.02, M.steel, cx - w / 2 + 0.06, split - 0.3, zf + 0.04, parent);
      box(0.016, 0.2, 0.02, M.steel, cx - w / 2 + 0.06, split + 0.15, zf + 0.04, parent);
    }

    // A wall's whole set: base row, worktop, wall row.
    // ceilingMm: the hood chimney goes up to it.
    function wall(parent, res, counterMm, ceilingMm) {
      count = 0;
      res.base.forEach(u => base(parent, u, counterMm));
      worktop(parent, res.base, counterMm);
      res.upper.forEach(u => upper(parent, u, counterMm, ceilingMm));
    }
    return { wall, base, upper, worktop, look };
  }

  // A soft studio light to reflect in metal and gloss (like three's RoomEnvironment).
  function studioEnvironment(THREE, renderer) {
    const env = new THREE.Scene();
    const roomMat = new THREE.MeshStandardMaterial({ color: '#ffffff', side: THREE.BackSide });
    const room = new THREE.Mesh(new THREE.BoxGeometry(10, 6, 10), roomMat); room.position.y = 2; env.add(room);
    const lamp = (w, hh, x, y, z, k) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(w, hh), new THREE.MeshBasicMaterial({ color: new THREE.Color(1, 1, 1).multiplyScalar(k), side: THREE.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 1, 0); env.add(m); };
    lamp(4, 2, 0, 4.9, 0, 4); lamp(2, 3, 4.9, 2, 0, 2); lamp(2, 3, -4.9, 2, 1, 1.5); lamp(3, 2, 0, 2, 4.9, 1.2);
    env.add(new THREE.HemisphereLight('#ffffff', '#888888', 1));
    const pm = new THREE.PMREMGenerator(renderer);
    const tex = pm.fromScene(env, 0.04).texture;
    pm.dispose();
    return tex;
  }

  const api = { create, studioEnvironment, FINISH, DOOR, HANDLE, DEFAULT_LOOK };
  if (typeof module !== 'undefined') module.exports = api; else root.KitchenParts = api;
})(typeof window !== 'undefined' ? window : globalThis);
