// Star positions come from the d3-celestial catalogue (BSD-3, (c) Olaf Frohn).
import S from './nye-stars.json'

import { liveLights } from './nye-light';
export function createSky(canvas, { lat = -33.87, lon = 151.21, azimuth = 140 } = {}) {
  const cfg = { lat, lon, azimuth };
  const D = Math.PI / 180;
  const make = () => document.createElement('canvas');
  const view = canvas, base = make(), land = make();
  const ctx = view.getContext('2d'), b = base.getContext('2d'), m = land.getContext('2d');
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  let W, H, dpr, f, c, horizon, lst, live = [], raf, drawn, painted = 0;

  function rng(seed) { return () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646; }
  function hash(x, y, z) { const s = Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453; return s - Math.floor(s); }
  function noise(x, y, z) {
    const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z);
    const u = x - i, v = y - j, w = z - k;
    const s = t => t * t * (3 - 2 * t), L = (p, q, t) => p + (q - p) * t;
    const q = (dz) => L(L(hash(i, j, k + dz), hash(i + 1, j, k + dz), s(u)), L(hash(i, j + 1, k + dz), hash(i + 1, j + 1, k + dz), s(u)), s(v));
    return L(q(0), q(1), s(w));
  }
  const fbm = (x, y, z) => noise(x, y, z) * 0.55 + noise(x * 2.1, y * 2.1, z * 2.1) * 0.3 + noise(x * 4.3, y * 4.3, z * 4.3) * 0.15;

  function sidereal(date) {
    const days = date.getTime() / 86400000 + 2440587.5 - 2451545;
    return ((280.46061837 + 360.98564736629 * days + cfg.lon) % 360 + 360) % 360;
  }
  function horizontal(ra, dec) {
    const h = (lst - ra) * D, d = dec * D, p = cfg.lat * D;
    const alt = Math.asin(Math.sin(d) * Math.sin(p) + Math.cos(d) * Math.cos(p) * Math.cos(h));
    const az = Math.atan2(-Math.cos(d) * Math.sin(h), Math.sin(d) * Math.cos(p) - Math.cos(d) * Math.cos(h) * Math.sin(p));
    return [alt, az];
  }
  function project(alt, az) {
    const a = az - cfg.azimuth * D;
    const den = 1 + Math.sin(c) * Math.sin(alt) + Math.cos(c) * Math.cos(alt) * Math.cos(a);
    if (den < 0.35) return null;
    const k = 2 * f / den;
    return [W / 2 + k * Math.cos(alt) * Math.sin(a), H / 2 - k * (Math.cos(c) * Math.sin(alt) - Math.sin(c) * Math.cos(alt) * Math.cos(a))];
  }
  function unproject(x, y) {
    const X = (x - W / 2) / (2 * f), Y = (H / 2 - y) / (2 * f), r = Math.hypot(X, Y) || 1e-9, t = 2 * Math.atan(r);
    const alt = Math.asin(Math.cos(t) * Math.sin(c) + Y * Math.sin(t) * Math.cos(c) / r);
    const az = cfg.azimuth * D + Math.atan2(X * Math.sin(t), r * Math.cos(c) * Math.cos(t) - Y * Math.sin(c) * Math.sin(t));
    return [alt, az];
  }
  const eq = (ra, dec) => [Math.cos(dec * D) * Math.cos(ra * D), Math.cos(dec * D) * Math.sin(ra * D), Math.sin(dec * D)];
  const dot = (p, q) => p[0] * q[0] + p[1] * q[1] + p[2] * q[2];
  const GC = eq(266.405, -28.936), NGP = eq(192.859, 27.128);
  const GY = [NGP[1] * GC[2] - NGP[2] * GC[1], NGP[2] * GC[0] - NGP[0] * GC[2], NGP[0] * GC[1] - NGP[1] * GC[0]];
  const galactic = v => [Math.atan2(dot(v, GY), dot(v, GC)) / D, Math.asin(dot(v, NGP)) / D];
  const LMC = eq(80.9, -69.76), SMC = eq(13.16, -72.8);
  const g = x => Math.exp(-x * x);

  function milkyWay(v) {
    const [l, bb] = galactic(v);
    const n = fbm(v[0] * 9, v[1] * 9, v[2] * 9), n2 = fbm(v[0] * 24 + 7, v[1] * 24, v[2] * 24);
    let I = g(bb / (6 + 4 * g(l / 40))) * (0.28 + 0.72 * g(l / 75)) + 0.8 * g(l / 14) * g((bb + 3) / 8);
    I += 0.28 * g((l + 73) / 14) * g(bb / 5) + 0.15 * g(bb / 18);
    I *= 0.45 + 1.1 * n * n2 * 2;
    const rift = g((bb - 1.5 - 5 * (n - 0.5)) / 3) * g((l - 15) / 50);
    const lanes = g(bb / 4) * Math.max(0, fbm(v[0] * 16 + 3, v[1] * 16, v[2] * 16) - 0.45) * 3;
    const coalsack = g((l + 57) / 3.5) * g((bb + 0.5) / 3);
    I *= (1 - 0.7 * rift) * (1 - Math.min(0.75, lanes)) * (1 - 0.8 * coalsack);
    const cloud = (p, size) => g(Math.acos(Math.min(1, dot(v, p))) / D / size) * (0.4 + 1.2 * n2);
    I += 0.55 * cloud(LMC, 3.2) + 0.35 * cloud(SMC, 1.8);
    return [I, g(l / 35) * g(bb / 12)];
  }

  const airmass = alt => 1 / (Math.sin(alt) + 0.15 * Math.pow(alt / D + 3.885, -1.253));
  function colour(bv, X) {
    bv = Math.max(-0.35, Math.min(1.9, bv));
    const T = 4600 * (1 / (0.92 * bv + 1.7) + 1 / (0.92 * bv + 0.62)), t = T / 100;
    let r = t <= 66 ? 255 : 329.7 * Math.pow(t - 60, -0.133);
    let gr = t <= 66 ? 99.47 * Math.log(t) - 161.12 : 288.12 * Math.pow(t - 60, -0.0755);
    let bl = t >= 66 ? 255 : 138.52 * Math.log(t - 10) - 305.04;
    const red = Math.max(0, X - 1);
    const mix = (v, k) => Math.round(Math.min(255, v * 0.6 + 255 * 0.4) * Math.exp(-k * red));
    return `${mix(r, 0.004)},${mix(gr, 0.012)},${mix(bl, 0.03)}`;
  }

  function star(x, s, k) {
    const { r, col } = s, a = Math.min(1, s.a * k);
    if (s.mag < 2.2) {
      const R = r * (s.mag < 0.5 ? 7 : 5);
      const halo = x.createRadialGradient(s.x, s.y, 0, s.x, s.y, R);
      halo.addColorStop(0, `rgba(${col},${a * 0.45})`);
      halo.addColorStop(0.25, `rgba(${col},${a * 0.1})`);
      halo.addColorStop(1, `rgba(${col},0)`);
      x.fillStyle = halo;
      x.fillRect(s.x - R, s.y - R, R * 2, R * 2);
    }
    x.fillStyle = `rgba(${col},${a})`;
    x.beginPath();
    x.arc(s.x, s.y, r, 0, 7);
    x.fill();
  }

  function drawSky() {
    const q = 4, mw = make();
    mw.width = Math.ceil(W / q); mw.height = Math.ceil(H / q);
    const mx = mw.getContext('2d'), img = mx.createImageData(mw.width, mw.height), dith = rng(5);
    const p = cfg.lat * D;
    for (let j = 0; j < mw.height; j++) for (let i = 0; i < mw.width; i++) {
      const [alt, az] = unproject((i + 0.5) * q, (j + 0.5) * q);
      const up = Math.max(0, alt);
      const dec = Math.asin(Math.sin(alt) * Math.sin(p) + Math.cos(alt) * Math.cos(p) * Math.cos(az));
      const ha = Math.atan2(-Math.sin(az) * Math.cos(alt), Math.sin(alt) * Math.cos(p) - Math.cos(alt) * Math.sin(p) * Math.cos(az));
      const [I, warm] = milkyWay(eq(lst - ha / D, dec / D));
      const I2 = I * Math.exp(-0.18 * (airmass(up) - 1));
      const low = Math.pow(1 - Math.sin(up), 4), glow = g((alt / D - 10) / 9);
      const o = (j * mw.width + i) * 4, d = dith() - 0.5;
      img.data[o] = 3 + 13 * low + 3 * glow + I2 * (40 + 16 * warm) + d;
      img.data[o + 1] = 5 + 18 * low + 8 * glow + I2 * (42 + 6 * warm) + d;
      img.data[o + 2] = 12 + 27 * low + 4 * glow + I2 * (50 - 6 * warm) + d;
      img.data[o + 3] = 255;
    }
    mx.putImageData(img, 0, 0);
    b.imageSmoothingQuality = 'high';
    b.drawImage(mw, 0, 0, mw.width * q, mw.height * q);

    const r = rng(12345), unit = Math.min(1.25, Math.max(0.85, W / 1200));
    for (let n = 0; n < 90000; n++) {
      const ra = r() * 360, dec = Math.asin(r() * 2 - 1) / D;
      const bright = r(), keep = r(), bv = r() * 1.4 - 0.1;
      const [alt, az] = horizontal(ra, dec);
      if (alt <= 0) continue;
      const xy = project(alt, az);
      if (!xy || xy[0] < 0 || xy[0] > W || xy[1] < 0 || xy[1] > H) continue;
      const lat = galactic(eq(ra, dec))[1];
      if (keep > 0.22 + 0.78 * g(lat / 13)) continue;
      const X = airmass(alt);
      b.fillStyle = `rgba(${colour(bv, X)},${(0.08 + 0.42 * Math.pow(bright, 4)) * Math.exp(-0.2 * (X - 1))})`;
      b.fillRect(xy[0], xy[1], 0.8, 0.8);
    }

    live = [];
    for (let n = 0; n < S.length; n += 4) {
      const [alt, az] = horizontal(S[n] / 100, S[n + 1] / 100);
      if (alt <= 0) continue;
      const xy = project(alt, az);
      if (!xy || xy[0] < -20 || xy[0] > W + 20 || xy[1] < -20 || xy[1] > H) continue;
      const X = airmass(alt), mag = S[n + 2] / 100 + 0.18 * (X - 1);
      const flux = Math.pow(10, -0.4 * mag);
      const s = {
        x: xy[0], y: xy[1], mag, col: colour(S[n + 3] / 100, X),
        r: unit * Math.min(2.6, 0.45 + 1.05 * Math.pow(flux, 0.34)),
        a: Math.min(1, 0.2 + 1.1 * Math.pow(flux, 0.3)),
        amp: Math.min(0.4, 0.035 * Math.pow(X, 1.5)),
        p: r() * 7, q: r() * 7, v: 7 + r() * 9
      };
      if (mag < 3.2) live.push(s); else star(b, s, 1);
    }
  }

  // The range is a small eroded heightfield, lit by a low moon and walked column by column from near to far.
  const table = (() => { const r = rng(7); return Float32Array.from({ length: 65536 }, r); })();
  // Value noise returning [value, d/dx, d/dy]
  function noised(x, y) {
    const i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j;
    const at = (p, q) => table[((q & 255) << 8) | (p & 255)];
    const a = at(i, j), b2 = at(i + 1, j), c2 = at(i, j + 1), d = at(i + 1, j + 1);
    const su = u * u * (3 - 2 * u), sv = v * v * (3 - 2 * v), k = a - b2 - c2 + d;
    return [a + (b2 - a) * su + (c2 - a) * sv + k * su * sv,
      6 * u * (1 - u) * (b2 - a + k * sv), 6 * v * (1 - v) * (c2 - a + k * su)];
  }
  // Detail fades where slopes are already steep, which reads as erosion: sharp crests, smooth gullies
  function height(x, z) {
    let px = x * 0.66, pz = z * 0.66, sum = 0, amp = 0.5, dx = 0, dz = 0;
    for (let o = 0; o < 7; o++) {
      const n = noised(px, pz);
      dx += n[1]; dz += n[2];
      sum += amp * n[0] / (1 + 0.65 * (dx * dx + dz * dz));
      amp *= 0.5;
      const t = px;
      px = 1.6 * px - 1.2 * pz + 3.1; pz = 1.2 * t + 1.6 * pz + 1.7;
    }
    const range = Math.exp(-Math.pow((z - 6) / 1.7, 2));
    const massif = 0.85 + 0.3 * noised(x * 0.5 + 11, 3.5)[0];
    const r1 = 1 - Math.abs(2 * noised(x * 0.9 + 4 + 0.6 * sum, z * 0.9)[0] - 1);
    return (0.6 * Math.pow(Math.max(0, sum - 0.08), 1.15) + 0.2 * r1 * r1 * (0.4 + sum)) * range * massif;
  }

  function drawLand() {
    const mh = Math.min(H * 0.19, Math.max(W, 520) * 0.15);
    const cw = Math.min(Math.round(W * dpr * 2), 2800), px1 = W / cw;
    const ch = Math.ceil(mh * 1.3 / px1), F = Math.max(W, 700) * 0.55;
    const near = 3, far = 9, step = 0.012;
    const half = (W / 2 / F) * far + 0.3, nx = Math.ceil((half * 2) / step), nz = Math.ceil((far - near) / step) + 1;
    const grid = new Float32Array(nx * nz);
    let peak = 0;
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) {
      const v = height(i * step - half, near + j * step);
      grid[j * nx + i] = v;
      if (v > peak) peak = v;
    }
    const at = (x, z) => {
      const gx = Math.min(nx - 1.001, Math.max(0, (x + half) / step)), gz = Math.min(nz - 1.001, Math.max(0, (z - near) / step));
      const i = gx | 0, j = gz | 0, u = gx - i, v = gz - j, o = j * nx + i;
      const p = grid[o] + (grid[o + 1] - grid[o]) * u, q = grid[o + nx] + (grid[o + nx + 1] - grid[o + nx]) * u;
      return p + (q - p) * v;
    };
    // Screen pixels per world unit of height, chosen so the tallest summit is mh high
    const rise = mh / (peak || 1);
    const sun = [-0.8, 0.42, -0.42], e = 0.04, up = 1.3;
    const layer = make(); layer.width = cw; layer.height = ch;
    const lx = layer.getContext('2d'), img = lx.createImageData(cw, ch), out = img.data;
    for (let i = 0; i < cw; i++) {
      let floor = ch;
      for (let z = near; z < far && floor > 0; z += step) {
        const x = (((i + 0.5) * px1 - W / 2) / F) * z;
        const h = at(x, z);
        const y = ch - ((z - near) / (far - near) * mh * 0.28 + h * rise * (0.72 + 0.28 * 6 / z) + 2) / px1;
        if (y >= floor) continue;
        const dx = ((at(x + e, z) - at(x - e, z)) / (2 * e)) * up, dz = ((at(x, z + e) - at(x, z - e)) / (2 * e)) * up;
        const len = Math.hypot(dx, dz, 1);
        let lit = Math.max(0, (-dx * sun[0] + sun[1] - dz * sun[2]) / len);
        if (lit > 0) {
          let shade = 1;
          for (let t = 0.04; t < 1.4 && shade > 0; t *= 1.28) {
            const gap = h + t * sun[1] / up - at(x + t * sun[0], z + t * sun[2]);
            shade = Math.min(shade, Math.max(0, 1 + gap / (t * 0.12)));
          }
          lit *= shade;
        }
        const grain = noised(x * 23, z * 23)[0] - 0.5, drift = noised(x * 6, z * 6)[0] - 0.5;
        const steep = Math.hypot(dx, dz);
        const snow = Math.max(0, Math.min(1, (h / peak - 0.3 + drift * 0.3 + grain * 0.08) * 4.5))
          * Math.max(0, Math.min(1, (1.55 + drift * 1.4 + grain * 0.5 - steep) * 1.8));
        const haze = Math.min(0.75, Math.max(0, (z - 4.5) / 7) + Math.max(0, 0.22 - h / peak) * 0.9);
        const sky = 1 / len;
        const rock = [13, 17, 28], white = [58, 72, 104], moon = [112, 122, 140], air = [19, 28, 43];
        const col = [0, 1, 2].map((k) => {
          const base = rock[k] * (0.65 + 0.5 * sky + grain * 0.2) * (1 - snow) + white[k] * (0.6 + 0.4 * sky) * snow;
          const surface = base + moon[k] * lit * (0.14 + 0.86 * snow);
          return (surface * (1 - haze) + air[k] * haze) * (z < 4.2 ? 0.55 : 1);
        });
        const first = Math.max(0, Math.floor(y));
        for (let row = first; row < floor; row++) {
          const o = (row * cw + i) * 4;
          out[o] = col[0]; out[o + 1] = col[1]; out[o + 2] = col[2];
          out[o + 3] = row === first ? 255 * Math.min(1, first + 1 - y) : 255;
        }
        if (floor < ch) out[(floor * cw + i) * 4 + 3] = 255;
        floor = first;
      }
    }
    lx.putImageData(img, 0, 0);
    m.imageSmoothingQuality = 'high';
    m.drawImage(layer, 0, H - ch * px1, W, ch * px1);
    const r = rng(99);
    m.fillStyle = '#02040a';
    const ground = x => H - mh * (0.03 + 0.1 * noised(x / 190, 40)[0]);
    m.beginPath(); m.moveTo(0, H);
    for (let x = 0; x <= W + 6; x += 6) m.lineTo(x, ground(x));
    m.lineTo(W, H); m.fill();
    for (let x = 0; x < W; x += 2 + r() * 6) {
      if (noised(x / 80, 12)[0] < 0.42) continue;
      const h = mh * (0.04 + r() * r() * 0.15), y = ground(x) + 2, w = h * 0.22;
      m.beginPath(); m.moveTo(x, y - h);
      for (let t = 1; t <= 6; t++) { m.lineTo(x + w * t / 6, y - h + h * t / 6); m.lineTo(x + w * t / 14, y - h + h * t / 6); }
      for (let t = 6; t >= 1; t--) { m.lineTo(x - w * t / 14, y - h + h * t / 6); m.lineTo(x - w * t / 6, y - h + h * t / 6); }
      m.fill();
    }
  }

  function frame(ms) {
    if (!still.matches) raf = requestAnimationFrame(frame);
    // Twinkling looks the same at 15fps, for a quarter of the work
    const lights = liveLights();
    // Smoother while something is lighting up the land
    if (ms - painted < (lights.length ? 33 : 66)) return;
    painted = ms;
    ctx.clearRect(0, 0, W, H);
    ctx.drawImage(base, 0, 0, W, H);
    const t = ms / 1000;
    for (const s of live) {
      const k = still.matches ? 1 : 1 + s.amp * (0.6 * Math.sin(t * s.v + s.p) + 0.4 * Math.sin(t * s.v * 2.3 + s.q));
      star(ctx, s, k);
    }
    ctx.drawImage(land, 0, 0, W, H);
    if (lights.length && !still.matches) glow(lights);
  }

  // Colour from nearby shells: a haze above the ridge, and the same colour caught on the slopes and trees
  const tint = document.createElement('canvas');
  function glow(lights) {
    const w = Math.ceil(W / 2), h = Math.ceil(H / 2);
    if (tint.width !== w || tint.height !== h) { tint.width = w; tint.height = h; }
    const t = tint.getContext('2d');
    const wash = () => {
      for (const l of lights) {
        const x = l.x * w, r = Math.max(w * 0.45, 220);
        const g = t.createRadialGradient(x, h * 0.8, 0, x, h * 0.8, r);
        g.addColorStop(0, l.c); g.addColorStop(1, 'transparent');
        t.globalAlpha = Math.min(1, l.k); t.fillStyle = g; t.fillRect(0, 0, w, h);
      }
      t.globalAlpha = 1;
    };
    ctx.save();
    ctx.globalCompositeOperation = 'screen';
    t.globalCompositeOperation = 'source-over'; t.clearRect(0, 0, w, h); wash();
    ctx.globalAlpha = 0.08; ctx.drawImage(tint, 0, 0, W, H);
    // Keep only the part of the colour that falls on land
    t.globalCompositeOperation = 'destination-in'; t.drawImage(land, 0, 0, w, h);
    ctx.globalAlpha = 0.28; ctx.drawImage(tint, 0, 0, W, H);
    // Brighten the land's own relief, so snow picks up more than shadow
    ctx.globalCompositeOperation = 'lighter';
    ctx.globalAlpha = Math.min(0.5, lights.reduce((n, l) => n + l.k, 0) * 0.3);
    ctx.drawImage(land, 0, 0, W, H);
    ctx.restore();
  }

  function render() {
    cancelAnimationFrame(raf);
    W = view.clientWidth; H = view.clientHeight; dpr = Math.min(1.5, devicePixelRatio || 1);
    // The mountains never move, so they are only redrawn when the size changes
    const size = `${W}x${H}@${dpr}`, resized = size !== drawn;
    drawn = size;
    for (const cv of resized ? [view, base, land] : [view, base]) {
      cv.width = W * dpr; cv.height = H * dpr;
      cv.getContext('2d').setTransform(dpr, 0, 0, dpr, 0, 0);
    }
    horizon = H - Math.min(H * 0.24, Math.max(W, 520) * 0.2) * 0.6;
    f = Math.max(W / (4 * Math.tan(27 * D)), H / (4 * Math.tan(24 * D)));
    c = 2 * Math.atan((horizon - H / 2) / (2 * f));
    lst = sidereal(new Date());
    drawSky(); if (resized) drawLand(); painted = 0; frame(performance.now());
  }

  let timer;
  const onResize = () => {
    clearTimeout(timer);
    timer = setTimeout(() => { if (view.clientWidth !== W || view.clientHeight !== H) render(); }, 200);
  };
  addEventListener('resize', onResize);
  still.addEventListener('change', render);
  const refresh = setInterval(render, 120000);
  render();

  return () => {
    cancelAnimationFrame(raf); clearTimeout(timer); clearInterval(refresh);
    removeEventListener('resize', onResize); still.removeEventListener('change', render);
  };
}
