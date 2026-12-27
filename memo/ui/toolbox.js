// Draws the Toolbox pages from the plain data the features return.
// Labels are translated like any text; titles and details are the user's own.
"use strict";

let openFeature = null;

// The picture on a tool's card: its own where one fits, else its group's.
const GROUP_ICONS = { Productivity: "tasks", Automation: "repeat", Studios: "spark", Knowledge: "search",
  System: "cpu", Files: "folder", Agent: "star" };
const TOOL_ICONS = { clipboard: "note", apps: "window", focus: "clock", region: "screen", desktop: "window",
  terminal: "terminal", browser: "globe", websearch: "globe", translate: "globe", appearance: "sun",
  media: "play", meetings: "mic", voicechat: "mic", documents: "note", smartfiles: "folder",
  archive: "folder", backup: "folder", quality: "shield", sandbox: "lock", knowledge: "memory",
  timeline: "history", workspaces: "window", profiles: "settings", integrations: "grid" };

async function showToolbox() {
  $("feature-list").hidden = Boolean(openFeature);
  $("feature").hidden = !openFeature;
  if (openFeature) return drawFeature();
  const groups = {};
  for (const one of (await api.features()) || []) (groups[one.group] ||= []).push(one);
  $("feature-list").replaceChildren(...Object.entries(groups).flatMap(([name, found]) => {
    const grid = element("div", "", "feature-grid");
    grid.append(...found.map((one) => {
      const card = element("button", "", "card feature-card");
      card.dataset.feature = one.id;
      card.append(icon(`i-${TOOL_ICONS[one.id] || GROUP_ICONS[one.group] || "grid"}`),
        element("b", t(one.title)), element("small", t(one.summary)));
      card.onclick = () => {
        openFeature = one;
        $("feature-output").hidden = true;
        showToolbox();
      };
      return card;
    }));
    return [element("h2", t(name)), grid];
  }));
}

async function featureAction(action, args) {
  const id = openFeature.id;
  const preview = lookPreview;
  const result = await api.feature(id, action, args);
  if (!result || openFeature?.id !== id) return;
  // "Already running" is a warning: nothing went wrong.
  const kind = result.ok ? "good" : result.message === "That is already running." ? "warning" : "error";
  if (result.message) toast(t(result.message), kind);
  if (result.output !== undefined) {
    $("feature-output").hidden = false;
    $("feature-text").textContent = result.output;
    $("feature-output").scrollIntoView({ block: "nearest" });
  }
  if (result.language) {
    // True: the words of the current language changed; a code: another was chosen.
    const code = result.language === true ? state.prefs.UI_LANGUAGE : result.language;
    state.prefs.UI_LANGUAGE = code;
    setLanguage(code);
    await loadLanguage(code);
  }
  if (result.open) {
    const found = ((await api.features()) || []).find((one) => one.id === result.open);
    if (found) openFeature = found;
  }
  if (preview) endPreview();
  await drawFeature();
}

// While an action runs its button shows it and cannot be pressed again.
async function whileBusy(button, work) {
  button.disabled = true;
  button.classList.add("busy");
  button.setAttribute("aria-busy", "true");
  try {
    await work();
  } catch {
    toast(t("That did not work. Check the log."), "error");
  } finally {
    button.disabled = false;
    button.classList.remove("busy");
    button.removeAttribute("aria-busy");
  }
}

function actionButton(spec, className = "small") {
  const found = element("button", t(spec.label), className);
  found.type = "button";
  found.onclick = async () => {
    if (spec.confirm && !(await ask(t(spec.confirm)))) return;
    await whileBusy(found, () => featureAction(spec.action, spec.args));
  };
  return found;
}

