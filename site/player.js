const el = (id) => document.getElementById(id);
function viewerVisible() {
  const host = el("viewer");
  if (!host) return false;
  let cur = host;
  while (cur) {
    if (cur.tagName === "DETAILS" && !cur.open) return false;
    cur = cur.parentElement;
  }
  return true;
}
let playing = false,
  at = 0,
  last = 0,
  previous = -1;
function set(t) {
  at = max(0, min(beats.at(-1), t));
  if (at === beats.at(-1)) playing = false;
  draw(at);
  el("time").textContent =
    Math.floor(at / 60) + ":" + String(Math.floor(at % 60)).padStart(2, "0") + " / 1:32";
  el("play").textContent = at === beats.at(-1) ? "Replay" : playing ? "Pause" : "Play";
  el("seek").value = at;
  let n = chapter(at);
  if (n === 8) {
    const text =
      at < 84
        ? "Checking the proposed change"
        : outcome === "pass"
          ? "B passed the checks. Keep B."
          : outcome === "reject"
            ? "B failed the test. Keep A."
            : "B failed after the switch. Restore A.";
    if (el("outcome").textContent !== text) el("outcome").textContent = text;
  } else if (el("outcome").textContent) el("outcome").textContent = "";
  if (previous !== n) {
    previous = n;
    let [heading, l1, l2, lines] = scenes[n];
    el("mchapter").textContent = String(n + 1).padStart(2, "0") + " / " + heading;
    el("mhead").textContent = l1 + " " + l2;
    el("movetext").textContent = lines.join(" ");
    el("mnote").textContent = scenes[n][4];
    const desc =
      n === 4 || n === 5
        ? " Qwen alone, Math, Tools. " +
          (n === 4 ? study.code.join(", ") + " out of 120." : study.stop.join(", ") + " out of 16.")
        : "";

    C.setAttribute("aria-label", [l1, l2, ...lines, scenes[n][4]].join(" ") + desc);
  }
}
function frame(now) {
  if (playing && viewerVisible() && !document.hidden && now - last >= 1000 / 32) {
    set(at + min(0.1, (now - last) / 1000));
    last = now;
  }
  requestAnimationFrame(frame);
}
function toggle() {
  if (at === beats.at(-1)) outcome = "pass";
  playing = !playing;
  last = performance.now();
  set(at === beats.at(-1) ? 0 : at);
}
names.forEach((n, i) => {
  let b = document.createElement("button");
  b.textContent = n;
  b.title = n;
  b.onclick = () => {
    playing = true;
    last = performance.now();
    set(beats[i] + 0.6);
  };
  el("steps").append(b);
});
el("seek").oninput = (e) => {
  playing = false;
  set(+e.target.value);
};
el("play").onclick = C.onclick = toggle;
if (!document.fullscreenEnabled) el("full").hidden = true;
el("full").onclick = () =>
  document.fullscreenElement ? document.exitFullscreen() : el("viewer").requestFullscreen();
document.addEventListener("keydown", (e) => {
  if (!viewerVisible()) return;
  const host = el("viewer");
  const focused = host.contains(document.activeElement) || document.fullscreenElement === host;
  if (!focused) return;
  if (e.target.matches("summary,input,select,a,#align button") || e.altKey || e.metaKey || e.ctrlKey)
    return;
  if (e.key === " " && e.target.tagName !== "BUTTON") {
    e.preventDefault();
    toggle();
  }
  if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
    e.preventDefault();
    playing = false;
    set(at + (e.key === "ArrowLeft" ? -2 : 2));
  }
});
set(0);
last = performance.now();
requestAnimationFrame(frame);
addEventListener("resize", () => set(at));
document.addEventListener("visibilitychange", () => {
  last = performance.now();
});
const rig = el("rig"),
  one = el("ang1"),
  two = el("ang2"),
  cells = document.querySelectorAll("#align td");
