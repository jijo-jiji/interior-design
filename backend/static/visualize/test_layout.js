// Checks for layout.js. Run: node backend/static/visualize/test_layout.js
const { plan, fill } = require('./layout.js');
let failed = 0;
const ok = (cond, msg) => { console.log((cond ? 'PASS ' : 'FAIL ') + msg); if (!cond) failed++; };
const sum = units => units.reduce((t, u) => t + u.width, 0);
const gaps = units => units.slice(1).filter((u, i) => u.x !== units[i].x + units[i].width).length;
const overlaps = units => units.slice(1).filter((u, i) => u.x < units[i].x + units[i].width).length;
const unit = (kind, x, width) => ({ kind, x, width });

// Filling a gap
const f = fill(0, 2437, 900, unit);
ok(sum(f) === 2437 && f.filter(u => u.kind === 'filler').every(u => u.width < 50), 'fill covers 2437 exactly, filler under 50');
ok(f.filter(u => u.kind === 'cabinet').every(u => u.width % 50 === 0 && u.width >= 300 && u.width <= 900), 'cabinets in 50 mm steps, 300–900');
ok(fill(0, 250, 900, unit)[0].kind === 'filler', 'a 250 gap is a filler');
ok(fill(0, 900, 900, unit).length === 1, '900 is one cabinet');

// One straight wall with a drain and hood vent
const one = { walls: [{ name: 'Wall A', length: 3600, height: 2700, windows: [], items: [
  { type: 'drain', from_left: 800, from_floor: 300 },
  { type: 'hood_vent', from_left: 2700, from_floor: 2000 },
  { type: 'socket', from_left: 1500, from_floor: 300 },
] }] };
let r = plan(one, {});
let b = r.walls[0].base;
ok(sum(b) === 3600 && gaps(b) === 0 && overlaps(b) === 0, 'base run fills the wall with no gaps or overlaps');
const sink = b.find(u => u.kind === 'sink'), hob = b.find(u => u.kind === 'hob');
ok(sink && sink.x <= 800 && sink.x + sink.width >= 800, 'sink sits over the drain');
ok(hob && hob.x <= 2700 && hob.x + hob.width >= 2700, 'hob sits under the hood vent');
ok(r.walls[0].upper.some(u => u.kind === 'hood' && u.x === hob.x), 'hood above the hob');
ok(r.warnings.some(w => w.includes('Socket') && w.includes('behind a base')), 'socket behind a base cabinet is flagged');

// Window low enough to block base cabinets, and a window in the wall cabinet band
const win = { walls: [{ name: 'Wall A', length: 3000, height: 2700, windows: [{ from_left: 1000, width: 1000, sill: 1000, height: 1200 }], items: [] }] };
r = plan(win, {});
ok(r.walls[0].base.length && sum(r.walls[0].base) === 3000, 'window above the worktop leaves base cabinets');
ok(!r.walls[0].upper.some(u => u.x < 2000 && u.x + u.width > 1000), 'no wall cabinet over the window');
win.walls[0].windows[0].sill = 600;
r = plan(win, {});
ok(!r.walls[0].base.some(u => u.x < 2000 && u.x + u.width > 1000), 'low window: no base cabinet under it');
ok(r.warnings.some(w => w.includes('below the worktop')), 'low window is explained');

// Door on the wall
const door = { walls: [{ name: 'Wall A', length: 3000, height: 2700, windows: [], items: [{ type: 'door', from_left: 2100, width: 900 }] }] };
r = plan(door, {});
ok(!r.walls[0].base.some(u => u.x + u.width > 2100) && !r.walls[0].upper.some(u => u.x + u.width > 2100), 'nothing in the door opening');

// L-shape: corner cabinet on A, B starts after A's depth
const L = { walls: [
  { name: 'Wall A', length: 3000, height: 2700, windows: [], items: [] },
  { name: 'Wall B', length: 2400, height: 2700, windows: [], items: [] },
] };
r = plan(L, {});
const a = r.walls[0].base, bb = r.walls[1].base;
ok(a[a.length - 1].kind === 'corner' && a[a.length - 1].x + a[a.length - 1].width === 3000, 'corner cabinet at the end of wall A');
ok(bb[0].x === 600 && sum(bb) === 1800, 'wall B base starts 600 in (behind A\'s cabinets)');
ok(r.walls[1].upper[0].x === 350, 'wall B wall cabinets start 350 in');
ok(r.summary.worktop_mm === 4800, 'worktop length counted once at the corner (4800)');