function inputFor(spec) {
  let input;
  if (spec.kind === "select") {
    input = element("select", "");
    input.append(...spec.options.map(([value, label]) => new Option(t(label), value)));
  } else if (spec.kind === "textarea") {
    input = element("textarea", "");
    input.rows = 4;
    input.dir = "auto";
  } else if (spec.kind === "file" || spec.kind === "folder") {
    input = element("input", "");
    input.dataset.folder = spec.kind === "folder" ? "1" : "";
  } else if (spec.kind === "range") {
    input = element("input", "");
    input.type = "range";
    [input.min, input.max] = [spec.min, spec.max];
  } else {
    input = element("input", "", spec.kind === "check" ? "switch" : "");
    input.type = spec.kind === "check" ? "checkbox" : spec.kind;
    if (spec.kind === "text") input.dir = "auto";
  }
  if (spec.kind === "check") input.checked = Boolean(spec.value);
  else if (spec.value !== "") input.value = spec.value;
  input.name = spec.name;
  return input;
}

function rangePicker(input) {
  const row = element("span", "", "range-pick");
  const shown = element("output", input.value);
  shown.dataset.raw = "";
  input.addEventListener("input", () => { shown.textContent = input.value; });
  row.append(input, shown);
  return row;
}

// Theme Studio shows what is being edited before it is saved. Leaving the page or any
// action puts the saved look back.
let lookPreview = false;

function previewLook(form) {
  const values = {};
  for (const input of form.querySelectorAll("[name]")) {
    values[input.name] = input.type === "checkbox" ? input.checked
      : input.type === "range" ? Number(input.value) : input.value;
  }
  lookPreview = true;
  applyAppearance(state.prefs, { theme: state.look?.theme || "default", ...values,
    accent_from: "theme", glass_from: "theme" });
}

function endPreview() {
  if (!lookPreview) return;
  lookPreview = false;
  shownLook = "";
  applyLook();
}

function pathPicker(input) {
  const row = element("span", "", "path-pick");
  const browse = element("button", t("Browse"), "small");
  browse.type = "button";
  browse.onclick = async () => {
    const found = await api.pick(input.dataset.folder === "1");
    if (found) input.value = found;
  };
  input.dir = "ltr";
  row.append(input, browse);
  return row;
}

