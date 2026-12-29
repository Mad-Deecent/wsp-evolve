const C = document.getElementById("screen");
let ctx = C.getContext("2d", { alpha: false });
const W = 1920,
  H = 1080,
  pi = Math.PI,
  tau = 2 * pi,
  { cos, sin, abs, sqrt, max, min, pow } = Math;
const clamp = (x) => max(0, min(1, x)),
  lerp = (a, b, k) => a + (b - a) * k,
  sm = (x) => clamp(x) ** 2 * (3 - 2 * clamp(x)),
  ease = (a, b, x) => sm((x - a) / (b - a)),
  range = (n) => Array.from({ length: n }, (_, i) => i);
const ink = "#080c19",
  ice = "#f4f7fc",
  mint = "#7cf3dd",
  secondary = "#c0cddd",
  dim = "#93a6c4",
  gold = "#ffdf8f",
  pink = "#ff8884",
  violet = "#b6a6ff";
const sans = '"Helvetica Neue",Arial,sans-serif',
  serif = 'Georgia,"Times New Roman",serif',
  mono = "Menlo,Consolas,monospace";
let seed = 1995;
function rand() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed / 4294967296;
}
const stars = range(480).map(() => [rand() * W, rand() * H, rand(), rand() * tau]);
function group(a, fn) {
  if (a < 0.001) return;
  ctx.save();
  ctx.globalAlpha *= clamp(a);
  fn();
  ctx.restore();
}
function move(x, y, sc, fn) {
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(sc, sc);
  fn();
  ctx.restore();
}
function type(str, x, y, s, col = ice, font = sans, wt = 400, align = "left", spacing = 0, lim = 2000) {
  ctx.fillStyle = col;
  ctx.font = wt + " " + s + "px " + font;
  ctx.textAlign = align;
  ctx.letterSpacing = spacing + "px";
  ctx.fillText(str, x, y, lim);
  ctx.letterSpacing = "0px";
}
function tag(str, x, y, col = dim, align = "left", s = 22) {
  type(str, x, y, s, col, mono, 400, align, 1.5);
}
function circle(x, y, r, c) {
  ctx.fillStyle = c;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, tau);
  ctx.fill();
}
function line(x, y, X, Y, c, w = 1) {
  ctx.strokeStyle = c;
  ctx.lineWidth = w;
  ctx.beginPath();
  ctx.moveTo(x, y);
  ctx.lineTo(X, Y);
  ctx.stroke();
}
function poly(pts, c, w, fill) {
  ctx.beginPath();
  for (let p of pts) ctx.lineTo(...p);
  if (fill) {
    ctx.closePath();
    ctx.fillStyle = fill;
    ctx.fill();
  }
  if (w) {
    ctx.strokeStyle = c;
    ctx.lineWidth = w;
    ctx.stroke();
  }
}
function box(x, y, w, h, c, r = 0) {
  ctx.fillStyle = c;
  ctx.beginPath();
  ctx.roundRect(x, y, w, h, r);
  ctx.fill();
}
function ring(x, y, r, c, w = 1, f = 1, a = 0) {
  ctx.beginPath();
  ctx.strokeStyle = c;
  ctx.lineWidth = w;
  ctx.arc(x, y, r, a, a + f * tau);
  ctx.stroke();
}
function grad(x, y, X, Y, cols) {
  let g = ctx.createLinearGradient(x, y, X, Y);
  cols.forEach((c, i) => g.addColorStop(i / (cols.length - 1), c));
  return g;
}
function glow(x, y, r, c, a = 1) {
  let g = ctx.createRadialGradient(x, y, 0, x, y, r);
  g.addColorStop(0, c);
  g.addColorStop(0.26, c + "66");
  g.addColorStop(1, c + "00");
  let z = ctx.globalAlpha;
  ctx.globalAlpha *= a;
  ctx.fillStyle = g;
  ctx.fillRect(x - r, y - r, r * 2, r * 2);
  ctx.globalAlpha = z;
}
const cols = [
  "#455eb3",
  "#5a85f6",
  "#8f8afa",
  "#c080f7",
  "#f570af",
  "#ff7971",
  "#ffa557",
  "#ffe59a",
  "#fff8ce",
];
const heat = range(101).map((i) => {
  let k = i * 0.07999,
    p = k | 0,
    a = cols[p],
    b = cols[p + 1];
  return (
    "#" +
    [1, 3, 5]
      .map((j) =>
        Math.round(lerp(parseInt(a.slice(j, j + 2), 16), parseInt(b.slice(j, j + 2), 16), k - p))
          .toString(16)
          .padStart(2, "0"),
      )
      .join("")
  );
});
const mark = (x, y, z = 1, col = mint) =>
  move(x, y, z, () => {
    for (let i = 0; i < 3; i++)
      poly(
        [
          [i * 13, 0],
          [i * 13 + 14, -32],
          [i * 13 + 23, -32],
          [i * 13 + 9, 0],
        ],
        null,
        0,
        col,
      );
  });