// The same L going round to the left: the corner is at A's left end and B's right end
r = plan({ ...L, turn: 'left' }, {});
const la = r.walls[0].base, lb = r.walls[1].base;
ok(la[0].kind === 'corner' && la[0].x === 0, 'going left: corner cabinet at the left end of wall A');
ok(lb[0].x === 0 && lb[lb.length - 1].x + lb[lb.length - 1].width === 1800 && sum(lb) === 1800,
  'going left: wall B base stops 600 before its right end (in front of A\'s cabinets)');
ok(r.walls[1].upper.every(u => u.x + u.width <= 2050), 'going left: wall B wall cabinets stop 350 before its right end');
ok(r.summary.worktop_mm === 4800, 'going left: worktop length the same (4800)');

// Turning off base cabinets on wall A moves wall B's start back to the corner
r = plan(L, { walls: [{ base: false }, {}] });
ok(r.walls[0].base.length === 0 && r.walls[1].base[0].x === 0, 'no base on A: B starts at the corner');

// Fridge at the left end
r = plan(L, { walls: [{ fridge: 'left' }, {}] });
ok(r.walls[0].base[0].kind === 'fridge' && r.walls[0].base[0].width === 750, 'fridge space at the left end');
ok(!r.walls[0].upper.some(u => u.x < 750), 'no wall cabinet above the fridge');

// Low beam caps wall cabinets
const beam = { walls: [{ name: 'Wall A', length: 2400, height: 2700, windows: [], items: [{ type: 'beam', from_floor: 2000 }] }] };
r = plan(beam, {});
ok(r.walls[0].upper.every(u => u.height === 500), 'beam at 2000 cuts wall cabinets to 500 high');
beam.walls[0].items[0].from_floor = 1650;
r = plan(beam, {});
ok(r.walls[0].upper.length === 0 && r.warnings.some(w => w.includes('beam')), 'beam too low: no wall cabinets, warned');

// Low ceiling
r = plan({ walls: [{ name: 'Wall A', length: 2000, height: 1600, windows: [], items: [] }] }, {});
ok(r.walls[0].upper.length === 0 && r.warnings.some(w => w.includes('ceiling')), 'low ceiling: no wall cabinets, warned');

// Empty or half-filled measurements don't crash
r = plan({ walls: [{ name: 'Wall A', length: null, height: null, windows: [{}], items: [{ type: 'pipe' }] }] }, {});
ok(r.walls[0].base.length === 0, 'wall with no length: nothing placed, no crash');
r = plan({ walls: [{ name: 'Wall A', length: 500, height: 2700, windows: [], items: [{ type: 'drain', from_left: 250 }] }] }, {});
ok(r.warnings.some(w => w.includes('no room for a sink')), 'drain on a 500 wall: no sink, warned');

// U-shape with drain near a corner
const U = { walls: [
  { name: 'Wall A', length: 2400, height: 2700, windows: [], items: [] },
  { name: 'Wall B', length: 3000, height: 2700, windows: [], items: [{ type: 'drain', from_left: 700 }] },
  { name: 'Wall C', length: 2400, height: 2700, windows: [], items: [] },
] };
r = plan(U, {});
r.walls.forEach(w => ok(overlaps(w.base) === 0 && gaps(w.base) === 0, `${w.name}: base run has no gaps or overlaps`));
const s2 = r.walls[1].base.find(u => u.kind === 'sink');
ok(s2 && s2.x >= 600 && s2.x <= 700 && s2.x + s2.width >= 700, 'sink near the corner stays clear of wall A\'s cabinets');

console.log(failed ? `\n${failed} FAILED` : '\nAll passed');
process.exit(failed ? 1 : 0);
