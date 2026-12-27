"use strict";

// Every running operation is shown: the startup with its stages, and the dock of
// activities that stays on every page.

let shownSteps = "";

// The startup: a ring with the percentage and the list of stages.
function renderBoot() {
  const { phase, startup } = state;
  const busy = phase === "downloading" || phase === "loading";
  const failed = phase === "error";
  $("boot").hidden = !(busy || failed);
  if ($("boot").hidden) return;
  $("boot").classList.toggle("failed", failed);
  const percent = startup?.percent ?? 0;
  setRing($("boot-ring"), failed || startup ? percent : null);
  setText($("boot-percent"), `${percent}%`);
  setText($("boot-title"), failed ? "MeMo could not start" : startup?.title || "Starting MeMo");
  let detail = startup?.detail || "";
  if (phase === "downloading" && state.total) {
    detail = `${gigabytes(Math.min(state.done, state.total))} of ${gigabytes(state.total)}`;
  }
  setText($("boot-detail"), detail);
  setText($("boot-elapsed"), startup && !failed
    ? `Stage ${startup.step} of ${startup.count} · ${seconds(startup.elapsed)}`
      + (startup.estimated ? " · estimated" : "")
    : "");
  setText($("boot-error"), failed ? state.error : "");
  $("boot-actions").hidden = !failed;
  const key = JSON.stringify(startup?.steps || []);
  if (key === shownSteps) return;
  shownSteps = key;
  $("boot-steps").replaceChildren(...(startup?.steps || []).map((step) => {
    const row = element("li", "", step.state);
    row.append(element("i", "", "mark"), element("span", step.title));
    return row;
  }));
}

// What runs beside the conversation: downloads, imports, the voice, the current task.
function jobs() {
  const found = [];
  const share = (done, total) => (total ? Math.min(100, (100 * done) / total) : null);
  const { fetch, importing, voice, startup, phase } = state;
  if (fetch) {
    const model = listed.find((entry) => entry.id === fetch.id);
    found.push({ id: "fetch", title: `Downloading ${model?.title || "a model"}`,
      percent: share(fetch.done, fetch.total),
      text: `${gigabytes(fetch.done)} of ${gigabytes(fetch.total)}` });
  }
  if (importing) {
    const [done, total] = importing;
    found.push({ id: "import", title: "Importing models", percent: share(done, total),
      text: total ? `${gigabytes(done)} of ${gigabytes(total)}` : "Looking at the files" });
  }
  if (voice) {
    found.push({ id: "voice", title: "Downloading the voice", percent: share(...voice),
      text: `${gigabytes(voice[0])} of ${gigabytes(voice[1])}` });
  }
  if ((phase === "downloading" || phase === "loading") && view !== "home") {
    found.push({ id: "start", title: startup?.title || "Starting",
      percent: startup?.percent ?? null, text: startup?.detail || "" });
  }
  if (working && view !== "home") {
    found.push({ id: "task", title: "Working on your request", percent: null,
      text: currentStep() });
  }
  return found;
}

function renderDock() {
  const found = jobs();
  const dock = $("dock");
  for (const pill of [...dock.children]) {
    if (!found.some((job) => job.id === pill.dataset.job)) pill.remove();
  }
  for (const job of found) {
    let pill = dock.querySelector(`[data-job="${job.id}"]`);
    if (!pill) {
      pill = element("div", "", "job");
      pill.dataset.job = job.id;
      const ring = element("span", "", "ring");
      ring.append(element("b"));
      const text = element("div", "", "grow");
      text.append(element("strong"), words("small"));
      pill.append(ring, text);
      if (job.id === "fetch" || job.id === "task") {
        const stop = element("button", "Stop", "small danger");
        stop.onclick = () => (job.id === "fetch" ? api.cancel_fetch() : api.stop());
        pill.append(stop);
      }
      dock.append(pill);
    }
    setRing(pill.querySelector(".ring"), job.percent);
    setText(pill.querySelector(".ring b"),
      job.percent === null ? "" : String(Math.floor(job.percent)));
    setText(pill.querySelector("strong"), job.title);
    setText(pill.querySelector("small"), job.text);
  }
}
