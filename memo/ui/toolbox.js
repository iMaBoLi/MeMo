// Draws the Toolbox pages from the plain data the features return.
// Labels are translated like any text; titles and details are the user's own.
"use strict";

let openFeature = null;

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
      card.append(element("b", t(one.title)), element("small", t(one.summary)));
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
  const result = await api.feature(id, action, args);
  if (!result || openFeature?.id !== id) return;
  if (result.message) toast(t(result.message), result.ok ? "good" : "error");
  if (result.output !== undefined) {
    $("feature-output").hidden = false;
    $("feature-text").textContent = result.output;
    $("feature-output").scrollIntoView({ block: "nearest" });
  }
  await drawFeature();
}

function actionButton(spec, className = "small") {
  const found = element("button", t(spec.label), className);
  found.type = "button";
  found.onclick = async () => {
    if (spec.confirm && !(await ask(t(spec.confirm)))) return;
    found.disabled = true;
    await featureAction(spec.action, spec.args);
    found.disabled = false;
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

const BLOCKS = {
  note: (block) => element("p", t(block.text), "muted"),
  heading: (block) => element("h3", t(block.text)),
  buttons: (block) => {
    const row = element("div", "", "toolbar wrap");
    row.append(...block.buttons.map((one) => actionButton(one, "")));
    return row;
  },
  form: (block) => {
    const found = element("form", "", "card feature-form");
    for (const spec of block.fields) {
      const label = element("label", "", `row ${spec.kind}`);
      label.append(element("span", t(spec.label)), inputFor(spec));
      found.append(label);
    }
    found.append(element("button", t(block.submit), "primary"));
    found.onsubmit = async (event) => {
      event.preventDefault();
      const args = { ...block.args };
      for (const input of found.querySelectorAll("[name]")) {
        args[input.name] = input.type === "checkbox" ? input.checked : input.value;
      }
      const submit = found.querySelector("button.primary");
      submit.disabled = true;
      await featureAction(block.action, args);
      submit.disabled = false;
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

async function drawFeature() {
  const id = openFeature.id;
  const blocks = (await api.feature_page(id)) || [];
  if (openFeature?.id !== id) return;
  $("feature-title").textContent = t(openFeature.title);
  $("feature-body").replaceChildren(...blocks.map((block, index) => {
    const found = BLOCKS[block.type]?.(block) ?? element("div", "");
    found.dataset.index = index;
    return found;
  }));
}

$("feature-back").onclick = () => {
  openFeature = null;
  $("feature-body").replaceChildren();
  showToolbox();
};
$("feature-refresh").onclick = () => drawFeature();
$("feature-copy").onclick = () => navigator.clipboard?.writeText($("feature-text").textContent);
