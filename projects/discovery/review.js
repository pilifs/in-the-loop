"use strict";
const el = id => document.getElementById(id);
const cases = JSON.parse(el("data").textContent);
let rows, groups, active, current;
function button(parent, text, action, on) {
  const b = document.createElement("button");
  b.textContent = text;
  b.onclick = action;
  if (on !== undefined) b.setAttribute("aria-pressed", String(on));
  parent.append(b);
}
function choices(id, items, value, choose) {
  el(id).replaceChildren();
  items.forEach((label, i) => button(el(id), label, () => choose(i), value === i));
}
function show(id) {
  current = id;
  const item = rows.get(id);
  el("key").textContent = id;
  el("kind").textContent = item.kind + " · " + item.mode;
  el("gaps").textContent = Object.entries(item.gaps).map(([key, value]) => key + " · " + value).join(" / ");
  el("facts").textContent = JSON.stringify(item.facts, null, 2);
  el("source").textContent = item.source;
  el("links").replaceChildren();
  function link(name, to, basis) {
    const line = document.createElement("div");
    button(line, name + " · " + to, () => show(to));
    line.append(document.createTextNode(basis));
    el("links").append(line);
  }
  for (const [name, to, why] of item.links) link(name, to, why);
  for (const other of rows.values()) {
    for (const [name, to, why] of other.links) {
      if (to === id) link("Later " + name, other.id, why);
    }
  }
  filter();
}
function filter() {
  const pattern = el("filter").value.toLowerCase();
  el("ids").replaceChildren();
  for (const id of groups[active]) {
    if (JSON.stringify(rows.get(id)).toLowerCase().includes(pattern)) {
      button(el("ids"), id, () => show(id), id === current);
    }
  }
  if (!el("ids").childElementCount) el("ids").textContent = "No records in this selection.";
}
function group(index) {
  active = index;
  el("filter").value = "";
  choices("groups", ["Matches", "Excluded", "Unknown", "All records"].map((s,i) =>
    s + " · " + groups[i].length), index, group);
  if (groups[index].length) show(groups[index][0]);
  else filter();
}
function openCase(index) {
  const data = cases[index];
  choices("cases", cases.map(c => c.label), index, openCase);
  el("pin").textContent = data.revision;
  rows = new Map(data.rows.map(r => [r.id, r]));
  function read(i) {
    choices("readers", data.reviews.map(r => r.reviewer), i, read);
    const review = data.reviews[i], a = review.answer, q = a.question;
    el("view").textContent = review.interpretation;
    el("challenge").textContent = "Challenge · " + review.challenge;
    el("experiment").textContent = "Next test · " + review.experiment;
    el("citations").replaceChildren();
    for (const [id, field] of review.cites) button(el("citations"), id + " / " + field, () => show(id));
    el("rule").textContent = q.kind + " / " + q.field + " " + q.op + " " + JSON.stringify(q.value);
    groups = [a.matches, a.excluded, Object.keys(a.unknown), [...rows.keys()]];
    group(0);
  }
  read(0);
}
el("filter").oninput = filter;
openCase(0);
