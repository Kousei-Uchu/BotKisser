/* Colours the dashboard from the selected server's icon. Falls back to the default green. */
(() => {
  const root = document.documentElement, KEY = "den-theme-hue";
  const VARS = { "--mint": [78, 74], "--mint-deep": [45, 53], "--page": [18, 6], "--sidebar": [17, 8], "--surface": [16, 10],
    "--surface-raised": [15, 13], "--surface-soft": [14, 15], "--line": [13, 20], "--line-bright": [14, 27],
    "--text": [20, 95], "--muted": [10, 68], "--subtle": [8, 53] };
  const apply = (hue) => {
    for (const [name, [s, l]] of Object.entries(VARS)) {
      if (hue === null) root.style.removeProperty(name);
      else root.style.setProperty(name, `hsl(${hue} ${s}% ${l}%)`);
    }
    try { hue === null ? localStorage.removeItem(KEY) : localStorage.setItem(KEY, hue); } catch {}
  };
  const dominantHue = (img) => {
    const c = document.createElement("canvas"); c.width = c.height = 48;
    const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(img, 0, 0, 48, 48);
    const d = x.getImageData(0, 0, 48, 48).data, bins = Array.from({ length: 24 }, () => ({ w: 0, x: 0, y: 0 }));
    for (let i = 0; i < d.length; i += 4) {
      const [r, g, b] = [d[i] / 255, d[i + 1] / 255, d[i + 2] / 255];
      const max = Math.max(r, g, b), min = Math.min(r, g, b), span = max - min;
      if (d[i + 3] < 200 || span < .15 || max < .2) continue;  // skip transparent, grey and near-black pixels
      let h = max === r ? (g - b) / span : max === g ? 2 + (b - r) / span : 4 + (r - g) / span;
      h = (h * 60 + 360) % 360;
      const bin = bins[Math.floor(h / 15)], w = span * span;
      bin.w += w; bin.x += w * Math.cos(h * Math.PI / 180); bin.y += w * Math.sin(h * Math.PI / 180);
    }
    const best = bins.reduce((a, b) => (b.w > a.w ? b : a));
    return best.w > 2 ? Math.round((Math.atan2(best.y, best.x) * 180 / Math.PI + 360) % 360) : null;
  };
  try { const saved = localStorage.getItem(KEY); if (saved !== null) apply(Number(saved)); } catch {}
  const icon = document.getElementById("workspace-avatar-image");
  if (!icon) return;  // the login page just reuses the saved colour
  let wanted = "";
  new MutationObserver(() => {
    if (icon.hidden || !icon.getAttribute("src")) { wanted = ""; apply(null); return; }
    const url = new URL(icon.src); url.searchParams.set("theme", "1");  // separate cache entry for the CORS request
    if (url.href === wanted) return;
    wanted = url.href;
    const img = new Image(); img.crossOrigin = "anonymous";
    img.onload = () => { if (wanted === url.href) try { apply(dominantHue(img)); } catch { apply(null); } };
    img.onerror = () => { if (wanted === url.href) apply(null); };
    img.src = url.href;
  }).observe(icon, { attributes: true, attributeFilter: ["src", "hidden"] });
})();