const donors = [
  ["Nemotron", mint, 1.05, 0.35, 8, 25],
  ["DLER", pink, 0.65, 1.35, 6, 25],
  ["DeepScaleR", violet, 0.5, 0.85, 4, 18],
];
function ramp(row, i) {
  let [n, c, a, b, l, h] = row;
  return lerp(a, b, clamp((i - l) / (h - l)));
}
function orb(x, y, r, t, c, k) {
  glow(x, y, r * 1.9, c, 0.22);
  let v = range(42).map((i) => {
    let h = i / 20.5 - 1,
      u = sqrt(max(0, 1 - h * h)),
      a = i * 2.39996 + t * 0.49 + k * 2,
      b = 0.5 * sin(t * 0.5 + k),
      p = u * cos(a),
      q = u * sin(a);
    return [x + r * p, y + r * (h * cos(b) - q * sin(b)), h * sin(b) + q * cos(b)];
  });
  for (let i of range(42)) {
    let [X, Y, z] = v[i];
    for (let j = i + 1; j < 42; j++) {
      let [a, b, h] = v[j];
      if (((X - a) ** 2 + (Y - b) ** 2) / r ** 2 + (z - h) ** 2 < 0.44)
        line(X, Y, a, b, c + (z > 0 ? "b0" : "40"), 1.6);
    }
    circle(X, Y, 3.4 + 1.55 * z, z > 0 ? ice : c);
  }
}
// A fixed map A = R(-27) diag(4,1) R(52)^T. Only the measuring frames change.
// With the input and output axes at a,b we display R(b)^T A R(a).
function pairs(a, b) {
  let v = ((a - 52) * pi) / 180,
    u = ((-27 - b) * pi) / 180;
  return [
    4 * cos(u) * cos(v) - sin(u) * sin(v),
    -4 * cos(u) * sin(v) - sin(u) * cos(v),
    4 * sin(u) * cos(v) + cos(u) * sin(v),
    -4 * sin(u) * sin(v) + cos(u) * cos(v),
  ];
}
function instrument(t, a, b) {
  const open = ease(13.85, 16.6, t),
    flat = ease(15.2, 17.4, t),
    fade = ease(15, 17.4, t);
  const colors = [mint, gold],
    cx = 1310;
  // The two sides open from a cube into separate, front-facing frames.
  const frame = (side, i, j, z = 0) => {
    let th = (-(side ? b : a) * pi) / 180,
      X = i * cos(th) - j * sin(th),
      Y = j * cos(th) + i * sin(th);
    let dir = side ? 1 : -1,
      view = 0.7 * (1 - flat),
      tilt = 0.28 * (1 - flat);
    let Z = -dir * 133 + z,
      D = Z * cos(view) + X * sin(view);
    let k = 1550 / (1550 - D * (1 - flat));
    return [
      cx + dir * 240 * open + (X * cos(view) - Z * sin(view)) * k,
      lerp(510, 383, open) + (Y * cos(tilt) + D * sin(tilt)) * k,
    ];
  };
  const corner = (s, x, y, z = 0) => frame(s, x * 124, y * 124, z);
  group(1 - flat, () => {
    for (let k of [-1, 1])
      for (let j of [-1, 1]) {
        line(...corner(0, k, j), ...corner(1, k, j), "#8eaaffb0", 2.2);
      }
    for (let f of [0.333, 0.666]) {
      const rim = [
        [-1, -1],
        [1, -1],
        [1, 1],
        [-1, 1],
        [-1, -1],
      ].map(([x, y]) => corner(0, x, y).map((u, i) => lerp(u, corner(1, x, y)[i], f)));
      poly(rim, "#97b9ff73", 1.7);
    }
  });
  for (let s of [1, 0]) {
    const p = (x, y, z = 0) => frame(s, x, y, z);
    const [X, Y] = p(0, 0);
    group(fade, () => {
      ring(X, Y, 185, "#627ca474", 1.4);
      for (let i = 0; i < 72; i++) {
        let u = (i * pi) / 36;
        let z = i % 9 ? 180 : 171;
        line(
          X + z * cos(u),
          Y + z * sin(u),
          X + 185 * cos(u),
          Y + 185 * sin(u),
          i % 9 ? "#687a9e90" : "#c7d9fe",
          1.5,
        );
      }
      let theta = (-(s ? b : a) * pi) / 180;
      if (abs(theta) > 0.001) ring(X, Y, 185, mint, 4, abs(theta) / tau, min(0, theta));
      for (let h = 0; h < 2; h++) {
        let alpha = theta - (h * pi) / 2;
        circle(X + 185 * cos(alpha), Y + 185 * sin(alpha), 6, colors[h]);
      }
    });
    for (let i of [-1, 0, 1])
      for (let j of [-1, 0, 1]) {
        let cell = [
          [i * 84 - 39, j * 84 - 39],
          [i * 84 + 39, j * 84 - 39],
          [i * 84 + 39, j * 84 + 39],
          [i * 84 - 39, j * 84 + 39],
        ];
        let fill = grad(
          X - 140,
          Y - 140,
          X + 120,
          Y + 120,
          s ? ["#41456b", "#252847", "#141f38"] : ["#215666", "#173954", "#10293e"],
        );
        poly(
          cell.map((q) => p(...q, -7)),
          "#5f82ae",
          1.6,
          "#192d49",
        );
        poly(
          cell.map((q) => p(...q)),
          s ? "#a7a4e9bd" : "#7cdbe6b0",
          1.5,
          fill,
        );
      }
    for (let axis of [0, 1]) {
      let F = (x, y) => (axis ? p(y, -x) : p(x, y)),
        col = colors[axis];
      line(...F(-149, 0), ...F(0, 0), col + "77", 2.5);
      line(...F(0, 0), ...F(141, 0), col, 5);
      poly([F(155, 0), F(134, -10), F(134, 10)], null, 0, col);
      glow(...F(146, 0), 28, col, 0.32);
    }
    poly([p(0, -23), p(23, -23), p(23, 0)], ice, 3);
    circle(X, Y, 6, ice);
    group(fade, () => {
      let [x, y] = p(49, -49);
      box(x - 31, y - 17, 62, 34, "#0b1329e6", 9);
      type("90°", x, y + 8, 24, ice, mono, 500, "center");
      tag(s ? "OUTPUT AXES" : "INPUT AXES", X, 169, secondary, "center", 24);
      let ang = s ? b : a;
      tag((Math.round(ang) > 0 ? "+" : "") + Math.round(ang) + "°", X, 609, ice, "center", 26);
    });
  }
  const strength = pairs(a, b);
  group(fade, () => {
    let x = 1070,
      y = 684,
      X = 1550,
      Y = 825;
    for (let i of [1, 2, 3, 0]) {
      let row = i >> 1,
        col = i % 2,
        amp = abs(strength[i]);
      if (amp < 0.005) continue;
      let y0 = col ? Y : y,
        y1 = row ? Y : y;
      let color = row === col ? colors[row] : violet;
      line(x, y0, X, y1, color + "22", 11 + amp * 5);
      line(x, y0, X, y1, color, 1 + amp * 2.8);
      for (let k of range(4)) {
        let f = (t * 0.33 + 0.25 * k + 0.07 * i) % 1;
        circle(lerp(x, X, f), lerp(y0, y1, f), 1.7 + amp * 0.6, ice);
      }
    }
    for (let i of [0, 1]) {
      let c = colors[i],
        v = i ? Y : y;
      for (let xx of [x, X]) {
        circle(xx, v, 27, ink);
        ring(xx, v, 27, c, 2.5);
        type(i ? "2" : "1", xx, v + 9, 28, c, mono, 500, "center");
      }
    }
    const aligned = Math.abs(52 - a) < 0.01 && Math.abs(-27 - b) < 0.01;
    tag(
      aligned ? "TWO SEPARATE PATHS" : "MIXED PATHS",
      1310,
      906,
      aligned ? mint : secondary,
      "center",
      24,
    );
    if (aligned) {
      for (let i of [0, 1]) type(i ? "× 1" : "× 4", 1610, i ? 835 : 694, 32, colors[i], mono);
    }
  });
}
function pathFlow(P, t, c, alpha = 1, n = 3) {
  group(alpha, () => {
    poly(P, c + "66", 2.1);
    const parts = P.slice(1).map(([x, y], i) => Math.hypot(x - P[i][0], y - P[i][1])),
      total = parts.reduce((a, b) => a + b, 0);
    for (let j = 0; j < n; j++) {
      let v = (((t + j / n) % 1) + 1) % 1,
        d = v * total,
        i = 0;
      while (i < parts.length - 1 && d > parts[i]) d -= parts[i++];
      let q = d / parts[i],
        x = lerp(P[i][0], P[i + 1][0], q),
        y = lerp(P[i][1], P[i + 1][1], q);
      glow(x, y, 17, c, 0.48);
      circle(x, y, 4, c);
    }
  });
}
const N = 36,
  ids = range(N),
  faces = range(5);
