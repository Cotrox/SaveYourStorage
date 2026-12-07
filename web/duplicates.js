const byId = id => document.getElementById(id);
const tabs = [...document.querySelectorAll(".workspace-tab")];
const panel = byId("duplicatesPanel");

function activateTab(tab) {
  for (const item of tabs) {
    const active = item === tab;
    const content = byId(item.getAttribute("aria-controls"));
    item.setAttribute("aria-selected", String(active));
    item.tabIndex = active ? 0 : -1;
    content.hidden = !active;
    if (!active) content.querySelectorAll("video, audio").forEach(media => media.pause());
  }
  document.body.classList.toggle("show-duplicates", !panel.hidden);
}

for (const tab of tabs) {
  tab.addEventListener("click", () => activateTab(tab));
  tab.addEventListener("keydown", event => {
    const index = tabs.indexOf(tab);
    const destinations = {
      ArrowLeft: tabs[(index + tabs.length - 1) % tabs.length],
      ArrowRight: tabs[(index + 1) % tabs.length],
      Home: tabs[0],
      End: tabs.at(-1),
    };
    const next = destinations[event.key];
    if (!(next instanceof HTMLElement)) return;
    event.preventDefault();
    activateTab(next);
    next.focus();
  });
}

const pageSize = 10;
const number = new Intl.NumberFormat("it-IT");
const date = new Intl.DateTimeFormat("it-IT", { dateStyle: "medium", timeStyle: "short" });
const quantity = (count, singular, plural) => `${number.format(count)} ${count === 1 ? singular : plural}`;
const groupsNode = byId("duplicateGroups");
const search = byId("duplicateSearch");
const review = byId("duplicateReview");
const confirmMove = byId("duplicateConfirm");
const openQuarantine = byId("duplicateOpenQuarantine");
const browse = byId("duplicateBrowse");
const rescan = byId("duplicateRescan");
const ruleSelect = byId("duplicateRule");

let report = null;
let selected = new Set();
let expanded = new Set();
let page = 0;
let busy = false;
let quarantinePath = "";

function element(tag, className = "", content = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = content;
  return node;
}

function action(label, callback) {
  const button = element("button", "btn btn-sm btn-fluent", label);
  button.type = "button";
  button.addEventListener("click", callback);
  return button;
}

async function post(path, body = {}) {
  const response = await apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Operazione non riuscita.");
  return data;
}

function setStatus(message) {
  const status = byId("duplicateStatus");
  status.textContent = message;
  status.hidden = !message;
}

function setBusy(value) {
  busy = value;
  browse.disabled = value;
  rescan.disabled = value;
  byId("duplicateReport").inert = value;
  refreshSelection();
}

function suggestedFile(group, rule = "suggested") {
  if (rule === "newest") {
    return group.files.reduce((best, file) => file.modified > best.modified ? file : best);
  }
  if (rule === "oldest") {
    return group.files.reduce((best, file) => file.modified < best.modified ? file : best);
  }
  return group.files[0];
}

function selectAllExcept(group, keeper) {
  for (const file of group.files) {
    selected.delete(file.id);
    if (keeper && file !== keeper) selected.add(file.id);
  }
}

async function scan(path) {
  setStatus("Scansione in corso…");
  const result = await post("/api/duplicates/scan", { path });
  report = result;
  selected = new Set();
  for (const group of report.groups) selectAllExcept(group, suggestedFile(group));
  expanded = new Set(report.groups.slice(0, 1).map(group => group.id));
  page = 0;
  search.value = "";
  ruleSelect.value = "suggested";
  byId("duplicatePath").textContent = report.root;
  byId("duplicatePath").hidden = false;
  rescan.hidden = false;
  byId("duplicateOutcome").hidden = true;
  renderWarnings();
  renderReport();
}

async function runScan(pickFolder) {
  setBusy(true);
  try {
    const path = pickFolder ? (await post("/api/duplicates/browse")).path : report.root;
    if (!path) return;
    await scan(path);
    setStatus("");
  } catch (error) {
    setStatus(error.message);
  } finally {
    setBusy(false);
  }
}

browse.addEventListener("click", () => runScan(true));
rescan.addEventListener("click", () => runScan(false));

function renderWarnings() {
  const { scanned, skipped, warnings } = report;
  const details = byId("duplicateWarnings");
  details.hidden = !skipped;
  details.open = false;
  details.querySelector("summary").textContent = `${quantity(skipped, "elemento ignorato", "elementi ignorati")}`;
  byId("duplicateWarningList").replaceChildren(
    element("li", "", `${quantity(scanned, "file esaminato", "file esaminati")}. La scansione salta collegamenti, quarantene e percorsi inaccessibili.`),
    ...warnings.map(warning => element("li", "", warning)),
  );
}

