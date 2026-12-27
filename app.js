import * as pdfjs from "./vendor/pdf.min.mjs";
import { UserError, ask, chunkPages, indexChunks } from "./rag.mjs";

pdfjs.GlobalWorkerOptions.workerSrc = "./vendor/pdf.worker.min.mjs";
const $ = (id) => document.getElementById(id);
const MAX_BYTES = 10 * 1024 * 1024;
let index = null, history = [], busy = false;

function status(text, kind = "") {
  $("status").textContent = text;
  $("status").className = kind;
}
function refresh() {
  $("file").disabled = busy;
  $("question").disabled = $("send").disabled = busy || !index;
}
function addMessage(role, text, pages = []) {
  const box = document.createElement("div");
  box.className = `message ${role}`;
  box.textContent = text;
  if (pages.length) {
    const note = document.createElement("small");
    note.textContent = `Pages searched: ${pages.join(", ")}`;
    box.append(note);
  }
  $("chat").append(box);
  box.scrollIntoView({ block: "nearest" });
}
function explain(error) {
  if (error instanceof UserError) return error.message;
  console.error(error);
  return "Something went wrong. Please try again.";
}

async function readFile(file) {
  if (file.size > MAX_BYTES) throw new UserError("Please choose a file under 10 MB.");
  const ext = file.name.split(".").pop().toLowerCase();
  if (ext === "txt") return [{ page: null, text: await file.text() }];
  const data = await file.arrayBuffer();
  try {
    if (ext === "docx")
      return [{ page: null, text: (await window.mammoth.extractRawText({ arrayBuffer: data })).value }];
    if (ext === "pdf") {
      const pdf = await pdfjs.getDocument({ data }).promise;
      const pages = [];
      for (let n = 1; n <= pdf.numPages; n++) {
        const content = await (await pdf.getPage(n)).getTextContent();
        pages.push({ page: n, text: content.items.map((i) => i.str + (i.hasEOL ? "\n" : "")).join("") });
      }
      return pages;
    }
  } catch (error) {
    console.error(error);
    throw new UserError("Could not read that file. It may be damaged or password-protected.");
  }
  throw new UserError("Please choose a PDF, DOCX or TXT file.");
}

function key() {
  const value = $("key").value.trim();
  if (!value) {
    $("key").focus();
    throw new UserError("Enter your Gemini API key first.");
  }
  return value;
}

$("file").addEventListener("change", async () => {
  const file = $("file").files[0];
  if (!file) return;
  busy = true; index = null; history = [];
  $("chat").replaceChildren();
  refresh();
  try {
    const k = key();
    status(`Reading ${file.name}...`);
    const chunks = chunkPages(await readFile(file));
    status(`Indexing ${chunks.length} chunks...`);
    index = await indexChunks(k, chunks);
    status(`Ready: ${file.name} (${chunks.length} chunks)`, "ok");
  } catch (error) {
    status(explain(error), "error");
    $("file").value = ""; // lets the same file be chosen again
  }
  busy = false;
  refresh();
});

$("ask").addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = $("question").value.trim();
  if (!question || busy || !index) return;
  busy = true;
  refresh();
  const ready = $("status").textContent;
  try {
    const k = key();
    addMessage("user", question);
    $("question").value = "";
    status("Thinking...");
    const { answer, pages } = await ask(k, index, question, history);
    history.push({ role: "user", text: question }, { role: "model", text: answer });
    addMessage("model", answer, pages);
    status(ready, "ok");
  } catch (error) {
    status(explain(error), "error");
  }
  busy = false;
  refresh();
  $("question").focus();
});

refresh();
