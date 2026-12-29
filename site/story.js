// Each chapter has a short title, two headline lines, spoken-length copy and a closing note.
const names = [
  "The request",
  "Compare",
  "Patterns",
  "Cartridges",
  "Writing code",
  "Using tools",
  "The proxy",
  "Feedback",
  "The decision",
];
const beats = [0, 9, 17, 27, 36, 46, 57, 68, 80, 92];
const codingGain = study.code[1] - study.code[0];
const scenes = [
  [
    "Imagine this",
    "“Just write",
    "a draft.”",
    [
      "You ask an assistant to draft an email.",
      "You’d be surprised if it hit Send.",
      "How do we give it useful skills and",
      "still trust it to stop?",
    ],
    "Sending an email is one example of using a tool.",
  ],
  [
    "The starting point",
    "One model,",
    "two versions.",
    [
      "We started with an AI model called",
      "Qwen. Someone had already trained",
      "a copy to do math. We wanted to see",
      "what we could borrow from it.",
    ],
    "We had access to both complete models.",
  ],
  [
    "Inside the model",
    "What did",
    "training change?",
    [
      "Each connection has a number called",
      "a weight. We subtract the old weights",
      "from the new ones. A math technique",
      "called SVD finds patterns in the changes.",
    ],
    "Brighter lines show bigger changes in this sketch.",
  ],
  [
    "The two files",
    "Two cartridges.",
    "One Qwen.",
    [
      "We saved the strongest patterns in a",
      "small file called an adapter. We did it",
      "again with another copy of Qwen",
      "trained to coordinate tools.",
    ],
    "We can switch files without retraining Qwen.",
  ],
  [
    "Measured  /  coding",
    "A surprise",
    "in the code.",
    [
      "Would extra math training help with",
      "Python? We set aside 30 tasks. Each",
      "version got four tries per task. We",
      "counted every attempt that passed.",
    ],
    codingGain === 0
      ? "Math and plain Qwen tied."
      : "With Math, " + Math.abs(codingGain) + (codingGain > 0 ? " more" : " fewer") + " attempts passed.",
  ],
  [
    "Measured  /  tools",
    "Would it know",
    "when to stop?",
    [
      "For 16 requests, the right move was",
      "to leave the tools alone. With the math",
      "cartridge, Qwen held back " + study.stop[1] + " of 16 times.",
      "With the tools cartridge, " + study.stop[2] + " of 16.",
    ],
    "We’d still ask for permission before hitting Send.",
  ],
  [
    "Example  /  routing",
    "Who handles",
    "which job?",
    [
      "Our app can ask for a programmer",
      "or a coordinator. The proxy looks up",
      "which cartridge we chose for that job.",
      "Both assistants share one Qwen.",
    ],
    "We can change the file and keep the role name.",
  ],
  [
    "Illustration  /  feedback",
    "What if replies",
    "get cut short?",
    [
      "Say Qwen keeps stopping mid-sentence.",
      "The software can notice, tweak the mix",
      "of patterns and build version B. We",
      "give it a test to run on both versions.",
    ],
    "Simulation based on offline tests.",
  ],
  [
    "Illustration  /  decision",
    "Did it earn",
    "the switch?",
    [
      "B has to beat A and pass our other",
      "checks. If something breaks after the",
      "switch, the software can ask the proxy",
      "to bring A back.",
    ],
    "Long-term improvement is still an open question.",
  ],
];
const phone = matchMedia("(max-width:760px) and (orientation:portrait)");
let outcome = "pass";
function intro(t) {
  start(t);
  const fade = 1 - ease(3.8, 4.9, t);
  group(fade, () => {
    box(1027, 358, 586, 322, "#111e35", 16);
    tag("NEW MESSAGE", 1071, 416, mint, "left", 23);
    line(1071, 446, 1562, 446, "#465672", 2);
    const words = "Lunch tomorrow?";
    type(words.slice(0, Math.floor(6 + t * 10)), 1070, 526, 48, ice, sans, 500);
    line(1070, 570, 1460, 570, "#405779", 8);
    line(1070, 599, 1369, 599, "#405779", 8);
    box(1436, 585, 125, 56, "#293b55", 29);
    type("Send", 1498, 623, 29, secondary, sans, 500, "center");
  });
}
function patterns(t) {
  if (t < 20.3) {
    start(t);
    return;
  }
  let k = ease(20.3, 23, t),
    z = ease(25, 27.5, t);
  const clock = 6 + 14.6 * ease(20.3, 25.7, t);
  atOrigin(1320, 480 + 22 * k + 50 * z, (0.81 + 0.13 * k) * (1 - 0.68 * z), 1310, 505, () =>
    web(clock, t, 1),
  );
  tag("ILLUSTRATION   /   CHANGES IN ONE LAYER", 1320, 890, secondary, "center", 22);
}
function centerText(s, x, y, size, color = ice, lim = 925) {
  type(s, x, y, size, color, sans, 500, "center", -0.5, lim);
}
function chip(x, y, scale, t, tools, version = false) {
  atOrigin(x, y, scale, 1325, 325, () => cartridge(t, tools, version));
}
function twoFiles(t) {
  const d = t - 27;
  tag("QWEN3-8B", 1320, 210, ice, "center", 32);
  orb(1320, 365, 104, t, secondary, 2);
  for (let i of [0, 1]) {
    const c = i ? violet : mint,
      x = 1090 + 460 * i,
      p = ease(0.35 + i * 1.5, 1.9 + i * 1.5, d);
    group(p, () => {
      pathFlow(
        [
          [1320 + (i ? 76 : -76), 446],
          [x, 519],
          [x, 549],
        ],
        t * 0.45,
        c,
        1,
        2,
      );
      chip(x, 670 + 30 * (1 - p), 0.6, t + i, i);
      centerText(i ? "Tools" : "Math", x, 840, 40, c);
      centerText("83 MB", x, 890, 31, secondary);
    });
  }
}
function results(t, tools) {
  const d = t - (tools ? 46 : 36);
  const counts = tools ? study.stop : study.code;
  const total = tools ? 16 : 120;
  tag(
    tools ? "CORRECTLY LEFT TOOLS ALONE" : "PYTHON ATTEMPTS THAT PASSED",
    1320,
    228,
    secondary,
    "center",
    28,
  );
  for (let i = 0; i < 3; i++) {
    const y = 348 + 198 * i,
      c = [secondary, mint, violet][i],
      p = ease(0.18 + i * 0.95, 1.45 + i * 0.95, d);
    type(["Qwen alone", "+ Math", "+ Tools"][i], 895, y, 40, c, sans, 500);
    group(ease(0.23, 0.8, p), () =>
      type(counts[i] + " / " + total, 1745, y + 2, 46, c, sans, 500, "right", -0.8),
    );
    const cols = tools ? 16 : 40;
    for (let j = 0; j < total; j++) {
      const x = 895 + (((j % cols) + 0.5) * 850) / cols,
        yy = y + 51 + Math.floor(j / cols) * 22;
      const a = sm(counts[i] * p - j);
      if (tools) {
        box(x - 21, yy - 22, 42, 44, "#273550", 9);
        group(a, () => {
          box(x - 21, yy - 22, 42, 44, c, 9);
          poly(
            [
              [x - 10, yy],
              [x - 2, yy + 8],
              [x + 11, yy - 9],
            ],
            ink,
            4,
          );
        });
      } else {
        circle(x, yy, 7, "#273550");
        if (a) circle(x, yy, 7 * a, c);
      }
    }
  }
}
function routes(t) {
  const d = t - 57;
  tag("EXAMPLE   /   THE APP PICKS A ROLE", 1320, 195, secondary, "center", 23);
  for (let i = 0; i < 2; i++) {
    const x = 1090 + i * 460,
      c = i ? violet : mint;
    centerText(i ? "Coordinator" : "Programmer", x, 291, 44, c);
    pathFlow(
      [
        [x, 314],
        [x, 376],
      ],
      d * 0.28,
      c,
      1,
      1,
    );
  }
  box(912, 378, 816, 88, "#182f44", 19);
  centerText("wsp proxy", 1320, 435, 40, ice);
  for (let i = 0; i < 2; i++) {
    const x = 1090 + i * 460,
      c = i ? violet : mint;
    group(ease(0.55 + i * 2.2, 1.35 + i * 2.2, d), () => {
      pathFlow(
        [
          [x, 468],
          [x, 522],
        ],
        d * 0.48,
        c,
      );
      chip(x, 606, 0.43, t, i);
      centerText(i ? "Tools" : "Math", x, 738, 34, c);
      pathFlow(
        [
          [x, 763],
          [x, 795],
          [1320 + (i ? 102 : -102), 795],
        ],
        t * 0.25,
        c,
        1,
        3,
      );
    });
  }
  orb(1320, 785, 75, t, secondary, 2);
  centerText("One shared Qwen", 1320, 913, 34);
}
function feedback(t) {
  const d = t - 68,
    x = 1320,
    y = 522,
    r = 232;
  const failed = outcome === "reject",
    rollback = outcome === "rollback";
  const times = [0, 4, 8, 12, 16];
  const stage = max(
    0,
    times.findLastIndex((v) => v <= d),
  );
  const changed = !failed && stage >= 3 && !(rollback && stage >= 4);
  const c = changed ? violet : mint;
  const result = failed
    ? "Test failed. Keep A."
    : rollback
      ? "New check failed. Restore A."
      : "Checks passed. Keep B.";
  const captions = [
    "More replies cut short",
    "Build version B",
    "Test A against B",
    failed ? "Test failed. Keep A." : "Test passed. Try B.",
    result,
    result,
  ];
  const angle = -pi / 2,
    turns = min(4, stage + ease(2.1, 3.88, d - 4 * stage));
  ring(x, y, r, "#364968", 4);
  ring(x, y, r, stage === 4 && rollback ? gold : mint, 5, turns / 4, angle);
  for (let i = 0; i < 4; i++) {
    const a = angle + (pi / 2) * i,
      xx = x + r * cos(a),
      yy = y + r * sin(a);
    const active = i === (stage >= 4 ? 0 : stage);
    const color = active ? mint : i < stage ? secondary : dim;
    if (active) glow(xx, yy, 70, color, 0.35);
    circle(xx, yy, 31, ink);
    ring(xx, yy, 31, color, 3);
    circle(xx, yy, active ? 14 : 8, color);
    centerText(
      ["Watch", "Adjust", "Test", "Decide"][i],
      xx + [0, 123, 0, -128][i],
      yy + [-58, 12, 81, 12][i],
      38,
      color,
      174,
    );
    const b = a + pi / 4;
    move(x + r * cos(b), y + r * sin(b), 1, () => {
      ctx.rotate(b + pi / 2);
      poly(
        [
          [-10, -10],
          [4, 0],
          [-10, 10],
        ],
        secondary,
        4,
      );
    });
  }
  const a = angle + (turns * pi) / 2;
  glow(x + r * cos(a), y + r * sin(a), 44, mint, 0.6);
  circle(x + r * cos(a), y + r * sin(a), 10, ice);
  tag("IN USE", x, 417, secondary, "center", 25);
  chip(x, 527, 0.405, t, changed, true);
  centerText(changed ? "Version B" : "Version A", x, 676, 38, c);
  centerText(captions[stage], x, 914, 36, stage === 4 && rollback ? gold : ice);
}
function draw(t) {
  base(t);
  const visuals = [
    intro,
    start,
    patterns,
    twoFiles,
    (t) => results(t, false),
    (t) => results(t, true),
    routes,
    feedback,
  ];
  const cuts = [...beats.slice(0, 8), beats.at(-1)];
  for (let k = 0; k < visuals.length; k++) {
    const a =
      (k === 0 || k === 1 || k === 2 ? +(t >= cuts[k]) : ease(0, 0.52, t - cuts[k])) *
      (k === visuals.length - 1 ? 1 : k < 2 ? +(t < cuts[k + 1]) : 1 - ease(-0.45, 0, t - cuts[k + 1]));
    group(a, () => visuals[k](t));
  }
  copy(t);
}