let wires = [];
for (let h = 0; h < 4; h++)
  for (let i of ids)
    for (let j of ids) {
      let b = h == 2 ? clamp(abs(data.B[i][j]) * 0.34) : rand() ** 2;
      if (h != 2 && rand() > 0.24) continue;
      let r = rand();
      wires.push({ h, i, j, b, d: abs(data.D[i][j]), r, s: rand() });
    }
wires.sort((a, b) => a.b - b.b);
function dot(x, y, r, c, hl = 1) {
  circle(x, y, r * 1.65, c + "2a");
  circle(x, y, r, c);
  circle(x - 0.12 * r, y - 0.18 * r, r * 0.55, ice);
  if (hl) glow(x, y, r * 5.4, c, 0.26);
}
function web(t, now = t, trained = 0) {
  const pull = ease(6.6, 10.2, t),
    diff = ease(8.8, 12.1, t),
    sort = ease(14.3, 19.4, t),
    fork = ease(21.1, 24.3, t);
  const yaw = 0.68 + 0.21 * sin(0.3 * now) - pull * 0.43 + sort * 0.025,
    pitch = 0.34 + 0.1 * sin(now * 0.47) - 0.18 * pull;
  const project = (x, y, z) => {
    let u = x * cos(yaw) + z * sin(yaw),
      v = -x * sin(yaw) + z * cos(yaw),
      w = v * cos(pitch) - y * sin(pitch),
      sc = 2170 / (2300 - w);
    return [1310 + u * sc, 505 + (y * cos(pitch) + v * sin(pitch)) * sc, sc];
  };
  let pts = faces.map((h) =>
    ids.map((i) => {
      let ind = h == 2 ? data.P[i] : h == 3 ? data.Q[i] : i;
      let x = lerp((h - 2) * 143, (h - 2.5) * 620, h === 2 || h === 3 ? pull : pull * 0.28);
      let y = (Math.floor(ind / 6) - 2.5) * 103,
        z = ((ind % 6) - 2.5) * 103;
      let a = ease(0.03 * (i % 5), 0.88 + 0.03 * (i % 5), sort),
        g = (i / 9) | 0;
      let xy = project(x, y, z);
      let l = h == 2 ? -1 : 1,
        q = i % 9,
        b = (q % 3) - 1,
        v = ((q / 3) | 0) - 1;
      let X = 1310 + l * (333 + 55 * b + sin(t * 0.71 + g) * 16 + fork * 30) + v * 9,
        Y = 510 + (g - 1.5) * 185 + v * 42 + 14 * b * l + sin(0.65 * t + g * 1.3 + b * 0.45) * 10;
      return [
        lerp(xy[0], X, a),
        lerp(xy[1], Y, a) - sin(a * pi) * cos(i * 1.9) * 62,
        lerp(xy[2], 1 + b * 0.05, a),
      ];
    }),
  );
  // Reference planes travel with the edges during the layer separation.
  for (let h of [4, 3, 2, 1, 0]) {
    let a = (h == 2 || h == 3 ? 1 : 1 - ease(0, 0.62, pull)) * (1 - sort);
    group(a, () => {
      let frame = [0, 5, 35, 30, 0].map((k) =>
        pts[h][h == 2 ? data.P.indexOf(k) : h == 3 ? data.Q.indexOf(k) : k].slice(0, 2),
      );
      poly(frame, "#80b9fa70", 1.4, "#559aff08");
      for (let f = 0; f < 4; f++)
        for (let k = 1; k < 5; k++) {
          let p = frame[f],
            q = frame[f + 1],
            r = frame[(f + 3) % 4],
            s = frame[(f + 2) % 4],
            a = k / 5;
          line(
            lerp(p[0], q[0], a),
            lerp(p[1], q[1], a),
            lerp(r[0], s[0], a),
            lerp(r[1], s[1], a),
            "#99dfff21",
            1,
          );
        }
    });
  }
  const main = ctx.globalAlpha;
  ctx.globalCompositeOperation = "source-over";
  for (let e of wires) {
    let { h, i, j, b, d, r, s } = e,
      mid = h === 2,
      op = mid ? 1 : 1 - ease(0.04, 0.58, pull);
    if (op < 0.003) continue;
    let [x, y] = pts[h][i],
      [X, Y] = pts[h + 1][j],
      g = (i / 9) | 0;
    let wt = lerp(mid ? clamp(b + trained * d * 0.42) : b, d, ease(i * 0.012, i * 0.012 + 0.58, diff)),
      same = g === ((j / 9) | 0),
      k = clamp(wt * 1.03);
    let intensity = lerp(mid ? 0.48 : 0.66, 1, pull);
    let c = heat[Math.round(k * 100)];
    let alpha = (0.037 + 0.89 * k ** 1.38) * intensity * op;
    if (mid) alpha *= 1 - sort * (same ? 0 : 0.72);
    if (alpha < 0.006) continue;
    ctx.globalAlpha = main * alpha * (1 - fork);
    if (fork < 1) {
      let mx = (x + X) * 0.5,
        my = lerp((y + Y) * 0.5, 510 + (g - 1.5) * 185, fork);
      ctx.strokeStyle = c;
      ctx.lineWidth = 0.65 + k * 1.85;
      ctx.beginPath();
      ctx.moveTo(x, y);
      ctx.quadraticCurveTo(mx, my, X, Y);
      ctx.stroke();
      if (k > 0.45 && r < 0.47) {
        let u = (s + now * (0.18 + 0.21 * r)) % 1,
          v = 1 - u;
        let xx = v * v * x + 2 * u * v * mx + u * u * X,
          yy = v * v * y + 2 * u * v * my + u * u * Y;
        ctx.globalAlpha = main * (1 - fork) * op * (0.3 + 0.58 * k) * sin(pi * u);
        circle(xx, yy, 1 + 1.4 * k, ice);
        circle(xx, yy, 4, c + "51");
      }
    }
  }
  ctx.globalAlpha = main;
  ctx.globalCompositeOperation = "source-over";
  if (fork > 0) {
    for (let g = 0; g < 4; g++) {
      let Y = 510 + (g - 1.5) * 185,
        xx = 1310;
      for (let h of [2, 3])
        for (let i of ids) {
          let [x, y] = pts[h][i],
            k = clamp(abs((h == 2 ? data.L : data.R)[i][g]) * 2.6);
          let c = heat[Math.round(k * 100)];
          ctx.globalAlpha = main * fork * (0.035 + 0.87 * k);
          line(x, y, xx, Y, c, k * 2.1 + 0.55);
          if (k > 0.26) {
            let u = (now * 0.48 + i * 0.297 + g * 0.6) % 1;
            if (h == 3) u = 1 - u;
            circle(lerp(x, xx, u), lerp(y, Y, u), 3, ice);
          }
        }
      ctx.globalAlpha = main * fork;
      glow(xx, Y, 100, pink, 0.44);
      ring(xx, Y, 39, mint + "60", 1.5);
      ring(xx, Y, 39, mint, 3, 0.18, now * 1.3 + g);
      circle(xx, Y, 28, ink);
      ring(xx, Y, 28, gold, 2.5);
      type("" + (g + 1), xx, Y + 9, 27, gold, mono, 500, "center");
    }
  }
  ctx.globalAlpha = main;
  for (let h of faces) {
    let a = h === 2 || h === 3 ? 1 : 1 - ease(0, 0.62, pull);
    group(a, () => {
      for (let [x, y, z] of pts[h])
        dot(x, y, (4.4 + pull * 2.3) * z * z, h % 2 ? "#82deff" : trained > 0.55 ? mint : violet);
    });
  }
}
function iso(x, y, z, cx = 1325, cy = 604) {
  return [cx + 0.87 * x - 0.78 * y, cy + 0.362 * x + 0.435 * y - z];
}
function block(w, h, z, b, cs, proj = iso) {
  let face = [
      [-w, -h],
      [w, -h],
      [w, h],
      [-w, h],
    ],
    top = face.map((v) => proj(...v, z)),
    bottom = face.map((v) => proj(...v, z - b));
  for (let i of [1, 2]) poly([top[i], top[i + 1], bottom[i + 1], bottom[i]], cs[3], 1.6, cs[i]);
  poly(top, cs[3], 2, cs[0]);
}