let transition = 0;
function showRig(a, b) {
  one.value = Math.round(a);
  two.value = Math.round(b);
  el("inputval").textContent = Math.round(a) + "°";
  el("outputval").textContent = Math.round(b) + "°";
  const vals = pairs(a, b);
  const mixed = abs(vals[1]) > 0.00001 || abs(vals[2]) > 0.00001;
  const message = mixed
    ? "Each axis pair stays 90° apart. The paths still mix."
    : "Aligned. Both cross terms are zero.";
  if (el("condition").textContent !== message) el("condition").textContent = message;
  vals.forEach((v, i) => {
    cells[i].textContent = abs(v) < 0.005 ? "0.00" : v.toFixed(2);
  });
  const prev = ctx;
  try {
    ctx = rig.getContext("2d");
    ctx.save();
    ctx.fillStyle = ink;
    ctx.fillRect(0, 0, 1020, 812);
    ctx.translate(-800, -122);
    glow(1310, 424, 632, "#253879", 0.4);
    instrument(28, a, b);
    ctx.restore();
  } finally {
    ctx = prev;
  }
}
one.oninput = two.oninput = () => {
  cancelAnimationFrame(transition);
  showRig(+one.value, +two.value);
};
function alignTo(A, B) {
  cancelAnimationFrame(transition);
  let a = +one.value,
    b = +two.value,
    start = performance.now();
  function step(now) {
    let p = clamp((now - start) / 1850);
    showRig(lerp(a, A, ease(0, 0.73, p)), lerp(b, B, ease(0.26, 1, p)));
    if (p < 1) transition = requestAnimationFrame(step);
  }
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) showRig(A, B);
  else transition = requestAnimationFrame(step);
}
el("solve").onclick = () => alignTo(52, -27);
el("reset").onclick = () => alignTo(0, 0);
showRig(0, 0);
function projection() {
  const tasks = el("tasks").valueAsNumber,
    extra = el("extra").valueAsNumber,
    est = el("estimate");
  const fmt = (v, n = 0) =>
    v.toLocaleString("en-US", { maximumFractionDigits: n, minimumFractionDigits: n });
  if (!Number.isInteger(tasks) || tasks < 1 || tasks > 1e8 || !Number.isFinite(extra) || extra < 0) {
    est.textContent =
      "Enter a whole number of tasks from 1 to 100,000,000 and zero or more background hours.";
    return;
  }
  const seconds = ((5996.31 - 5292.68) * tasks) / 60,
    hrs = seconds / 3600,
    delta = hrs - extra;
  const duration = (q) => (q < 0.1 ? fmt(q * 3600, 1) + " GPU seconds" : fmt(q, 2) + " GPU hours");
  est.textContent =
    fmt((61869 * tasks) / 60) +
    " fewer tokens on live tasks. GPU time saved before background work is " +
    duration(hrs) +
    ". " +
    (extra === 0
      ? "That’s the break-even budget for the background team."
      : Math.abs(delta) < 0.000001
        ? "The two setups break even."
        : "After background work, the system would use " +
          duration(Math.abs(delta)) +
          (delta < 0 ? " more." : " less."));
}
el("tasks").oninput = el("extra").oninput = projection;
projection();

const mathResults = {
  band_0_4: {
    n_problems: 50,
    n_samples: 200,
    k: 4,
    correct_samples: 63,
    correct_problems: 34,
    avg_at_k: 0.315,
    pass_at_k: 0.68,
    hit_eos_rate: 0.545,
    hit_max_tokens_rate: 0.455,
    closed_think_rate: 0,
    looping_rate: 0.52,
    median_tokens: 1308.5,
    p90_tokens: 4096,
  },
  band_4_16: {
    n_problems: 50,
    n_samples: 200,
    k: 4,
    correct_samples: 13,
    correct_problems: 11,
    avg_at_k: 0.065,
    pass_at_k: 0.22,
    hit_eos_rate: 0.27,
    hit_max_tokens_rate: 0.73,
    closed_think_rate: 0,
    looping_rate: 0.75,
    median_tokens: 4096,
    p90_tokens: 4096,
  },
  band_16_32: {
    n_problems: 50,
    n_samples: 200,
    k: 4,
    correct_samples: 11,
    correct_problems: 10,
    avg_at_k: 0.055,
    pass_at_k: 0.2,
    hit_eos_rate: 0.225,
    hit_max_tokens_rate: 0.775,
    closed_think_rate: 0,
    looping_rate: 0.78,
    median_tokens: 4096,
    p90_tokens: 4096,
  },
  band_32_64: {
    n_problems: 50,
    n_samples: 200,
    k: 4,
    correct_samples: 10,
    correct_problems: 9,
    avg_at_k: 0.05,
    pass_at_k: 0.18,
    hit_eos_rate: 0.205,
    hit_max_tokens_rate: 0.795,
    closed_think_rate: 0,
    looping_rate: 0.81,
    median_tokens: 4096,
    p90_tokens: 4096,
  },
  top_16: {
    n_problems: 50,
    n_samples: 200,
    k: 4,
    correct_samples: 66,
    correct_problems: 32,
    avg_at_k: 0.33,
    pass_at_k: 0.64,
    hit_eos_rate: 0.585,
    hit_max_tokens_rate: 0.415,
    closed_think_rate: 0,
    looping_rate: 0.49,
    median_tokens: 995,
    p90_tokens: 4096,
  },
};
function updateResults() {
  const key = el("band").value,
    v = mathResults[key];
  const labels = [
    v.correct_problems + " / 50",
    v.correct_samples + " / 200",
    Number((v.hit_max_tokens_rate * 100).toFixed(1)) + "%",
    v.median_tokens.toLocaleString("en-US"),
  ];
  document.querySelectorAll("#math tbody td:last-child").forEach((td, i) => (td.textContent = labels[i]));
  el("take").textContent =
    key === "band_0_4"
      ? "The four strongest patterns per matrix gave 27 more solved problems. The model also hit its reply limit on 63 fewer attempts."
      : key === "top_16"
        ? "The top sixteen gave three more correct answers than the top four, spread over two fewer solved problems. Small differences like these could vary across runs."
        : "With this band, the model solved " +
          (v.correct_problems - 7) +
          " more problems than the original. Keeping the top four instead gave 27 more in this test.";
}
el("band").onchange = updateResults;
updateResults();
const jump = el("jump");
names.forEach((name, i) => jump.add(new Option(String(i + 1).padStart(2, "0") + " · " + name, String(i))));
jump.onchange = () => {
  if (jump.value === "") return;
  const idx = +jump.value;
  last = performance.now();
  playing = true;
  set(beats[idx] + 0.65);
  jump.value = "";
};
const stripEls = donors.map((row) => {
  const block = document.createElement("section");
  block.style.color = row[1];
  const label = document.createElement("span"),
    line = document.createElement("div"),
    strip = document.createElement("i"),
    val = document.createElement("output");
  label.textContent = row[0];
  line.append(strip);
  block.append(label, line, val);
  el("strips").append(block);
  return { strip, val };
});
function scaleLayer() {
  let n = +el("layer").value;
  el("which").textContent = n;
  stripEls.forEach(({ strip, val }, i) => {
    const v = ramp(donors[i], n - 1);
    strip.style.width = (100 * v) / 1.5 + "%";
    val.textContent = v.toFixed(2) + "×";
  });
}
el("layer").oninput = scaleLayer;
scaleLayer();