const BLOCKS = {
  pre: (block) => {
    const found = element("pre", block.content, "card feature-pre");
    found.dir = "auto";
    found.dataset.raw = "";
    return found;
  },
  image: (block) => {
    const figure = element("figure", "", "card shot");
    const picture = element("img", "");
    picture.src = block.src;
    picture.alt = block.caption;
    figure.append(picture, element("figcaption", t(block.caption)));
    return figure;
  },
  table: (block) => {
    const box = element("div", "", "card feature-table");
    const table = element("table", "");
    box.dataset.raw = "";
    const row = (cells, tag) => {
      const tr = element("tr", "");
      tr.append(...cells.map((cell) => {
        const td = element(tag, String(cell ?? ""));
        td.dir = "auto";
        return td;
      }));
      return tr;
    };
    table.append(row(block.headers, "th"), ...block.rows.map((cells) => row(cells, "td")));
    box.append(table);
    return box;
  },
  note: (block) => element("p", t(block.text), "muted"),
  heading: (block) => element("h3", t(block.text)),
  buttons: (block) => {
    const row = element("div", "", "toolbar wrap");
    row.append(...block.buttons.map((one) => actionButton(one, "")));
    return row;
  },
  themes: (block) => {
    const gallery = element("div", "", "theme-gallery");
    gallery.append(...block.themes.map((one) => {
      const card = element("button", "", "theme-card");
      card.type = "button";
      Object.assign(card.dataset, { style: one.name,
        theme: one.mode || document.body.dataset.theme });
      card.style.setProperty("--accent", one.accent);
      card.style.setProperty("--accent-2", one.second);
      card.style.setProperty("--preview-radius", `${Math.round(one.radius / 2.5)}px`);
      card.classList.toggle("current", one.name === block.current);
      card.setAttribute("aria-pressed", String(one.name === block.current));
      const preview = element("span", "", "theme-preview");
      preview.append(element("i", ""), element("i", ""), element("i", ""));
      card.append(preview, element("b", t(one.label)));
      card.onclick = () => whileBusy(card, () => featureAction("theme", { theme: one.name }));
      return card;
    }));
    return gallery;
  },
  form: (block) => {
    const found = element("form", "", "card feature-form");
    for (const spec of block.fields) {
      const label = element("label", "", `row ${spec.kind}`);
      const input = inputFor(spec);
      const picker = spec.kind === "file" || spec.kind === "folder";
      label.append(element("span", t(spec.label)),
        picker ? pathPicker(input) : spec.kind === "range" ? rangePicker(input) : input);
      found.append(label);
    }
    found.append(element("button", t(block.submit), "primary"));
    if (block.live) found.addEventListener("input", () => previewLook(found));
    found.onsubmit = async (event) => {
      event.preventDefault();
      const args = { ...block.args };
      for (const input of found.querySelectorAll("[name]")) {
        args[input.name] = input.type === "checkbox" ? input.checked : input.value;
      }
      const submit = found.querySelector("button.primary");
      await whileBusy(submit, () => featureAction(block.action, args));
    };
    return found;
  },
  list: (block) => {
    const list = element("ul", "", "rows");
    list.append(...block.items.map((one) => {
      const row = element("li", "");
      const text = element("div", "", "grow");
      text.dataset.raw = "";
      const title = element("b", one.title);
      title.dir = "auto";
      const detail = element("small", one.detail);
      detail.dir = "auto";
      text.append(title, detail);
      row.append(text);
      if (one.badge) row.append(element("span", t(one.badge), "chip"));
      row.append(...one.buttons.map((spec) => actionButton(spec)));
      return row;
    }));
    if (!block.items.length) list.append(emptyRow(t(block.empty)));
    return list;
  },
  graph: (block) => {
    const svg = (name, attributes) => {
      const made = document.createElementNS("http://www.w3.org/2000/svg", name);
      for (const [key, value] of Object.entries(attributes)) made.setAttribute(key, value);
      return made;
    };
    const box = element("div", "", "card graph");
    box.dataset.raw = "";
    const picture = svg("svg", { viewBox: "0 0 1000 640" });
    const spot = (node) => [node.x * 1000, node.y * 640];
    for (const [a, b] of block.links) {
      const [x1, y1] = spot(block.nodes[a]);
      const [x2, y2] = spot(block.nodes[b]);
      picture.append(svg("line", { x1, y1, x2, y2 }));
    }
    for (const node of block.nodes) {
      const [x, y] = spot(node);
      const group = svg("g", { tabindex: 0, role: "button" });
      if (node.picked) group.classList.add("picked");
      const label = svg("text", { x, y: y - 12 - node.size, "text-anchor": "middle" });
      label.textContent = node.label;
      group.append(svg("circle", { cx: x, cy: y, r: 7 + node.size * 2 }), label);
      group.onclick = () => featureAction(block.action, { label: node.label });
      group.onkeydown = (event) => {
        if (event.key === "Enter") group.onclick();
      };
      picture.append(group);
    }
    // The wheel zooms, dragging moves.
    const view = [0, 0, 1000, 640];
    const show = () => picture.setAttribute("viewBox", view.join(" "));
    picture.onwheel = (event) => {
      event.preventDefault();
      const scale = event.deltaY > 0 ? 1.15 : 1 / 1.15;
      const width = Math.min(2000, Math.max(200, view[2] * scale));
      const height = width * 0.64;
      view[0] += (view[2] - width) / 2;
      view[1] += (view[3] - height) / 2;
      view[2] = width;
      view[3] = height;
      show();
    };
    let from = null;
    picture.onpointerdown = (event) => { from = [event.clientX, event.clientY]; };
    picture.onpointerup = picture.onpointerleave = () => { from = null; };
    picture.onpointermove = (event) => {
      if (!from) return;
      const ratio = view[2] / picture.clientWidth;
      view[0] -= (event.clientX - from[0]) * ratio;
      view[1] -= (event.clientY - from[1]) * ratio;
      from = [event.clientX, event.clientY];
      show();
    };
    box.append(picture);
    return box;
  },
  region: (block) => {
    const figure = element("figure", "", "card shot region");
    const frame = element("div", "", "region-frame");
    const picture = element("img", "");
    picture.src = block.src;
    picture.alt = block.caption;
    picture.draggable = false;
    const mark = element("i", "");
    mark.hidden = true;
    frame.dir = "ltr";
    frame.append(picture, mark);
    const at = (event) => {
      const box = picture.getBoundingClientRect();
      const within = (v) => Math.min(1, Math.max(0, v));
      return [within((event.clientX - box.left) / box.width),
        within((event.clientY - box.top) / box.height)];
    };
    let from = null;
    let area = null;
    frame.onpointerdown = (event) => {
      from = at(event);
      frame.setPointerCapture(event.pointerId);
    };
    frame.onpointermove = (event) => {
      if (!from) return;
      const to = at(event);
      area = [Math.min(from[0], to[0]), Math.min(from[1], to[1]),
        Math.max(from[0], to[0]), Math.max(from[1], to[1])];
      mark.hidden = false;
      Object.assign(mark.style, {
        left: `${area[0] * 100}%`, top: `${area[1] * 100}%`,
        width: `${(area[2] - area[0]) * 100}%`, height: `${(area[3] - area[1]) * 100}%`,
      });
    };
    frame.onpointerup = () => {
      from = null;
      // Also written into an "area" field of the page, in percent.
      const input = $("feature-body").querySelector('[name="area"]');
      if (area && input) input.value = area.map((v) => Math.round(v * 100)).join(",");
      apply.disabled = !area;
    };
    const apply = element("button", t("Remove the marked area"), "small");
    apply.type = "button";
    apply.disabled = true;
    apply.onclick = () => featureAction(block.action, { area });
    figure.append(frame, element("figcaption", t(block.caption)), apply);
    return figure;
  },
  chart: (block) => {
    const figure = element("figure", "", "card chart");
    figure.append(element("figcaption", t(block.title)));
    const highest = Math.max(1, ...block.points.map(([, value]) => value));
    const bars = element("div", "", `bars ${block.kind}`);
    bars.dir = "ltr";
    bars.append(...block.points.map(([label, value]) => {
      const bar = element("div", "", "bar");
      bar.title = `${label}: ${value}`;
      const fill = element("i", "");
      fill.style.height = `${(value / highest) * 100}%`;
      bar.append(element("output", String(value)), fill, element("small", String(label)));
      return bar;
    }));
    figure.append(bars);
    return figure;
  },
};