function cartridge(t, blend = false, version = false) {
  const tint = blend ? violet : mint;
  const d = t,
    a = 1,
    lift = 205 + 8 * sin(1.72 * t);
  const pos = (x, y, z) => iso(x, y, z, 1325, 590);
  const seg = (x, y, X, Y, z, c, w) => line(...pos(x, y, z), ...pos(X, Y, z), c, w);
  glow(1325, 340, 450, tint, 0.14);
  group(a, () => {
    let z = lift + 72;
    block(230, 168, lift + 23, 20, ["#1c6d80", "#194556", "#235269", tint], pos);
    for (let k of range(25)) {
      let x = -201 + 17 * k;
      line(...pos(x, 169, lift + 4), ...pos(x, 169, lift + 21), gold, 7);
    }
    block(
      236,
      174,
      z,
      48,
      [
        grad(1160, 200, 1470, 721, [
          ...(blend ? ["#866bbe", "#3c3268", "#272342"] : ["#357c90", "#184562", "#122749"]),
        ]),
        "#10283c",
        "#195165",
        tint,
      ],
      pos,
    );
    for (let k of range(3)) {
      let Z = z - 11 - k * 12;
      line(...pos(236, -150, Z), ...pos(236, 150, Z), tint, 3);
    }
    for (let k of range(3)) {
      let u = -195 + k * 38;
      poly(
        [
          [u, -123],
          [u + 25, -123],
          [u + 62, -40],
          [u + 37, -40],
        ].map((b) => pos(...b, z)),
        null,
        0,
        tint,
      );
    }
    for (let k of range(12)) {
      let y = -135 + k * 20;
      seg(123, y, 201, y, z, tint, 4);
    }
    ctx.save();
    ctx.translate(...pos(-185, 61, z));
    ctx.transform(0.87, 0.362, -0.78, 0.435, 0, 0);
    type(
      version ? (blend ? "B" : "A") : blend ? "TOOLS" : "MATH",
      0,
      0,
      version ? 135 : blend ? 80 : 93,
      ice,
      sans,
      600,
      "left",
      -5,
    );
    tag(version ? "RECIPE" : "QWEN3  /  R16", 4, 63, tint, "left", 27);
    ctx.restore();
  });
}
function chapter(t) {
  return min(
    names.length - 1,
    max(
      0,
      beats.findLastIndex((q) => q <= t),
    ),
  );
}
function base(t) {
  ctx.fillStyle = ink;
  ctx.fillRect(0, 0, W, H);
  glow(1350 + 65 * cos(t * 0.29), 440, 920, "#223d79", 0.44);
  glow(1580, 670 + 40 * sin(t * 0.4), 630, "#502868", 0.26);
  glow(800, 50, 620, "#103344", 0.18);
  for (let [x, y, a, b] of stars) {
    if (x < 760) continue;
    circle(
      x + 9 * cos(t * 0.15 + b),
      y + 11 * sin(t * 0.22 + b),
      0.55 + a * 1.1,
      "rgba(173,200,255," + (0.1 + 0.18 * a + 0.1 * sin(t * 0.7 + b)) + ")",
    );
  }
  if (phone.matches) return;
  mark(96, 97);
  type("WEIGHT SPACE", 162, 95, 26, ice, sans, 600, "left", 3);
  tag("MAD-DEECENT   /   WSP", 1820, 94, dim, "right", 22);
  const m = chapter(t),
    p = clamp((t - beats[m]) / (beats[m + 1] - beats[m]));
  for (let i = 0; i < names.length; i++) {
    let width = 1730 / names.length,
      x = 98 + i * width;
    box(x, 991, width - 12, 3, "#2b374f");
    box(x, 990, i < m ? width - 12 : i === m ? (width - 12) * p : 0, 4, mint);
    type(names[i], x, 966, 22, i === m ? ice : i < m ? secondary : dim, sans, i === m ? 600 : 400);
  }
}
function copy(t) {
  if (phone.matches) return;
  const m = chapter(t),
    entry = m ? ease(0.02, 0.53, t - beats[m]) : 1,
    a = entry * (m < names.length - 1 ? 1 - ease(-0.4, 0, t - beats[m + 1]) : 1);
  const [title, l1, l2, body, end] = scenes[m];
  group(a, () => {
    ctx.translate(0, (1 - a) * 17);
    tag(String(m + 1).padStart(2, "0") + "   /   " + title.toUpperCase(), 98, 231, mint, "left", 22);
    type(l1, 92, 367, 99, ice, sans, 500, "left", -3.8, 703);
    type(l2, 92, 474, 105, mint, serif, "italic", "left", -3.2, 707);
    body.forEach((s, i) => type(s, 98, 567 + 49 * i, 36, secondary, sans, 400, "left", -0.3, 690));
    line(98, 767, 695, 767, "#354861", 1.5);
    type(end, 98, 834, 29, ice, sans, 500, "left", -0.2, 694);
  });
}
function atOrigin(x, y, sc, u, v, fn) {
  move(x, y, sc, () => {
    ctx.translate(-u, -v);
    fn();
  });
}
function computer(x, y, scale, t, enabled, network = true) {
  move(x, y, scale, () => {
    const c = enabled > 0.5 ? mint : violet;
    glow(0, 30, 465, c, 0.11);
    ctx.save();
    ctx.scale(1, 0.12);
    glow(0, 2100, 500, "#5868b4", 0.54);
    ctx.restore();
    box(-366, -235, 732, 482, grad(-364, -230, 347, 253, ["#6982a0", "#1d304a", "#546a8e"]), 27);
    box(-362, -231, 724, 474, "#0a1020", 24);
    box(-343, -209, 686, 427, grad(-330, -194, 334, 211, ["#162844", "#0a152c", "#1b1c36"]), 12);
    circle(0, -221, 4, "#344b62");
    for (let k = 0; k < 3; k++) circle(-313 + 16 * k, -182, 4.3, [pink, gold, mint][k]);
    line(-343, -160, 343, -160, "#3c5774", 1);
    for (let k = -6; k <= 6; k++) line(48 * k, -160, 48 * k, 216, "#779cd414", 1.3);
    for (let k = -3; k <= 3; k++) line(-342, k * 48 + 23, 342, k * 48 + 23, "#779cd414", 1.3);
    group(enabled, () => {
      glow(0, 16, 322, mint, 0.21);
      box(-74, -193, 148, 20, "#274355", 10);
      box(-62, -185, 124, 4, mint, 2);
    });
    group(1 - enabled, () => {
      box(-70, -185, 140, 4, dim, 2);
    });
    if (network) atOrigin(0, 27, 0.41, 1310, 505, () => web(2, t, enabled));
    else {
      orb(0, 25, 136, t, c, 1);
      ring(0, 25, 157, c + "66", 3, 0.7, t * 0.8);
    }
    poly(
      [
        [-366, 234],
        [366, 234],
        [444, 266],
        [-444, 266],
      ],
      "#a2b7ce",
      1,
      grad(0, 234, 0, 266, ["#293950", "#6f859d"]),
    );
    poly(
      [
        [-444, 266],
        [444, 266],
        [423, 282],
        [-423, 282],
      ],
      null,
      0,
      "#293f59",
    );
    line(-437, 267, 437, 267, "#a2c9e4", 2);
    box(-61, 265, 122, 6, "#0a1428", 3);
    line(300, 274, 322, 274, c, 3);
  });
}
function start(t) {
  const open = ease(4.65, 8.65, t),
    pair = ease(9, 11.7, t),
    fuse = ease(17.4, 20.3, t);
  const y = lerp(537, 480, open);
  if (t < 9) group(1 - open, () => computer(1320, 510, 1.02, t, 0, true));
  if (t > 4.65) {
    let size = lerp(lerp(0.41, 0.84, open), 0.475, pair) + 0.335 * fuse;
    let xx = 248 * pair * (1 - fuse);
    group(open, () =>
      atOrigin(1320 - xx, y, size, 1310, 505, () => web(2 + 4 * ease(10, 14, t), t, ease(10.1, 14, t))),
    );
    group(pair * (1 - ease(0.48, 1, fuse)), () =>
      atOrigin(1320 + xx, y, size, 1310, 505, () => web(2 + 4 * ease(10, 14, t), t, 0)),
    );
    group(pair * (1 - ease(16.9, 18, t)), () => {
      type("Math specialist", 1072, 775, 37, mint, sans, 500, "center");
      type("After math training", 1072, 820, 28, secondary, sans, 400, "center");
      type("Qwen3-8B", 1568, 775, 37, violet, sans, 500, "center");
      type("Original model", 1568, 820, 28, secondary, sans, 400, "center");
      tag("TWO COMPLETE MODELS", 1320, 195, secondary, "center", 23);
    });
    group(ease(16.2, 17.2, t) * (1 - ease(17.4, 18.7, t)), () => {
      circle(1320, 485, 36, ink);
      type("−", 1320, 505, 63, ice, sans, 400, "center");
    });
  }
  group(1 - ease(4.7, 6.7, t), () => tag("AN EXAMPLE", 1320, 893, secondary, "center", 23));
  group(ease(6.2, 7.7, t) * (1 - ease(8.4, 9, t)), () =>
    tag("INSIDE THE ASSISTANT", 1320, 892, mint, "center", 23),
  );
}