function selectionSummary() {
  let count = 0;
  let bytes = 0;
  const selection = {};
  for (const group of report?.groups || []) {
    const ids = group.files.filter(file => selected.has(file.id)).map(file => file.id);
    if (ids.length) {
      selection[group.id] = ids;
      count += ids.length;
      bytes += ids.length * group.size;
    }
  }
  return { count, bytes, selection };
}

function refreshSelection() {
  const { count, bytes } = selectionSummary();
  byId("duplicateSelection").textContent = count
    ? `${quantity(count, "copia selezionata", "copie selezionate")} · ${formatBytes(bytes)}`
    : "Nessuna copia selezionata";
  review.disabled = busy || !count;
}

async function openFolder(path) {
  try {
    const result = await post("/api/open-folder", { path });
    if (!result.success) throw new Error("Cartella non disponibile.");
  } catch (error) {
    setStatus(error.message);
  }
}

function showPreview(container, group, file) {
  container.replaceChildren();
  const hint = element("span", "duplicate-preview-hint", "Anteprima non disponibile");
  if (!file?.preview) {
    container.append(hint);
    return;
  }
  const query = new URLSearchParams({ report: report.id, group: group.id, file: file.id });
  const url = `/api/duplicates/preview?${query}`;
  if (file.preview === "text") {
    fetch(url).then(response => {
      if (!response.ok) throw new Error();
      return response.json();
    }).then(data => {
      container.append(element("pre", "", (data.text || "(File vuoto)") + (data.truncated ? "\n…" : "")));
    }).catch(() => container.append(hint));
    return;
  }
  const media = element(file.preview === "image" ? "img" : file.preview);
  if (media instanceof HTMLImageElement) {
    media.alt = file.name;
    media.loading = "lazy";
  } else {
    media.controls = true;
    media.preload = "metadata";
  }
  media.addEventListener("error", () => media.replaceWith(hint), { once: true });
  media.src = url;
  container.append(media);
}

function renderGroup(group) {
  const suggested = suggestedFile(group);
  const detail = element("details", "duplicate-group");
  detail.open = expanded.has(group.id);
  const title = element("summary", "duplicate-group-summary");
  const name = element("strong", "", suggested.name);
  name.title = suggested.name;
  const metadata = element("span", "duplicate-group-meta");
  const size = element("span", "", `${quantity(group.files.length, "file", "file")} · ${formatBytes(group.size)} ciascuno`);
  const count = element("span", "duplicate-group-count");
  metadata.append(size, count);
  title.append(name, metadata);
  const content = element("div", "duplicate-group-content");
  const preview = element("div", "duplicate-preview");
  const list = element("div", "duplicate-file-list");
  const rows = [];

  function updateGroup() {
    const selectedCount = group.files.filter(file => selected.has(file.id)).length;
    count.textContent = `${selectedCount}/${group.files.length} da spostare`;
    for (const { file, checkbox, row } of rows) {
      checkbox.checked = selected.has(file.id);
      checkbox.disabled = !checkbox.checked && selectedCount === group.files.length - 1;
      checkbox.title = checkbox.disabled ? "Mantieni almeno una copia per gruppo" : "";
      row.classList.toggle("keep-copy", !checkbox.checked);
    }
  }

  for (const file of group.files) {
    const row = element("div", "duplicate-file");
    const fileInfo = element("div", "duplicate-file-info");
    const labels = element("div", "duplicate-file-labels");
    labels.append(element("strong", "", file.name));
    if (file === suggested) labels.append(element("span", "duplicate-suggestion", "Suggerita"));
    const path = element("span", "duplicate-path", file.relative_path);
    fileInfo.append(labels, path, element("span", "", `Modifica ${date.format(file.modified * 1000)}`));
    const controls = element("div", "duplicate-file-controls");
    const label = element("label", "duplicate-checkbox");
    const checkbox = element("input");
    checkbox.type = "checkbox";
    checkbox.setAttribute("aria-label", `Sposta ${file.relative_path}`);
    checkbox.addEventListener("change", () => {
      if (checkbox.checked) selected.add(file.id);
      else selected.delete(file.id);
      updateGroup();
      refreshSelection();
    });
    label.append(checkbox, "Da spostare");
    controls.append(label, action("Mantieni solo questo", () => {
      selectAllExcept(group, file);
      updateGroup();
      refreshSelection();
    }), action("Apri cartella", () => openFolder(file.directory)));
    row.append(fileInfo, controls);
    list.append(row);
    rows.push({ file, checkbox, row });
  }

  const groupActions = element("div", "duplicate-actions");
  groupActions.append(action("Mantieni tutto il gruppo", () => {
    selectAllExcept(group, null);
    updateGroup();
    refreshSelection();
  }));
  const fileColumn = element("div", "duplicate-file-column");
  fileColumn.append(list, groupActions);
  content.append(preview, fileColumn);
  detail.append(title, content);
  let loaded = false;
  function updatePreview() {
    if (detail.open && !loaded) {
      loaded = true;
      showPreview(preview, group, group.files.find(file => file.preview));
    }
  }
  detail.addEventListener("toggle", () => {
    if (detail.open) expanded.add(group.id);
    else {
      expanded.delete(group.id);
      preview.querySelector("video, audio")?.pause();
    }
    updatePreview();
  });
  updatePreview();
  updateGroup();
  return detail;
}

