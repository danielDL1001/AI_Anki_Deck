"use strict";

const $ = (id) => document.getElementById(id);

const urlInput = $("url");
const timeoutInput = $("timeout");
const testBtn = $("test");
const connectionStatus = $("connection-status");

/* --------------------------------------------------------------- helpers */
async function api(path, payload) {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let data = {};
  try {
    data = await response.json();
  } catch (error) {
    throw new Error("Resposta inválida do servidor local.");
  }
  if (!response.ok) {
    throw new Error(data.error || `Erro HTTP ${response.status}.`);
  }
  return data;
}

function settings(extra) {
  return Object.assign(
    { url: urlInput.value.trim(), timeout: timeoutInput.value.trim() },
    extra || {}
  );
}

function nonEmptyLines(text) {
  return text.split(/\r?\n/).filter((line) => line.trim() !== "").length;
}

function setConnection(state, text) {
  connectionStatus.className = "pill " + (state === "ok" ? "ok" : state === "bad" ? "bad" : "neutral");
  connectionStatus.textContent = text;
}

function setBusy(button, busy, busyLabel) {
  if (!button.dataset.label) button.dataset.label = button.textContent;
  button.disabled = busy;
  button.textContent = busy ? busyLabel : button.dataset.label;
}

/* ------------------------------------------------------------------ tabs */
document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    const name = tab.dataset.tab;
    document.querySelectorAll(".tab").forEach((item) => {
      const active = item === tab;
      item.classList.toggle("active", active);
      item.setAttribute("aria-selected", active ? "true" : "false");
    });
    document.querySelectorAll(".panel").forEach((panel) => {
      panel.classList.toggle("active", panel.id === "panel-" + name);
    });
  });
});

/* ------------------------------------------------------------ connection */
testBtn.addEventListener("click", async () => {
  setBusy(testBtn, true, "Testando…");
  setConnection("neutral", "Testando…");
  try {
    const data = await api("/api/test", settings());
    setConnection("ok", `Conectado · API v${data.version}`);
  } catch (error) {
    setConnection("bad", "Sem conexão");
    alert(error.message);
  } finally {
    setBusy(testBtn, false);
  }
});

/* ---------------------------------------------------------------- import */
const importText = $("import-text");
const importLog = $("import-log");
const importStatus = $("import-status");
const importCreate = $("import-create");
const importCount = $("import-count");
const importSummary = $("import-summary");

function updateImportCount() {
  const count = nonEmptyLines(importText.value);
  importCount.textContent = count + (count === 1 ? " linha" : " linhas");
}
importText.addEventListener("input", updateImportCount);

$("import-clear").addEventListener("click", () => {
  importText.value = "";
  importLog.textContent = "";
  importSummary.classList.add("hidden");
  importStatus.textContent = "Entrada limpa.";
  updateImportCount();
});

$("import-file").addEventListener("click", () => $("import-file-input").click());
$("import-file-input").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  if (!file) return;
  try {
    importText.value = await file.text();
    updateImportCount();
    importStatus.textContent = `Arquivo carregado: ${file.name}`;
  } catch (error) {
    importStatus.textContent = "Não foi possível ler o arquivo.";
  }
  event.target.value = "";
});

importCreate.addEventListener("click", async () => {
  if (!importText.value.trim()) {
    importStatus.textContent = "Cole ao menos um nome de deck.";
    return;
  }
  const started = Date.now();
  setBusy(importCreate, true, "Criando…");
  importStatus.textContent = "Falando com o Anki…";
  importLog.textContent = "";
  importSummary.classList.add("hidden");
  try {
    const data = await api("/api/import", settings({ text: importText.value }));
    importLog.textContent = data.logs.join("\n");
    importLog.scrollTop = importLog.scrollHeight;
    const summary = data.summary;
    $("sum-informados").textContent = summary.informados;
    $("sum-criados").textContent = summary.criados;
    $("sum-existentes").textContent = summary.existentes;
    $("sum-erros").textContent = summary.erros;
    importSummary.classList.remove("hidden");
    const seconds = ((Date.now() - started) / 1000).toFixed(1);
    importStatus.textContent = `Concluído em ${seconds} s.`;
    setConnection("ok", "Conectado");
  } catch (error) {
    importLog.textContent = "Erro: " + error.message;
    importStatus.textContent = "Falhou. Veja a mensagem acima.";
    setConnection("bad", "Sem conexão");
  } finally {
    setBusy(importCreate, false);
  }
});

/* ---------------------------------------------------------------- export */
const exportText = $("export-text");
const exportFilter = $("export-filter");
const exportRun = $("export-run");
const exportStatus = $("export-status");
const exportCount = $("export-count");
const exportCopy = $("export-copy");
const exportDownload = $("export-download");
const modeRadios = document.querySelectorAll('input[name="mode"]');

function currentMode() {
  return document.querySelector('input[name="mode"]:checked').value;
}

modeRadios.forEach((radio) =>
  radio.addEventListener("change", () => {
    const filtering = currentMode() === "filter";
    exportFilter.disabled = !filtering;
    if (filtering) exportFilter.focus();
  })
);

exportRun.addEventListener("click", async () => {
  const filtering = currentMode() === "filter";
  if (filtering && !exportFilter.value.trim()) {
    exportStatus.textContent = "Digite um nome para filtrar.";
    return;
  }
  setBusy(exportRun, true, "Consultando…");
  exportStatus.textContent = "Lendo os decks do Anki…";
  try {
    const data = await api(
      "/api/export",
      settings({ filter: filtering ? exportFilter.value : "" })
    );
    exportText.value = data.text;
    exportCount.textContent = `${data.count} de ${data.total} decks`;
    const hasText = data.count > 0;
    exportCopy.disabled = !hasText;
    exportDownload.disabled = !hasText;
    exportStatus.textContent = hasText
      ? "Lista pronta."
      : "Nenhum deck encontrado com esse filtro.";
    setConnection("ok", "Conectado");
  } catch (error) {
    exportStatus.textContent = "Erro: " + error.message;
    setConnection("bad", "Sem conexão");
  } finally {
    setBusy(exportRun, false);
  }
});

exportCopy.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(exportText.value);
    exportStatus.textContent = "Lista copiada.";
  } catch (error) {
    exportText.removeAttribute("readonly");
    exportText.select();
    document.execCommand("copy");
    exportText.setAttribute("readonly", "readonly");
    exportStatus.textContent = "Lista copiada.";
  }
});

exportDownload.addEventListener("click", () => {
  if (!exportText.value) return;
  const filter = currentMode() === "filter" ? exportFilter.value : "";
  const base = filter
    ? filter.trim().replace(/[\\/:*?"<>|]+/g, "_").replace(/::/g, "-")
    : "decks";
  const blob = new Blob([exportText.value], { type: "text/plain;charset=utf-8" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = (base || "decks") + ".txt";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  exportStatus.textContent = "Arquivo baixado.";
});

/* -------------------------------------------------------------- startup */
updateImportCount();
api("/api/info", {})
  .then((info) => {
    if (info.default_url) urlInput.value = info.default_url;
    if (info.default_timeout) timeoutInput.value = info.default_timeout;
  })
  .catch(() => {});
