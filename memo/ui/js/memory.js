"use strict";

// Things MeMo remembers.

let facts = [];

function renderFacts() {
  const wanted = $("memory-search").value.trim().toLowerCase();
  $("memory-search").hidden = facts.length < 2;
  const rows = facts.flatMap((fact, index) => {
    if (!fact.toLowerCase().includes(wanted)) return [];
    const row = element("li", "", "card fact");
    const text = element("div", fact, "grow");
    text.dir = "auto";
    const remove = element("button", t("Forget"), "small danger");
    remove.onclick = async () => {
      if (!(await ask(t("Forget this?")))) return;
      await api.delete_fact(index + 1);
      showFacts();
    };
    row.append(element("span", String(index + 1), "number"), text, remove);
    return [row];
  });
  $("facts").replaceChildren(...(rows.length ? rows : [emptyRow(t("Nothing remembered yet."))]));
}

async function showFacts() {
  facts = (await api.facts()) || [];
  renderFacts();
}