function renderReport() {
  const { groups, scanned } = report;
  const query = search.value.trim().toLocaleLowerCase("it");
  const filtered = groups.filter(group => group.files.some(file => file.relative_path.toLocaleLowerCase("it").includes(query)));
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize));
  page = Math.min(page, pages - 1);
  const bytes = groups.reduce((sum, group) => sum + group.size * (group.files.length - 1), 0);
  byId("duplicateReport").hidden = false;
  byId("duplicateBar").hidden = !groups.length;
  byId("duplicateReportSummary").textContent = [
    quantity(scanned, "file esaminato", "file esaminati"),
    quantity(groups.length, "gruppo", "gruppi"),
    `${formatBytes(bytes)} in copie ridondanti`,
  ].join(" · ");
  byId("duplicatePagination").hidden = pages <= 1;
  byId("duplicatePage").textContent = `Pagina ${page + 1} di ${pages}`;
  byId("duplicatePrevious").disabled = page === 0;
  byId("duplicateNext").disabled = page === pages - 1;
  search.disabled = !groups.length;
  ruleSelect.disabled = !groups.length;
  byId("duplicateApplyRule").disabled = !groups.length;
  byId("duplicateClear").disabled = !groups.length;
  groupsNode.replaceChildren(...filtered.slice(page * pageSize, (page + 1) * pageSize).map(renderGroup));
  if (!filtered.length) {
    groupsNode.append(element("p", "duplicate-empty", groups.length
      ? "Nessun gruppo corrisponde al filtro."
      : "Non risultano copie duplicate in questo report."));
  }
  refreshSelection();
}

search.addEventListener("input", () => {
  page = 0;
  renderReport();
});
byId("duplicatePrevious").addEventListener("click", () => {
  page--;
  renderReport();
  groupsNode.scrollIntoView({ block: "nearest" });
});
byId("duplicateNext").addEventListener("click", () => {
  page++;
  renderReport();
  groupsNode.scrollIntoView({ block: "nearest" });
});
byId("duplicateApplyRule").addEventListener("click", () => {
  for (const group of report.groups) selectAllExcept(group, suggestedFile(group, ruleSelect.value));
  renderReport();
});
byId("duplicateClear").addEventListener("click", () => {
  selected.clear();
  renderReport();
});

review.addEventListener("click", () => {
  const { count, bytes } = selectionSummary();
  byId("duplicateConfirmText").textContent = `${quantity(count, "copia selezionata", "copie selezionate")} · ${formatBytes(bytes)}. I file resteranno sul disco nella cartella SaveYourStorage_Quarantena.`;
  confirmMove.returnValue = "";
  confirmMove.showModal();
});

confirmMove.addEventListener("close", async () => {
  if (confirmMove.returnValue !== "move") return;
  setBusy(true);
  setStatus("Verifica e spostamento delle copie in corso…");
  try {
    const { selection } = selectionSummary();
    const result = await post("/api/duplicates/quarantine", { report: report.id, selection });
    const moved = new Set(result.moved);
    for (const group of report.groups) group.files = group.files.filter(file => !moved.has(file.id));
    report.groups = report.groups.filter(group => group.files.length > 1);
    for (const id of moved) selected.delete(id);

    quarantinePath = result.destination;
    openQuarantine.hidden = moved.size === 0;
    byId("duplicateOutcomeText").textContent = moved.size
      ? `${quantity(moved.size, "copia spostata", "copie spostate")} in quarantena.`
      : "Nessuna copia spostata.";
    const errors = byId("duplicateMoveErrors");
    errors.replaceChildren(...result.errors.map(error => element("li", "", error)));
    errors.hidden = !result.errors.length;
    byId("duplicateOutcome").hidden = false;
    setStatus("");
    renderReport();
    byId("duplicateOutcome").scrollIntoView({ block: "nearest" });
  } catch (error) {
    setStatus(error.message);
  } finally {
    setBusy(false);
  }
});

openQuarantine.addEventListener("click", () => openFolder(quarantinePath));
