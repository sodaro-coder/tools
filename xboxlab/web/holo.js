/* A small holographic sphere in STUMF's style: a wireframe icosphere, two orbits, a glowing core and drifting
   particles on a 2D canvas. Pauses when hidden or off-screen and draws one still frame for reduced motion. */
"use strict";
(function () {
  const PHI = (1 + Math.sqrt(5)) / 2;
  const base = [[-1, PHI, 0], [1, PHI, 0], [-1, -PHI, 0], [1, -PHI, 0], [0, -1, PHI], [0, 1, PHI], [0, -1, -PHI], [0, 1, -PHI],
    [PHI, 0, -1], [PHI, 0, 1], [-PHI, 0, -1], [-PHI, 0, 1]].map((v) => { const l = Math.hypot(...v); return v.map((c) => c / l); });
  const faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
    [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
  // one subdivision: 42 vertices, 120 edges, enough to read as a geodesic shell
  const verts = base.slice();
  const cache = new Map();
  const mid = (a, b) => {
    const key = a < b ? `${a}-${b}` : `${b}-${a}`;
    if (cache.has(key)) return cache.get(key);
    const m = verts[a].map((c, i) => (c + verts[b][i]) / 2);
    const l = Math.hypot(...m);
    verts.push(m.map((c) => c / l));
    cache.set(key, verts.length - 1);
    return verts.length - 1;
  };
  const edges = new Set();
  const addEdge = (a, b) => edges.add(a < b ? `${a}-${b}` : `${b}-${a}`);
  faces.forEach(([a, b, c]) => {
    const ab = mid(a, b), bc = mid(b, c), ca = mid(c, a);
    [[a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]].forEach(([x, y, z]) => { addEdge(x, y); addEdge(y, z); addEdge(z, x); });
  });
  const edgeList = [...edges].map((e) => e.split("-").map(Number));
  const particles = Array.from({ length: 70 }, () => {
    const t = Math.random() * Math.PI * 2, p = Math.acos(2 * Math.random() - 1), r = 1.25 + Math.random() * 0.55;
    return [r * Math.sin(p) * Math.cos(t), r * Math.cos(p) * 0.6, r * Math.sin(p) * Math.sin(t), Math.random()];
  });

  function mount(canvas, opts = {}) {
    const ctx = canvas.getContext("2d");
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let raf = 0, visible = true, t0 = performance.now();
    const scale = opts.scale || 0.3;

    function frame(now) {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (canvas.width !== w * dpr || canvas.height !== h * dpr) { canvas.width = w * dpr; canvas.height = h * dpr; }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, w, h);
      const t = (now - t0) / 1000;
      const cx = w / 2, cy = h * 0.42, R = Math.min(w, h) * scale;
      const ay = t * 0.35, ax = 0.42 + Math.sin(t * 0.3) * 0.08;
      const cyR = Math.cos(ay), syR = Math.sin(ay), cxR = Math.cos(ax), sxR = Math.sin(ax);
      const project = ([x, y, z]) => {
        const x1 = x * cyR + z * syR, z1 = -x * syR + z * cyR;
        const y1 = y * cxR - z1 * sxR, z2 = y * sxR + z1 * cxR;
        const k = 3.2 / (3.2 + z2);
        return [cx + x1 * R * k, cy + y1 * R * k, z2];
      };

      // projector beam
      const beam = ctx.createLinearGradient(0, cy + R * 0.6, 0, h - 8);
      beam.addColorStop(0, "rgba(70,217,247,0)");
      beam.addColorStop(1, "rgba(70,217,247,.22)");
      ctx.fillStyle = beam;
      ctx.beginPath();
      ctx.moveTo(cx - R * 0.18, cy + R * 0.75); ctx.lineTo(cx + R * 0.18, cy + R * 0.75);
      ctx.lineTo(cx + 40, h - 12); ctx.lineTo(cx - 40, h - 12); ctx.closePath(); ctx.fill();

      // core glow
      const core = ctx.createRadialGradient(cx, cy, 0, cx, cy, R * 0.55);
      core.addColorStop(0, "rgba(255,255,255,.95)"); core.addColorStop(0.12, "rgba(180,140,255,.8)");
      core.addColorStop(0.45, "rgba(90,70,220,.25)"); core.addColorStop(1, "rgba(70,217,247,0)");
      ctx.fillStyle = core; ctx.beginPath(); ctx.arc(cx, cy, R * 0.55, 0, Math.PI * 2); ctx.fill();

      // shell
      const pts = verts.map(project);
      ctx.lineWidth = 1;
      ctx.shadowColor = "rgba(70,217,247,.9)"; ctx.shadowBlur = 6;
      edgeList.forEach(([a, b]) => {
        const depth = (pts[a][2] + pts[b][2]) / 2;
        ctx.strokeStyle = `rgba(70,217,247,${(0.75 - depth * 0.35).toFixed(3)})`;
        ctx.beginPath(); ctx.moveTo(pts[a][0], pts[a][1]); ctx.lineTo(pts[b][0], pts[b][1]); ctx.stroke();
      });
      ctx.shadowBlur = 0;

      // orbits
      [[1.55, 0.35, t * 0.9, "rgba(70,217,247,.85)"], [1.42, -0.5, -t * 0.6 + 1.3, "rgba(180,140,255,.8)"]].forEach(([r, tilt, phase, color]) => {
        ctx.save(); ctx.translate(cx, cy); ctx.rotate(tilt);
        ctx.strokeStyle = color; ctx.lineWidth = 1.2; ctx.shadowColor = color; ctx.shadowBlur = 8;
        ctx.beginPath(); ctx.ellipse(0, 0, R * r, R * r * 0.28, 0, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = "#fff"; ctx.beginPath();
        ctx.arc(Math.cos(phase) * R * r, Math.sin(phase) * R * r * 0.28, 2.6, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      });

      // particles
      particles.forEach(([x, y, z, s]) => {
        const [px, py, pz] = project([x, y, z]);
        const a = (0.25 + 0.5 * Math.abs(Math.sin(t * 1.5 + s * 10))) * (pz < 0 ? 1 : 0.55);
        ctx.fillStyle = `rgba(190,240,255,${a.toFixed(3)})`;
        ctx.fillRect(px, py, 1.4, 1.4);
      });

      ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(cx, cy, 3.2, 0, Math.PI * 2); ctx.fill();
      if (!still && visible) raf = requestAnimationFrame(frame);
    }

    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting && !document.hidden;
      cancelAnimationFrame(raf);
      if (visible) raf = requestAnimationFrame(frame);
    });
    io.observe(canvas);
    document.addEventListener("visibilitychange", () => { visible = !document.hidden; cancelAnimationFrame(raf); if (visible) raf = requestAnimationFrame(frame); });
    raf = requestAnimationFrame(frame);
    return () => { cancelAnimationFrame(raf); io.disconnect(); };
  }

  window.StumfHolo = { mount };
})();
