// Places cabinets on the walls measured on site. Pure functions, no drawing:
// measure.html draws the result and test_layout.js checks it.
// All sizes in mm. x runs along a wall from its left corner.
(function (root) {
  const DEFAULTS = {
    counter: 870,       // floor to top of the worktop
    base_depth: 600,
    wall_bottom: 1500,  // floor to bottom of the wall cabinets
    wall_height: 700,
    wall_depth: 350,
    max_width: 900,     // widest single cabinet
    sink_width: 900,
    hob_width: 900,
    fridge_width: 750,
    corner_width: 900,  // blind corner cabinet where two runs meet
  };
  const MIN_CAB = 300;   // narrower than this becomes a filler panel
  const STEP = 50;       // cabinet widths come in 50 mm steps
  const CENTRED = new Set(['pipe', 'drain', 'socket', 'switch', 'gas', 'hood_vent']);
  const NAMES = { pipe: 'Water pipe', drain: 'Drain', socket: 'Socket', switch: 'Switch', gas: 'Gas point',
    hood_vent: 'Hood vent', water_heater: 'Water heater', beam: 'Beam', column: 'Column', door: 'Door', other: 'Item' };
  const DEFAULT_SIZE = { water_heater: [350, 550], column: [300, null], door: [900, 2100], other: [100, 100] };

  const num = v => (v === null || v === undefined || v === '' || isNaN(v)) ? null : Number(v);
  const round = v => Math.round(v);

  function wallOpts(layout, i) {
    const w = (layout && layout.walls && layout.walls[i]) || {};
    return { base: w.base !== false, upper: w.upper !== false, fridge: ['left', 'right'].includes(w.fridge) ? w.fridge : 'none' };
  }

  // Where an item sits along the wall and up from the floor: [x0, x1, y0, y1].
  function extent(it, L, H) {
    const [dw, dh] = DEFAULT_SIZE[it.type] || [CENTRED.has(it.type) ? 50 : 100, 100];
    let w = num(it.width) ?? dw, h = num(it.height) ?? dh;
    let x = num(it.from_left), y = num(it.from_floor) ?? 0;
    if (it.type === 'beam') { if (num(it.width) === null || x === null) { x = 0; w = L; } h = num(it.height) ?? 300; }
    if (it.type === 'column') { y = 0; h = H; }
    if (it.type === 'door') { y = 0; h = num(it.height) ?? 2100; }
    if (x === null) return null;
    if (CENTRED.has(it.type)) { x -= w / 2; y -= h / 2; }
    return [x, x + w, y, y + h];
  }
  const centre = it => num(it.from_left);

  // Take blocked intervals out of [a, b]; what's left are the free pieces.
  function freePieces(a, b, blocked) {
    const bl = blocked.map(([s, e]) => [Math.max(a, s), Math.min(b, e)]).filter(([s, e]) => e > s).sort((p, q) => p[0] - q[0]);
    const out = []; let x = a;
    bl.forEach(([s, e]) => { if (s > x) out.push([x, s]); x = Math.max(x, e); });
    if (b > x) out.push([x, b]);
    return out;
  }

  // Fill a free piece with as few, as equal cabinets as possible in 50 mm steps.
  // What's left over (under 50 mm) becomes a filler panel at the far end.
  function fill(a, b, max, unit) {
    const g = b - a, out = [];
    if (g < 5) return out;
    if (g < MIN_CAB) return [unit('filler', a, g)];
    const n = Math.ceil(g / max);
    const w = Math.floor(g / n / STEP) * STEP;
    let extra = Math.floor((g - n * w) / STEP), x = a;
    for (let i = 0; i < n; i++) {
      const wi = w + (extra-- > 0 ? STEP : 0);
      out.push(unit('cabinet', x, wi)); x += wi;
    }
    if (b - x >= 1) out.push(unit('filler', x, b - x));
    return out;
  }

  // A fixed cabinet (sink, hob) centred on a point, moved so it stays inside
  // its free piece and doesn't leave a sliver too narrow for a cabinet.
  function placeFixed(cx, width, pieces, keepInside) {
    const piece = pieces.find(([s, e]) => cx >= s && cx <= e);
    if (!piece) return null;
    const [s, e] = piece;
    if (e - s < Math.min(width, 600)) return null;
    width = Math.min(width, e - s);
    let x = Math.min(Math.max(cx - width / 2, s), e - width);
    // Snap to an end if the gap there would be too small, as long as the
    // point (drain, vent) is still over the cabinet.
    const left = x - s, right = e - (x + width);
    if (left > 0 && left < MIN_CAB && cx - s <= width - keepInside) x = s;
    else if (right > 0 && right < MIN_CAB && e - cx <= width - keepInside) x = e - width;
    return [round(x), round(width)];
  }

  function plan(measure, layout) {
    const S = Object.assign({}, DEFAULTS, (layout && layout.settings) || {});
    Object.keys(DEFAULTS).forEach(k => { S[k] = num(S[k]) ?? DEFAULTS[k]; });
    const walls = (measure && measure.walls) || [];
    const warnings = [], result = [];
    const opts = walls.map((_, i) => wallOpts(layout, i));
    const has = i => i >= 0 && i < walls.length && num(walls[i].length);
    // Going round to the left (measure.turn), each wall's corner with the last one
    // is at its right end and with the next one at its left end; going right
    // (the default) the other way about. x still runs from each wall's left end.
    const left = measure && measure.turn === 'left';

    walls.forEach((w, i) => {
      const L = num(w.length), H = num(w.height) ?? 2700, o = opts[i];
      const name = w.name || `Wall ${String.fromCharCode(65 + i)}`;
      const res = { name, base: [], upper: [] };
      result.push(res);
      if (!L) return;
      const items = (w.items || []).map(it => ({ it, ex: extent(it, L, H) })).filter(r => r.ex);
      const windows = (w.windows || []).filter(win => num(win.width) && num(win.from_left) !== null)
        .map(win => ({ win, x0: num(win.from_left), x1: num(win.from_left) + num(win.width), y0: num(win.sill) ?? 0, y1: (num(win.sill) ?? 0) + (num(win.height) ?? 0) }));
      const at = x => `${round(x)} mm from the left`;
      const mk = (row, depth, bottom, height) => (kind, x, width) => ({ kind, x: round(x), width: round(width), bottom, height, depth, row });

      // ─── Base cabinets (on the floor, under the worktop) ───
      let sink = null, hob = null;
      if (o.base) {
        const unit = mk('base', S.base_depth, 0, S.counter);
        const intoLast = has(i - 1) && opts[i - 1].base ? S.base_depth : 0;  // the last wall's run fills this corner
        const start = left ? 0 : intoLast;
        const end = left ? L - intoLast : L;
        const blocked = [];
        const fixed = [];
        windows.forEach((r, k) => {
          if (r.y0 < S.counter) { blocked.push([r.x0, r.x1]); warnings.push(`${name}: window ${k + 1} comes down below the worktop, so there are no base cabinets under it.`); }
        });
        items.forEach(({ it, ex }) => {
          const solid = ['door', 'column'].includes(it.type) || (['water_heater', 'other'].includes(it.type) && (num(it.out) ?? 1) > 0);
          if (solid && ex[2] < S.counter) blocked.push([ex[0], ex[1]]);
        });
        if (o.fridge !== 'none') {
          const fx = o.fridge === 'left' ? start : end - S.fridge_width;
          const f = freePieces(fx, fx + S.fridge_width, blocked);
          if (f.length === 1 && f[0][1] - f[0][0] >= S.fridge_width - 1) {
            fixed.push({ kind: 'fridge', x: fx, width: S.fridge_width, bottom: 0, height: 1800, depth: 700, row: 'base' });
            blocked.push([fx, fx + S.fridge_width]);
          } else warnings.push(`${name}: no clear ${S.fridge_width} mm for the fridge at the ${o.fridge} end.`);
        }
        // Blind corner cabinet where the next wall's run meets this one.
        if (has(i + 1) && opts[i + 1].base) {
          const c0 = left ? start : end - S.corner_width;
          const f = freePieces(c0, c0 + S.corner_width, blocked);
          if (f.length === 1 && f[0][1] - f[0][0] >= S.corner_width - 1) {
            fixed.push(unit('corner', c0, S.corner_width));
            blocked.push([c0, c0 + S.corner_width]);
          }
        }
        let pieces = freePieces(start, end, blocked);
        const drain = items.find(r => r.it.type === 'drain') || items.find(r => r.it.type === 'pipe');
        if (drain) {
          const p = placeFixed(centre(drain.it), S.sink_width, pieces, 100);
          if (p) { sink = unit('sink', p[0], p[1]); fixed.push(sink); blocked.push([p[0], p[0] + p[1]]); pieces = freePieces(start, end, blocked); }
          else warnings.push(`${name}: the ${NAMES[drain.it.type].toLowerCase()} at ${at(centre(drain.it))} has no room for a sink cabinet.`);
        }
        const heat = items.find(r => r.it.type === 'hood_vent') || items.find(r => r.it.type === 'gas');
        if (heat) {
          const p = placeFixed(centre(heat.it), S.hob_width, pieces, 150);
          if (p) {
            hob = unit('hob', p[0], p[1]); fixed.push(hob); blocked.push([p[0], p[0] + p[1]]); pieces = freePieces(start, end, blocked);
            const off = Math.abs(p[0] + p[1] / 2 - centre(heat.it));
            if (heat.it.type === 'hood_vent' && off > 150) warnings.push(`${name}: the hob had to sit ${round(off)} mm off the hood vent to fit, so the hood duct needs a bend.`);
          }
          else warnings.push(`${name}: no room for the hob cabinet at the ${NAMES[heat.it.type].toLowerCase()} (${at(centre(heat.it))}).`);
        }
        pieces.forEach(([a, b]) => fixed.push(...fill(a, b, S.max_width, unit)));
        res.base = fixed.sort((p, q) => p.x - q.x);
      }

      // ─── Wall cabinets (hung above the worktop) ───
      if (o.upper) {
        const top = Math.min(S.wall_bottom + S.wall_height, H);
        if (top - S.wall_bottom < 250) {
          warnings.push(`${name}: the ceiling is too low for wall cabinets above ${S.wall_bottom} mm.`);
        } else {
          const intoLast = has(i - 1) && opts[i - 1].upper ? S.wall_depth : 0;
          const start = left ? 0 : intoLast, end = left ? L - intoLast : L;
          const blocked = [];
          windows.forEach(r => { if (r.y0 < top && r.y1 > S.wall_bottom) blocked.push([r.x0, r.x1]); });
          items.forEach(({ it, ex }) => {
            if (['door', 'column', 'water_heater', 'other'].includes(it.type) && ex[2] < top && ex[3] > S.wall_bottom) blocked.push([ex[0], ex[1]]);
          });
          if (o.fridge !== 'none' && res.base.some(u => u.kind === 'fridge')) {
            const f = res.base.find(u => u.kind === 'fridge'); blocked.push([f.x, f.x + f.width]);
          }
          const units = [];
          if (hob) { units.push({ kind: 'hood', x: hob.x, width: hob.width, bottom: S.wall_bottom + 150, height: top - S.wall_bottom - 150, depth: 450, row: 'upper' }); blocked.push([hob.x, hob.x + hob.width]); }
          const beams = items.filter(r => r.it.type === 'beam' && r.ex[2] < top);
          const unit = (kind, x, width) => {
            let h = top - S.wall_bottom;
            beams.forEach(({ ex }) => { if (ex[0] < x + width && ex[1] > x) h = Math.min(h, ex[2] - S.wall_bottom); });
            return { kind, x: round(x), width: round(width), bottom: S.wall_bottom, height: round(h), depth: S.wall_depth, row: 'upper' };
          };
          freePieces(start, end, blocked).forEach(([a, b]) => units.push(...fill(a, b, S.max_width, unit)));
          const low = units.filter(u => u.height < 250);
          if (low.length) warnings.push(`${name}: a beam is too low for wall cabinets in places, so those are left out.`);
          res.upper = units.filter(u => u.height >= 250).sort((p, q) => p.x - q.x);
        }
      }

      // ─── Things the cabinets now hide or miss ───
      items.forEach(({ it, ex }) => {
        const cx = (ex[0] + ex[1]) / 2, cy = (ex[2] + ex[3]) / 2, label = it.label || NAMES[it.type];
        if (it.type === 'socket' || it.type === 'switch') {
          const behind = [...res.base, ...res.upper].find(u => u.kind !== 'filler' && cx > u.x && cx < u.x + u.width && cy > u.bottom && cy < u.bottom + u.height);
          if (behind) warnings.push(`${name}: ${label} at ${at(cx)}, ${round(cy)} mm high, ends up behind a ${behind.row === 'base' ? 'base' : 'wall'} cabinet. Move it, or cut a hole in the cabinet back.`);
        }
        if (it.type === 'pipe' && sink && (cx < sink.x - 300 || cx > sink.x + sink.width + 300)) {
          warnings.push(`${name}: the water pipe at ${at(cx)} is far from the sink; the plumber will need to extend it.`);
        }
        if (it.type === 'gas' && hob && (cx < hob.x - 600 || cx > hob.x + hob.width + 600)) {
          warnings.push(`${name}: the gas point at ${at(cx)} is far from the hob.`);
        }
      });
    });

    if (!result.some(r => r.base.some(u => u.kind === 'sink'))) {
      const anyBase = result.some(r => r.base.length);
      if (anyBase) warnings.push('No drain or water pipe measured, so no sink cabinet was placed.');
    }
    return { settings: S, walls: result, warnings, summary: summarise(result) };
  }

  function summarise(walls) {
    const s = { base: 0, upper: 0, sink: 0, hob: 0, corner: 0, filler: 0, worktop_mm: 0 };
    walls.forEach(w => {
      w.base.forEach(u => {
        if (u.kind === 'filler') s.filler++;
        else if (u.kind !== 'fridge') { s.base++; if (s[u.kind] !== undefined && u.kind !== 'cabinet') s[u.kind]++; }
        if (u.kind !== 'fridge') s.worktop_mm += u.width;
      });
      w.upper.forEach(u => { if (u.kind === 'filler') s.filler++; else if (u.kind !== 'hood') s.upper++; });
    });
    return s;
  }

  const api = { plan, DEFAULTS, freePieces, fill };
  if (typeof module !== 'undefined') module.exports = api; else root.CabinetLayout = api;
})(typeof window !== 'undefined' ? window : globalThis);
