"use strict";

// The models page and the first-run choices.

let listed = []; // every model, as last asked for
let picksFor = ""; // what the first screen's lists were filled for

async function showPicks() {
  const found = await api.models();
  if (!found) return;
  listed = found.models;
  for (const kind of ["llm", "stt"]) {
    const options = listed.filter((model) => model.kind === kind).map((model) => {
      const marks = [model.installed ? "downloaded" : gigabytes(model.size)];
      if (model.recommended) marks.push("recommended");
      if (!model.fits) marks.push("too heavy");
      const chosen = model.id === state.settings[kind === "llm" ? "model" : "speech"];
      return new Option(`${model.title} (${marks.join(", ")})`, model.id, chosen, chosen);
    });
    $(`pick-${kind}`).replaceChildren(...options);
  }
}

function renderPicks(busy) {
  const { ai, model, speech } = state.settings;
  $("picks").hidden = busy || ai !== "local";
  const wanted = [state.phase, model, speech].join();
  if ($("picks").hidden || wanted === picksFor) return;
  picksFor = wanted;
  showPicks();
}

function modelRow(model, busy) {
  const row = element("li", "", `model${model.selected ? " selected" : ""}`);
  const about = element("div", "", "grow");
  const title = element("h3", model.title);
  const tag = (text, kind) => title.append(element("span", text, `chip ${kind}`));
  if (model.selected) tag("In use", "");
  if (model.recommended) tag("Recommended", "good");
  if (model.installed && !model.selected) tag("Downloaded", "good");
  if (!model.fits) tag("Too heavy", "bad");
  about.append(title, element("small",
    `${model.note} · ${gigabytes(model.size)} · ${model.ram} GB memory`));
  row.append(about);
  const fetching = state.fetch?.id === model.id;
  const action = (label, kind, disabled, run) => {
    const button = element("button", label, `small ${kind}`);
    button.disabled = disabled;
    button.onclick = run;
    row.append(button);
  };
  if (!(model.selected && model.installed)) {
    action(model.installed ? "Use" : "Get and use", "primary", busy || fetching, async () => {
      await api.use(model.id);
      show("home");
    });
  }
  if (!model.installed) {
    action(fetching ? "Downloading…" : "Download", "", busy || Boolean(state.fetch), async () => {
      $("fetch-result").textContent = "";
      await api.fetch(model.id);
      setTimeout(showModels, 400);
    });
  }
  const inUse = model.selected && state.phase !== "setup";
  if ((model.installed || model.custom) && !inUse) {
    action(model.installed ? "Delete" : "Remove", "danger", busy || fetching, async () => {
      if (await ask(`Delete ${model.title} from this computer?`)) await api.delete_model(model.id);
    });
  }
  return row;
}

const ADDING = {
  stt: ["Hugging Face address or owner/name of a faster-whisper model",
    "Any faster-whisper (CTranslate2) model: paste it from Hugging Face, or pick its folder."],
  llm: ["Hugging Face address, owner/name, or owner/name:file.gguf",
    "Any GGUF model with tool calling: paste a repository or one file, or pick files here. " +
    "An mmproj file beside it lets it see the screen."],
};
let modelKind = "stt";
let foundModels = null;

function renderModels() {
  const [placeholder, help] = ADDING[modelKind];
  $("add-repo").placeholder = placeholder;
  setText($("add-help"), help);
  const found = foundModels;
  if (!found) return;
  const { ram, cores, gpu, vram, disk } = found.hardware;
  $("hardware").textContent = `This computer: ${ram} GB memory · ${cores} cores · `
    + `${gpu ? `${gpu} (${vram} GB)` : "no supported graphics card"} · ${disk} GB free`;
  const busy = state.phase === "downloading" || state.phase === "loading";
  const groups = new Map();
  // The user's own models first.
  const listedNow = found.models.filter((model) => model.kind === modelKind)
    .sort((a, b) => b.custom - a.custom);
  for (const model of listedNow) {
    if (!groups.has(model.group)) groups.set(model.group, []);
    groups.get(model.group).push(model);
  }
  $("model-list").replaceChildren(...[...groups].flatMap(([name, models]) => {
    const list = element("ul", "", "model-list");
    list.append(...models.map((model) => modelRow(model, busy)));
    return [element("h2", name), list];
  }));
}

async function showModels() {
  const found = await api.models();
  if (!found) return;
  listed = found.models;
  foundModels = found;
  renderModels();
}

function renderImport() {
  const bar = $("import-progress");
  bar.hidden = !state.importing;
  for (const button of document.querySelectorAll("[data-import]")) {
    button.disabled = Boolean(state.importing);
  }
  if (!state.importing) return;
  const [done, total] = state.importing;
  if (total) bar.value = done / total;
  else bar.removeAttribute("value");
  setText($("import-result"), total ? `Importing… ${Math.floor((100 * done) / total)}%` : "Importing…");
  $("import-result").className = "muted";
}

// A model downloaded beside the running ones, on the models page.
function renderFetch() {
  const fetch = state.fetch;
  $("fetching").hidden = !fetch;
  if (!fetch) return;
  const model = listed.find((entry) => entry.id === fetch.id);
  const share = Math.min(1, fetch.done / fetch.total);
  $("fetch-title").textContent = model ? `Downloading ${model.title}` : "Downloading a model";
  $("fetch-progress").value = share;
  $("fetch-text").textContent =
    `${Math.floor(100 * share)}% · ${gigabytes(fetch.done)} of ${gigabytes(fetch.total)}`;
}