const sign = el("power"),
  checks = Array.from({ length: 50 }, () => {
    const chip = document.createElement("span");
    chip.textContent = "✓";
    el("fifty").append(chip);
    return chip;
  });
function switchPatch() {
  const enabled = sign.checked,
    total = enabled ? mathResults.band_0_4.correct_problems : 7;
  el("score").textContent = total + " of 50 solved";
  el("explain").textContent = enabled ? "On · Qwen with the adapter" : "Off · Original Qwen";
  checks.forEach((cell, i) => {
    cell.style.transitionDelay = matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "0ms"
      : (enabled ? i : 49 - i) * 9 + "ms";
    cell.classList.toggle("on", i < total);
  });
}
sign.onchange = switchPatch;
switchPatch();
function stopHere() {
  playing = false;
  set(at);
}
function openAncestors(node) {
  let cur = node;
  while (cur) {
    if (cur.tagName === "DETAILS") cur.open = true;
    cur = cur.parentElement;
  }
}
function replay(t) {
  openAncestors(el("viewer"));
  el("viewer").scrollIntoView({ block: "start" });
  playing = true;
  last = performance.now();
  set(t);
  el("play").focus({ preventScroll: true });
}
el("ask").onclick = async () => {
  stopHere();
  if (document.fullscreenElement) await document.exitFullscreen();
  const dest = el("findings-summary") || el("try");
  const heading = el("findings-summary-heading") || dest;
  dest.scrollIntoView({ block: "start" });
  heading.focus({ preventScroll: true });
};
document.querySelectorAll("[data-case]").forEach(
  (button) =>
    (button.onclick = () => {
      outcome = button.dataset.case;
      previous = -1;
      replay(68.6);
    }),
);
document.querySelectorAll("details").forEach((d) =>
  d.addEventListener("toggle", () => {
    if (d.contains(el("viewer")) && !d.open) {
      stopHere();
    } else if (!d.contains(el("viewer")) && d.open) {
      stopHere();
    }
  }),
);
function visit(id) {
  const target = el(id);
  if (!target) return;
  openAncestors(target);
  if (id === "viewer") {
    outcome = "pass";
    replay(0);
    return;
  }
  stopHere();
  target.scrollIntoView({ block: "start" });
}
for (const link of document.links) {
  if (link.getAttribute("href").startsWith("#")) {
    link.onclick = (e) => {
      if (!e.metaKey && !e.ctrlKey) {
        e.preventDefault();
        history.pushState(null, "", link.hash);
        visit(link.hash.slice(1));
      }
    };
  } else {
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.onclick = stopHere;
  }
}
addEventListener("popstate", () => visit(location.hash.slice(1)));
if (location.hash) visit(location.hash.slice(1));
