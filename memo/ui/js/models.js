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

function modelCard(model, busy) {
  const card = element("article", "", `card model${model.selected ? " selected" : ""}`);
  const tags = element("div", "", "tags");
  const tag = (text, kind) => tags.append(element("span", t(text), `chip ${kind}`));
  if (model.recommended) tag("Recommended", "good");
  if (model.selected) tag("In use", "");
  if (model.installed && !model.selected) tag("Downloaded", "good");
  if (model.custom) tag("Added by you", "");
  if (!model.fits) tag("Too heavy for this computer", "bad");
  const facts = element("dl", "", "facts");
  for (const [name, value] of [
    [model.installed ? "On disk" : "Download", gigabytes(model.size)],
    ["Memory needed", t("{ram} GB or more", { ram: model.ram })],
    ["Status", t(model.installed ? "Installed" : "Not installed")],
  ]) facts.append(element("dt", t(name)), element("dd", value));
  const fetching = state.fetch?.id === model.id;
  const actions = element("div", "", "model-actions");
  const action = (label, kind, disabled, run) => {
    const button = element("button", t(label), kind);
    button.disabled = disabled;
    button.onclick = run;
    actions.append(button);
  };
  const use = async () => {
    await api.use(model.id);
    show("home");
  };
  if (!(model.selected && model.installed)) {
    action(model.installed ? "Use" : "Download and use", model.recommended ? "primary" : "",
      busy || fetching, use);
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
      const question = t("Delete {name} from this computer?", { name: model.title });
      if (await ask(question)) await api.delete_model(model.id);
    });
  }
  const title = element("h3", model.title);
  title.dir = "auto";
  card.append(title, tags, element("p", t(model.note)), facts, actions);
  return card;
}

let modelFilter = "all";
let foundModels = null;

function renderModels() {
  const found = foundModels;
  if (!found) return;
  const { ram, cores, gpu, vram, disk } = found.hardware;
  $("hardware").textContent = t("This computer: {ram} GB memory · {cores} processor cores · " +
    "{gpu} · {disk} GB free disk",
  { ram, cores, disk, gpu: gpu ? `${gpu} (${vram} GB)` : t("no supported graphics card detected") });
  const busy = state.phase === "downloading" || state.phase === "loading";
  $("reason").textContent = found.reason;
  $("use-best").disabled = busy || found.best_in_use;
  $("use-best").textContent = t(found.best_in_use ? "Already in use" : "Use the recommended models");
  const wanted = $("model-search").value.trim().toLowerCase();
  const wants = (model) => `${model.title} ${model.note}`.toLowerCase().includes(wanted)
    && (modelFilter === "all" || model[modelFilter]);
  for (const kind of ["llm", "stt"]) {
    const cards = found.models.filter((model) => model.kind === kind && wants(model))
      .map((model) => modelCard(model, busy));
    $(`models-${kind}`).replaceChildren(
      ...(cards.length ? cards : [element("p", t("No model matches that."), "muted")]));
  }
}

async function showModels() {
  if (!foundModels) {
    $("models-llm").replaceChildren(...Array.from({ length: 3 },
      () => element("div", "", "card model skeleton")));
  }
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