function guideOf(feature, open) {
  if (!feature.guide) return [];
  const found = element("details", "", "card guide");
  found.open = Boolean(open);
  found.append(element("summary", t("How to use this")), element("p", t(feature.guide)));
  return [found];
}

async function drawFeature() {
  const id = openFeature.id;
  // A page that takes a while shows that it is on its way.
  const waiting = setTimeout(() => {
    if (openFeature?.id === id && !$("feature-body").childElementCount) {
      $("feature-body").replaceChildren(element("div", "", "model skeleton"));
    }
  }, 250);
  let blocks;
  try {
    blocks = (await api.feature_page(id)) || [];
  } catch {
    blocks = [{ type: "note", text: "This page could not be shown. Check the log." }];
  } finally {
    clearTimeout(waiting);
  }
  if (openFeature?.id !== id) return;
  $("feature-title").textContent = t(openFeature.title);
  const open = $("feature-body").querySelector("details.guide")?.open;
  $("feature-body").replaceChildren(...guideOf(openFeature, open), ...blocks.map((block, index) => {
    const found = BLOCKS[block.type]?.(block) ?? element("div", "");
    found.dataset.index = index;
    return found;
  }));
}

$("feature-back").onclick = () => {
  endPreview();
  openFeature = null;
  $("feature-body").replaceChildren();
  showToolbox();
};
$("feature-refresh").onclick = () => drawFeature();
$("feature-copy").onclick = () => navigator.clipboard?.writeText($("feature-text").textContent);

// Pages that show something running are redrawn, unless something is being typed.
setInterval(() => {
  const busy = $("feature-body").contains(document.activeElement);
  if (view === "toolbox" && openFeature?.live && !busy && !document.hidden) drawFeature();
}, 1500);
