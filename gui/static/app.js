"use strict";
/* Mandellamatrix Studio frontend — vanilla JS over the Studio API. */

const $ = (sel) => document.querySelector(sel);
const state = {
  principal: null,        // active registered principal handle (never a typed name)
  principals: [],         // registry records from /api/seats
  dells: new Map(),       // num -> dell record
  selected: null,         // selected dell record
  receipts: [],           // session receipts, newest first
  lastParse: null,        // last canonical parse rendered on the canvas
  lastOutcome: null,      // per-atom outcomes of the last run (see below)
  lastRunSeed: null,      // exact seed text the last outcome belongs to
  pendingProposal: null,  // landed Nursery proposal {seed, pid, principal, english} awaiting RUN PROPOSAL
};

/* A pending English proposal is bound to the exact chain shown
   for review and its landed Nursery pid. Any path that replaces
   the displayed chain (receipt/console trace display, principal
   switch, a new English proposal) invalidates it, so RUN
   PROPOSAL can never execute a stale chain the user is no longer
   looking at (Codex P2 on former-repo PR 604). There is no seed-writing
   surface: the seed trace is read-only display, the rack is
   inspect-only, and Studio execution is proposal-only
   (execute-door closure, 2026-12-22). */
function clearPendingProposal() {
  state.pendingProposal = null;
  const btn = $("#run-proposal-btn");
  if (btn) btn.style.display = "none";
}

/* Per-atom outcome evidence. Chain executions return
   result.atom_results: [{dell, ok, skipped, error, reason}] in
   execution order. Outcomes are matched to canvas cards by
   walking both lists in order on dell number — a card only
   gets a verdict when a real receipt names its Dell. Results
   without atom_results (single-atom Core I leaf runs) carry no
   per-atom evidence, so the canvas stays neutral rather than
   painting an inferred outcome. */
function buildOutcome(result) {
  if (!result || !Array.isArray(result.atom_results)) return null;
  return { receipts: result.atom_results.slice(), used: new Set(),
           ok: !!result.ok, partial: !!result.partial };
}

function outcomeFor(outcome, dellNum) {
  if (!outcome) return null;
  for (let i = 0; i < outcome.receipts.length; i++) {
    if (outcome.used.has(i)) continue;
    if (outcome.receipts[i] && outcome.receipts[i].dell === dellNum) {
      outcome.used.add(i);
      return outcome.receipts[i];
    }
  }
  return null;
}

function renderVerdict() {
  const el = $("#canvas-verdict");
  const outcome = state.lastOutcome;
  const current = $("#seed-editor").value.trim();
  if (!outcome || current !== state.lastRunSeed) {
    el.className = "verdict verdict-hidden";
    el.textContent = "";
    return;
  }
  const total = outcome.receipts.length;
  const skipped = outcome.receipts.filter((r) => r && r.skipped).length;
  const failed = outcome.receipts.filter((r) => r && !r.ok && !r.skipped).length;
  if (outcome.partial || skipped > 0) {
    el.className = "verdict verdict-partial";
    el.textContent = "◐ PARTIAL — " + skipped + " skipped of " + total + " atoms";
  } else if (outcome.ok && failed === 0) {
    el.className = "verdict verdict-ok";
    el.textContent = "✓ CHAIN OK — " + total + " atom" + (total === 1 ? "" : "s");
  } else {
    el.className = "verdict verdict-fail";
    el.textContent = "✗ FAILED — " + failed + " of " + total + " atoms";
  }
}

function logConsole(text) {
  const el = $("#console-log");
  // Append a text NODE, never textContent += : assigning
  // textContent would flatten the console's element children
  // (the clickable run lines below) into plain text and kill
  // their handlers on the very next log line.
  el.appendChild(document.createTextNode(text + "\n"));
  el.scrollTop = el.scrollHeight;
}

/* The run line is the console's one interactive entry: it
   shows the seed exactly as the plain log always did
   ("> seed"), and clicking it — or focusing it and pressing
   Enter/Space — reloads that seed into the editor through
   showChainTrace, the same display-not-run path the
   receipts use. The handler closes over the run's own seed
   string, never the rendered line. Display NEVER executes:
   running a chain is only ever RUN PROPOSAL on a landed
   PENDING proposal. Every other
   console entry stays plain, non-interactive text. */
function logConsoleRun(seed) {
  const el = $("#console-log");
  const line = document.createElement("span");
  line.className = "console-run";
  line.textContent = "> " + seed;
  line.title = "Show this chain trace — does not run it";
  line.tabIndex = 0;
  line.setAttribute("role", "button");
  line.setAttribute("aria-label", "Show chain trace " + seed + " — does not run it");
  line.addEventListener("click", () => showChainTrace(seed));
  line.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showChainTrace(seed); }
  });
  el.appendChild(line);
  el.appendChild(document.createTextNode("\n"));
  el.scrollTop = el.scrollHeight;
}

/* One-line per-run console summary, derived ONLY from the same
   result object addReceipt consumes. Status uses addReceipt's
   own classification (partial when the result says partial or
   any_skipped, else ok / failed). Atom and skipped counts come
   from result.atom_results when the result carries per-atom
   receipts; results without them (single-atom Core I leaf runs)
   get NO counts — the summary says so instead of inferring a
   count the engine never reported. A top-level skipped result
   reports its own reason, mirroring addReceipt. */
function summarizeResult(result) {
  if (!result || typeof result !== "object") return "— no result object returned";
  const partial = !!(result.partial || result.any_skipped);
  let line = "— " + (partial ? "PARTIAL" : result.ok ? "OK" : "FAILED");
  if (Array.isArray(result.atom_results)) {
    const total = result.atom_results.length;
    const skipped = result.atom_results.filter((r) => r && r.skipped).length;
    line += " · " + total + " atom" + (total === 1 ? "" : "s")
      + " · " + skipped + " skipped";
  } else {
    line += " · no per-atom receipts in result";
    if (result.skipped) line += " · skipped: " + (result.reason || "honest refusal");
  }
  if (result.error) line += " · " + result.error;
  return line;
}

/* Clear is view-only: it empties the console log element and
   nothing else — receipts, program history and the history
   tail below the console are untouched. */
function clearConsole() {
  $("#console-log").textContent = "";
}

/* ---------- Seed editor syntax tinting ----------
   Display-only underlay: a <pre> behind the (transparent-text)
   textarea, painted by highlightSeed. The tokenizer is a TEXT
   PATTERN highlighter — it executes nothing, decides nothing,
   and is not a parser: the flow canvas above stays the one
   canonical parse surface (/api/parse). Its contract is
   visible-text fidelity: stripping the spans from its output
   returns the exact input text, and every character of user
   text is HTML-escaped before any span is added. */
function escapeHtml(text) {
  return text.replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

const TINT_RE = /("(?:[^"\\]|\\.)*")|(\d+)\[([^\]]*)\]|(<:>|>>>|<<|>>|:>|<:|::|>|<|:)|([A-Za-z_][\w-]*)(=)|(\b\d+(?:\.\d+)?\b)/g;

function highlightSeed(text) {
  if (!text) return "";
  let out = "";
  let last = 0;
  TINT_RE.lastIndex = 0;
  let m;
  while ((m = TINT_RE.exec(text)) !== null) {
    out += escapeHtml(text.slice(last, m.index));
    if (m[1] !== undefined) {
      out += "<span class='hl-string'>" + escapeHtml(m[1]) + "</span>";
    } else if (m[2] !== undefined) {
      out += "<span class='hl-num'>" + escapeHtml(m[2]) + "</span>"
        + "<span class='hl-bracket'>[</span>"
        + "<span class='hl-name'>" + escapeHtml(m[3]) + "</span>"
        + "<span class='hl-bracket'>]</span>";
    } else if (m[4] !== undefined) {
      out += "<span class='hl-flow'>" + escapeHtml(m[4]) + "</span>";
    } else if (m[5] !== undefined) {
      out += "<span class='hl-arg'>" + escapeHtml(m[5]) + "</span>"
        + "<span class='hl-flow'>=</span>";
    } else if (m[7] !== undefined) {
      out += "<span class='hl-number'>" + escapeHtml(m[7]) + "</span>";
    }
    last = m.index + m[0].length;
    if (m[0].length === 0) TINT_RE.lastIndex++;
  }
  out += escapeHtml(text.slice(last));
  // A trailing newline collapses in a <pre>; the pad keeps the
  // underlay's height (and scroll sync) matched to the textarea.
  if (text.endsWith("\n")) out += " ";
  return out;
}

/* Repaint the underlay from the editor's current text and keep
   its scroll position locked to the textarea's. */
function syncHighlight() {
  const editor = $("#seed-editor");
  const pre = $("#seed-highlight");
  const code = $("#seed-highlight-code");
  if (!editor || !pre || !code) return;
  code.innerHTML = highlightSeed(editor.value);
  pre.scrollTop = editor.scrollTop;
  pre.scrollLeft = editor.scrollLeft;
}

function setStatus(mode, text) {
  const led = $("#status-led");
  led.className = "led led-" + mode;
  $("#status-text").textContent = text;
}

/* Per-launch session token: the server mints it at startup and
   serves it only inside this page (see the studio-token meta tag);
   every POST carries it so cross-origin web content — which can
   neither read this page nor set the header — cannot drive the
   local Studio through the user's browser. */
const STUDIO_TOKEN =
  (document.querySelector('meta[name="studio-token"]') || {}).content || "";

async function api(path, options) {
  options = options || {};
  if ((options.method || "GET").toUpperCase() === "POST") {
    options.headers = Object.assign({}, options.headers,
                                    { "X-Studio-Token": STUDIO_TOKEN });
  }
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({ ok: false, error: "bad JSON from server" }));
  if (!data.ok) throw new Error(data.error || ("HTTP " + res.status));
  return data;
}

/* ---------- Dell rack ---------- */

function renderRack(filter) {
  const rack = $("#rack");
  rack.innerHTML = "";
  const needle = (filter || "").trim().toLowerCase();
  let matched = 0;
  for (const core of ["I", "II"]) {
    const group = document.createElement("div");
    group.className = "rack-group";
    const head = document.createElement("div");
    head.className = "rack-group-head";
    head.textContent = core === "I" ? "CORE I — ACTION SPINE · 00–50" : "CORE II — INSTRUCTION ARCHITECTURE · 51–99";
    group.appendChild(head);
    for (const dell of state.dells.values()) {
      if (dell.core !== core) continue;
      if (needle && !(dell.name.toLowerCase().includes(needle)
          || String(dell.num).padStart(2, "0").includes(needle)
          || (dell.manor || "").toLowerCase().includes(needle))) continue;
      matched++;
      const item = document.createElement("button");
      item.className = "dell" + (state.selected && state.selected.num === dell.num ? " dell-selected" : "");
      item.innerHTML = "<span class='dell-num'>" + String(dell.num).padStart(2, "0") + "</span>"
        + "<span class='dell-name'>" + dell.name + "</span>";
      item.title = (dell.manor || dell.name) + " — click to inspect";
      if (state.selected && state.selected.num === dell.num)
        item.setAttribute("aria-current", "true");
      item.addEventListener("click", () => selectDell(dell));
      group.appendChild(item);
    }
    rack.appendChild(group);
  }
  if (matched === 0) {
    const none = document.createElement("p");
    none.className = "dim";
    none.textContent = needle
      ? "No Dells match \"" + needle + "\". Press Esc to clear the search."
      : "No Dells loaded — is the Studio server running?";
    rack.appendChild(none);
  }
}

function selectDell(dell) {
  state.selected = dell;
  renderRack($("#rack-search").value);
  if (state.lastParse) renderChain(state.lastParse);
  const insp = $("#inspector");
  insp.innerHTML = "";
  const title = document.createElement("div");
  title.className = "insp-title";
  title.textContent = String(dell.num).padStart(2, "0") + " · " + dell.name;
  insp.appendChild(title);
  const rows = [["Core", "Core " + dell.core],
                ["Manor", dell.manor || "—"],
                ["Family", dell.family || "—"],
                ["Effect", dell.effect || "—"],
                ["Root", dell.root || "—"]];
  for (const [k, v] of rows) {
    const row = document.createElement("div");
    row.className = "insp-row";
    row.innerHTML = "<span class='insp-k'></span><span class='insp-v'></span>";
    row.querySelector(".insp-k").textContent = k;
    row.querySelector(".insp-v").textContent = v;
    insp.appendChild(row);
  }
}

/* ---------- Flow canvas ----------
   The canvas renders the CANONICAL parse from /api/parse
   (form.mandell.seed.parse_seed): real atoms, real flow
   operators, arguments and segment labels. A parse refusal
   is shown with the parser's own reason — the canvas never
   guesses a chain the engine would reject. */

let parseSeq = 0;
let parseTimer = null;


/* Geometry + harmonic layer: the thought on the Flower of Life.
   Centers mirror form.dell_matrix.sacred_geometry.flower_centers
   (hex packing, radius 1); each Dell sounds its harmonic note
   (NOTES[dell % 12], harmonic_lattice). Perception, not authority:
   the receipts on the cards below stay the truth. */
const NOTES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"];
function flowerCenters(rings) {
  const pts = [[0,0]];
  for (let r = 1; r <= rings; r++)
    for (let k = 0; k < 6 * r; k++) {
      const side = Math.floor(k / r), t = (k % r) / r;
      const a1 = side * Math.PI / 3, a2 = (side + 1) * Math.PI / 3;
      pts.push([r * ((1-t)*Math.cos(a1) + t*Math.cos(a2)),
                r * ((1-t)*Math.sin(a1) + t*Math.sin(a2))]);
    }
  return pts;
}
function renderGeometry(parse) {
  const host = $("#geometry");
  if (!host) return;
  const atoms = (parse && parse.ok) ? parse.atoms : [];
  // Rings scale with atom count (19 / 37 / 61 centers) so nodes
  // never silently overlap by modulo; past the largest flower,
  // the overflow is named in the SVG, not stacked.
  const rings = atoms.length <= 19 ? 2 : atoms.length <= 37 ? 3 : 4;
  const centers = flowerCenters(rings);
  const S = 52, C = (rings + 1) * S + 14, size = 2 * C;
  let svg = `<svg viewBox="0 0 ${size} ${size}" class="flower" role="img" aria-label="Flower of Life">`;
  for (const [x,y] of centers)
    svg += `<circle cx="${C+x*S}" cy="${C+y*S}" r="${S}" class="flower-circle"/>`;
  // Independent matching cursor: geometry must not consume the
  // receipts the canvas cards below still need (Codex P2 #604).
  const geoOutcome = state.lastOutcome
    ? { receipts: state.lastOutcome.receipts, used: new Set() }
    : null;
  atoms.slice(0, centers.length).forEach((atom, i) => {
    const [x,y] = centers[i];
    const receipt = outcomeFor(geoOutcome, atom.num);
    const cls = receipt ? (receipt.ok ? "node-ok" : "node-fail") : "node-pending";
    if (i > 0) {
      const [px,py] = centers[i-1];
      svg += `<line x1="${C+px*S}" y1="${C+py*S}" x2="${C+x*S}" y2="${C+y*S}" class="flower-link"/>`;
    }
    svg += `<circle cx="${C+x*S}" cy="${C+y*S}" r="17" class="flower-node ${cls}"/>`
      + `<text x="${C+x*S}" y="${C+y*S-1}" class="flower-label">${atom.name || atom.num}</text>`
      + `<text x="${C+x*S}" y="${C+y*S+12}" class="flower-note">${NOTES[atom.num % 12]}</text>`;
  });
  if (atoms.length > centers.length)
    svg += `<text x="${C}" y="${size - 6}" class="flower-note">`
      + `+${atoms.length - centers.length} more on the cards below</text>`;
  host.innerHTML = svg + "</svg>";
}

function renderChain(parse) {
  state.lastParse = parse;
  if (state.lastOutcome) state.lastOutcome.used = new Set();  // re-match per render
  const chain = $("#chain");
  chain.innerHTML = "";
  renderVerdict();
  renderGeometry(parse);
  if (!parse) {
    chain.innerHTML = "<div class='canvas-empty'><p class='canvas-empty-title'>The canvas is empty</p>"
      + "<p class='dim'>Say it in English above — the AI chain of thought "
      + "appears here exactly as the engine parses it.</p></div>";
    return;
  }
  if (!parse.ok) {
    const box = document.createElement("div");
    box.className = "parse-error";
    box.textContent = "Seed does not parse: " + (parse.error || "unknown refusal");
    chain.appendChild(box);
    return;
  }
  parse.atoms.forEach((atom, i) => {
    if (i > 0) {
      const link = document.createElement("div");
      link.className = "atom-link";
      link.textContent = parse.flows[i - 1] || ">";
      chain.appendChild(link);
    }
    const card = document.createElement("button");
    card.className = "atom";
    card.type = "button";
    const dell = state.dells.get(atom.num);
    if (state.selected && state.selected.num === atom.num) card.classList.add("atom-selected");
    const receipt = outcomeFor(state.lastOutcome, atom.num);
    if (receipt) {
      if (receipt.skipped) card.classList.add("atom-skipped");
      else if (receipt.ok) card.classList.add("atom-ok");
      else card.classList.add("atom-fail");
    }
    const head = document.createElement("div");
    head.className = "atom-head";
    head.innerHTML = "<span class='atom-num'></span><span class='atom-name'></span>";
    head.querySelector(".atom-num").textContent = String(atom.num).padStart(2, "0");
    head.querySelector(".atom-name").textContent = atom.name || (dell ? dell.name : "?");
    card.appendChild(head);
    const sub = document.createElement("div");
    sub.className = "atom-op";
    const bits = [];
    if (atom.term && atom.term !== atom.name) bits.push(atom.term);
    if (atom.label) bits.push(":: " + atom.label);
    sub.textContent = bits.length ? bits.join("  ") : "·";
    card.appendChild(sub);
    const argKeys = Object.keys(atom.args || {});
    if (argKeys.length) {
      const args = document.createElement("div");
      args.className = "atom-args";
      for (const k of argKeys) {
        const chip = document.createElement("span");
        chip.className = "arg-chip";
        chip.textContent = k + "=\"" + atom.args[k] + "\"";
        args.appendChild(chip);
      }
      card.appendChild(args);
    }
    if (atom.origin && atom.origin !== "atom") {
      const badge = document.createElement("div");
      badge.className = "atom-origin";
      badge.textContent = atom.origin;
      card.appendChild(badge);
    }
    if (receipt) {
      const verdict = document.createElement("div");
      verdict.className = "atom-verdict";
      if (receipt.skipped) {
        verdict.textContent = "⊘ skipped — " + (receipt.reason || receipt.error || "honest refusal");
      } else if (receipt.ok) {
        verdict.textContent = "✓ ran";
      } else {
        verdict.textContent = "✗ " + (receipt.error || "failed");
      }
      card.appendChild(verdict);
    }
    card.addEventListener("click", () => { if (dell) selectDell(dell, false); });
    chain.appendChild(card);
  });
  if (parse.label && parse.atoms.length > 1) {
    const tail = document.createElement("div");
    tail.className = "chain-label";
    tail.textContent = "label: " + parse.label;
    chain.appendChild(tail);
  }
}

async function refreshParse() {
  const text = $("#seed-editor").value;
  const seq = ++parseSeq;
  if (!text.trim()) { renderChain(null); return; }
  try {
    const data = await api("/api/parse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ seed: text }),
    });
    if (seq !== parseSeq) return;  // a newer edit already won
    renderChain(data.parse);
  } catch (err) {
    if (seq !== parseSeq) return;
    const chain = $("#chain");
    chain.innerHTML = "";
    const box = document.createElement("div");
    box.className = "parse-error";
    box.textContent = "Parse unavailable: " + err.message;
    chain.appendChild(box);
  }
}

function renderChainSoon() {
  // Any edit makes the last run's outcome stale: unpaint it now so
  // no card keeps a verdict for a seed that no longer matches.
  if (state.lastOutcome) {
    state.lastOutcome = null;
    state.lastRunSeed = null;
    if (state.lastParse) renderChain(state.lastParse);
  }
  clearTimeout(parseTimer);
  parseTimer = setTimeout(refreshParse, 150);
}

/* ---------- Store + state ---------- */

/* Store row click: fills the English box with a plain-English
   question about that key ("what is tempo?") — fill only, it
   neither thinks nor runs. The question is built from the store
   record's own key (the /api/state payload), never from the
   row's rendered text. */
function storeEnglishQuestion(key) {
  if (typeof key !== "string" || !key) return null;
  return "what is " + key.replace(/_/g, " ") + "?";
}

function fillEnglishBox(text) {
  if (typeof text !== "string" || !text) return false;
  clearPendingProposal();
  const input = $("#english-input");
  input.value = text;
  input.focus();
  return true;
}

function storeTypeOf(v) {
  if (v === null) return "null";
  if (Array.isArray(v)) return "list";
  return typeof v;  // string | number | boolean | object
}

function renderStore(storeData) {
  const el = $("#store");
  const keys = Object.keys(storeData || {});
  $("#store-count").textContent = keys.length ? keys.length + " keys" : "";
  el.innerHTML = "";
  if (!keys.length) {
    el.innerHTML = "<p class='dim'>Store is empty. Try saying: set tempo to 120</p>";
    return;
  }
  const table = document.createElement("table");
  table.className = "store-table";
  for (const k of keys.sort()) {
    const v = storeData[k];
    const full = typeof v === "object" ? JSON.stringify(v) : String(v);
    const tr = document.createElement("tr");
    tr.className = "store-row";
    tr.title = "Ask about this key in English — fills the box, runs nothing";
    tr.tabIndex = 0;
    tr.setAttribute("role", "button");
    tr.setAttribute("aria-label", "Ask about " + k + " in English — fills the box, runs nothing");
    tr.addEventListener("click", () => { const q = storeEnglishQuestion(k); if (q) fillEnglishBox(q); });
    tr.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        const q = storeEnglishQuestion(k);
        if (q) fillEnglishBox(q);
      }
    });
    const tdK = document.createElement("td"); tdK.className = "store-k"; tdK.textContent = k;
    const tdT = document.createElement("td"); tdT.className = "store-t";
    const tag = document.createElement("span");
    tag.className = "type-tag type-" + storeTypeOf(v);
    tag.textContent = storeTypeOf(v);
    tdT.appendChild(tag);
    const tdV = document.createElement("td"); tdV.className = "store-v";
    if (full.length > 80) {
      const span = document.createElement("span");
      span.textContent = full.slice(0, 80) + "…";
      const btn = document.createElement("button");
      btn.className = "store-expand";
      btn.textContent = "expand";
      btn.addEventListener("click", (e) => {
        // Expand/collapse is view-only: never bubble into the
        // row click, which fills the English box and clears a
        // pending proposal.
        e.stopPropagation();
        const open = btn.textContent === "collapse";
        span.textContent = open ? full.slice(0, 80) + "…" : full;
        btn.textContent = open ? "expand" : "collapse";
      });
      tdV.appendChild(span); tdV.appendChild(btn);
    } else {
      tdV.textContent = full;
    }
    tr.appendChild(tdK); tr.appendChild(tdT); tr.appendChild(tdV);
    table.appendChild(tr);
  }
  el.appendChild(table);
}

function applyState(st) {
  if (!st) return;
  if (st.principal) state.principal = st.principal.handle;
  const sel = $("#principal-select");
  if (sel && state.principal) sel.value = state.principal;
  renderStore(st.store);
  const hist = $("#history-tail");
  if (hist) {
    const tail = st.history_tail || [];
    hist.textContent = tail.length
      ? tail.map((h) => typeof h === "object" ? JSON.stringify(h) : String(h)).join("\n")
      : "(no program history yet)";
  }
  setStatus("idle", "engine ready · principal "
    + (st.principal ? st.principal.display_name + " (@" + st.principal.handle + ")" : "none")
    + " · store " + st.store_count + " · plants " + st.plant_count
    + " · history " + st.history_count);
}

/* ---------- Execution ---------- */

function addReceipt(seed, result) {
  const when = new Date().toLocaleTimeString();
  state.receipts.unshift({ when, seed, result });
  const el = $("#receipts");
  el.innerHTML = "";
  for (const r of state.receipts.slice(0, 50)) {
    const row = document.createElement("div");
    const ok = r.result && r.result.ok;
    const partial = !!(r.result && (r.result.partial || r.result.any_skipped));
    row.className = "receipt " + (partial ? "receipt-partial" : ok ? "receipt-ok" : "receipt-fail");
    const skipped = r.result && r.result.skipped ? " · skipped: " + (r.result.reason || "honest refusal") : "";
    const err = r.result && r.result.error ? " · " + r.result.error : "";
    row.innerHTML = "<span class='receipt-when'></span><span class='receipt-seed'></span><span class='receipt-verdict'></span>";
    row.querySelector(".receipt-when").textContent = r.when;
    row.querySelector(".receipt-seed").textContent = r.seed;
    row.querySelector(".receipt-verdict").textContent = (partial ? "PARTIAL" : ok ? "OK" : "FAILED") + skipped + err;
    // Click-to-display: the handler closes over r.seed — the
    // session record of what was actually run — never the
    // row's rendered (ellipsized) text.
    row.title = "Show this chain trace — does not run it";
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    row.setAttribute("aria-label", "Show chain trace " + r.seed + " — does not run it");
    row.addEventListener("click", () => showChainTrace(r.seed));
    row.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); showChainTrace(r.seed); }
    });
    el.appendChild(row);
  }
}

/* ---------- Chain trace display ----------
   Clicking a receipt (or a console run line) shows that run's
   chain in the read-only trace so a past run can be inspected.
   Display is a pure view action: it NEVER executes, and there
   is no re-run affordance for a displayed trace — a new run
   starts from plain English and a freshly landed proposal.
   If the displayed chain is not the latest run's, that run's
   per-atom outcome is cleared first, so no canvas card can
   keep a verdict earned by different text. */
function prepareTraceDisplay(seed) {
  if (typeof seed !== "string" || !seed) return false;
  if (seed !== state.lastRunSeed) {
    state.lastOutcome = null;
    state.lastRunSeed = null;
  }
  return true;
}

function showChainTrace(seed) {
  clearPendingProposal();
  if (!prepareTraceDisplay(seed)) return;
  switchView("studio");
  $("#seed-editor").value = seed;
  syncHighlight();
  refreshParse();
}

function showResult(result) {
  const insp = $("#inspector");
  insp.innerHTML = "";
  const title = document.createElement("div");
  title.className = "insp-title";
  title.textContent = "Last result — " + (result.ok ? "OK" : "FAILED");
  insp.appendChild(title);
  const pre = document.createElement("pre");
  pre.className = "insp-json";
  pre.textContent = JSON.stringify(result, null, 2);
  insp.appendChild(pre);
}

/* ---------- Growth view ---------- */

/* Canonical growth stages, in order (form.dell_matrix.forces
   _STAGES; the lens in view_rooms attributes a stage only where
   plant identity is proven). Nodes without a proven stage are
   grouped last, under their honest stage_source — never assigned
   a stage the lens did not give them. */
const STAGE_ORDER = ["seed", "sprout", "stem", "branch", "leaf", "fruit"];

function groupByStage(nodes) {
  const groups = new Map();
  for (const stage of STAGE_ORDER) groups.set(stage, []);
  groups.set("__none__", []);
  for (const node of nodes || []) {
    if (node.stage && groups.has(node.stage)) groups.get(node.stage).push(node);
    else groups.get("__none__").push(node);
  }
  return [...groups.entries()].filter(([, items]) => items.length);
}

/* Plant inspector: shows ONLY the facts /api/growth returned
   for this node — the view_rooms lens output, verbatim. A node
   whose stage is null has NO proven stage: the inspector says
   so plainly and never fills one in (DIR-T2-R2 honesty). The
   score row appears only when the payload actually carries a
   number — nothing is inferred or defaulted. Inspecting is
   display-only: it never executes, plants, or mutates. */
function plantFacts(node) {
  const rows = [["Node", node.id || "—"],
                ["Label", node.label || "—"],
                ["Stage", node.stage ? node.stage : "— no stage claim"],
                ["Stage source", node.stage_source || "—"]];
  if (typeof node.score === "number") rows.push(["Score", String(node.score)]);
  return rows;
}

function inspectPlant(node, card) {
  if (!node || typeof node !== "object") return false;
  for (const c of document.querySelectorAll(".plant")) {
    c.classList.remove("plant-selected");
  }
  if (card) card.classList.add("plant-selected");
  const insp = $("#inspector");
  insp.innerHTML = "";
  const title = document.createElement("div");
  title.className = "insp-title";
  title.textContent = "Plant — " + (node.label || node.id || "unnamed");
  insp.appendChild(title);
  for (const [k, v] of plantFacts(node)) {
    const row = document.createElement("div");
    row.className = "insp-row";
    row.innerHTML = "<span class='insp-k'></span><span class='insp-v'></span>";
    row.querySelector(".insp-k").textContent = k;
    row.querySelector(".insp-v").textContent = v;
    insp.appendChild(row);
  }
  const note = document.createElement("p");
  note.className = "dim";
  note.textContent = "Facts as returned by /api/growth (the view_rooms lens). "
    + "A plant with no proven stage shows no stage claim — nothing is inferred.";
  insp.appendChild(note);
  return true;
}

async function loadGrowth() {
  const el = $("#growth");
  el.innerHTML = "<p class='dim'>loading the field…</p>";
  try {
    const data = await api("/api/growth?principal=" + encodeURIComponent(state.principal || ""));
    const nodes = (data.growth && data.growth.nodes) || [];
    el.innerHTML = "";
    if (!nodes.length) {
      el.innerHTML = "<p class='dim'>No plants in this principal's field yet. Growth appears as ideas are planted and grown.</p>";
      return;
    }
    for (const [stage, items] of groupByStage(nodes)) {
      const section = document.createElement("div");
      section.className = "growth-group";
      const head = document.createElement("div");
      head.className = "growth-group-head";
      head.textContent = stage === "__none__"
        ? "NO STAGE CLAIM — identity not proven"
        : stage.toUpperCase() + " · " + items.length;
      section.appendChild(head);
      const cards = document.createElement("div");
      cards.className = "growth-cards";
      for (const node of items) {
        const card = document.createElement("div");
        card.className = "plant";
        card.innerHTML = "<div class='plant-label'></div><div class='plant-stage'></div>";
        card.querySelector(".plant-label").textContent = node.label || node.id;
        card.querySelector(".plant-stage").textContent =
          node.stage ? ("stage: " + node.stage + (node.stage_source ? " · " + node.stage_source : "")) : "stage: —";
        card.tabIndex = 0;
        card.setAttribute("role", "button");
        card.setAttribute("aria-label", "Inspect plant " + (node.label || node.id));
        card.title = "Inspect this plant's proven facts";
        card.addEventListener("click", () => inspectPlant(node, card));
        card.addEventListener("keydown", (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            inspectPlant(node, card);
          }
        });
        cards.appendChild(card);
      }
      section.appendChild(cards);
      el.appendChild(section);
    }
  } catch (err) {
    el.innerHTML = "<p class='dim'>Growth unavailable: " + err.message + "</p>";
  }
}

/* ---------- Wiring ---------- */

function switchView(name) {
  for (const tab of document.querySelectorAll(".tab")) {
    tab.classList.toggle("tab-active", tab.dataset.view === name);
    tab.setAttribute("aria-selected",
                     tab.dataset.view === name ? "true" : "false");
  }
  for (const view of document.querySelectorAll(".view")) {
    view.classList.toggle("view-hidden", view.id !== "view-" + name);
  }
  if (name === "growth") loadGrowth();
}

async function init() {
  syncHighlight();
  try {
    const data = await api("/api/dells");
    for (const dell of data.dells) state.dells.set(dell.num, dell);
    renderRack("");
    refreshParse();
    loadRepresentations();
    await loadSeats();
    if (state.principal) {
      const st = await api("/api/state");
      applyState(st.state);
    } else {
      setStatus("idle", state.principals.length
        ? "select a principal (top right) to open their program"
        : "no principals yet — sign up with launch.py signup, then Refresh seats");
    }
    logConsole("Mandellamatrix Studio connected. 100 Dells in the rack.");
  } catch (err) {
    setStatus("error", "cannot reach the Studio server: " + err.message);
  }
}

function clearSelection() {
  state.selected = null;
  renderRack($("#rack-search").value);
  if (state.lastParse) renderChain(state.lastParse);
  $("#inspector").innerHTML = "<p class='dim'>Select a Dell in the rack to inspect it, or say something in English.</p>";
}

document.addEventListener("DOMContentLoaded", () => {
  $("#rack-search").addEventListener("input", (e) => renderRack(e.target.value));
  document.addEventListener("keydown", (e) => {
    const tag = (e.target && e.target.tagName) || "";
    const typing = tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT";
    if (e.key === "/" && !typing) {
      e.preventDefault();
      $("#rack-search").focus();
      $("#rack-search").select();
    } else if (e.key === "Escape") {
      // Esc clears selection states: rack filter, Dell selection,
      // and focus — it never touches the seed text itself.
      if ($("#rack-search").value) { $("#rack-search").value = ""; renderRack(""); }
      if (state.selected) clearSelection();
      if (typing && e.target.blur) e.target.blur();
    }
  });
  $("#seed-editor").addEventListener("scroll", syncHighlight);
  async function thinkEnglish() {
    const english = $("#english-input").value.trim();
    const reading = $("#english-reading");
    if (!english) { reading.textContent = "Say something in English first."; return; }
    if (!state.principal) {
      reading.textContent = "Select a registered principal first (top right) — "
        + "proposals land in that principal's Nursery. No principal, no landing.";
      return;
    }
    // Capture owner + English at THINK time: an owner switch or
    // an edit while the request is in flight must not arm RUN
    // for a proposal the user is no longer looking at.
    const principalAtThink = state.principal, englishAtThink = english;
    clearPendingProposal();
    try {
      const data = await api("/api/english", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ english, principal: principalAtThink }),
      });
      if (!data.ok) { reading.textContent = data.error; return; }
      if (state.principal !== principalAtThink
          || $("#english-input").value.trim() !== englishAtThink) {
        reading.textContent =
          "The proposal landed PENDING under @" + principalAtThink
          + (data.nursery ? " (" + data.nursery.pid + ")" : "")
          + " but was not armed, because the principal or English "
          + "changed while thinking. Say it again to review it.";
        return;
      }
      reading.textContent = "Understood: " + data.reading;
      $("#seed-editor").value = data.seed;
      state.pendingProposal = { seed: data.seed,
                                pid: data.nursery && data.nursery.pid,
                                principal: principalAtThink,
                                english: englishAtThink };
      const landed = data.nursery
        ? " Landed PENDING in your Nursery (" + data.nursery.pid
          + ", origin " + data.nursery.origin + ")."
        : "";
      reading.textContent += " — proposal only, nothing ran." + landed
        + " Review the chain, then press RUN PROPOSAL. Running it"
        + " does not confirm it; it stays PENDING for your review.";
      $("#run-proposal-btn").style.display = "";
      syncHighlight(); await refreshParse();
    } catch (err) { reading.textContent = "Server error: " + err.message; }
  }
  $("#english-btn").addEventListener("click", thinkEnglish);
  $("#run-proposal-btn").addEventListener("click", async () => {
    const pending = state.pendingProposal;
    if (!pending) return;
    if (pending.principal !== state.principal) {
      clearPendingProposal();
      $("#english-reading").textContent =
        "The principal changed, so the pending proposal was "
        + "disarmed. Say it in English again under this principal "
        + "to land a fresh one.";
      return;
    }
    if ($("#seed-editor").value.trim() !== pending.seed) {
      clearPendingProposal();
      $("#english-reading").textContent =
        "The displayed chain changed, so the pending proposal was "
        + "invalidated. Say it in English again to land a fresh one.";
      return;
    }
    clearPendingProposal();
    try {
      const data = await api("/api/execute", { method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ seed: pending.seed, pid: pending.pid,
                               principal: pending.principal,
                               origin: "ai_proposal" }) });
      logConsoleRun(pending.seed);
      addReceipt(pending.seed, data.result); applyState(data.state);
      logConsole(JSON.stringify(data.result, null, 2));
      logConsole(summarizeResult(data.result));
      setStatus("idle", "done · " + (data.result.ok ? "ok" : "failed — see receipts"));
      if (data.nursery) {
        $("#english-reading").textContent =
          "Ran landed proposal " + data.nursery.pid
          + " (origin " + data.nursery.origin + "). It stays "
          + "PENDING for your sovereign review — running it did "
          + "not confirm it, and the same proposal cannot run "
          + "twice.";
      }
      state.lastOutcome = buildOutcome(data.result);
      state.lastRunSeed = pending.seed;
      if (state.lastParse) renderChain(state.lastParse);
      showResult(data.result);
    } catch (err) {
      $("#english-reading").textContent =
        "Proposal did not run: " + err.message;
    }
  });
  $("#ai-key-btn").addEventListener("click", async () => {
    const key = $("#ai-key-input").value.trim();
    const data = await api("/api/ai-key", { method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key }) });
    $("#ai-key-input").value = "";
    $("#english-reading").textContent = data.ok
      ? "AI docked (Gemini, Keeper seat). Say anything in English."
      : data.error;
  });
  $("#english-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); thinkEnglish(); }
  });
  $("#english-input").addEventListener("input", (e) => {
    // Editing the English after THINK disarms RUN: the armed
    // chain belongs to the exact English that landed it.
    const pending = state.pendingProposal;
    if (pending && e.target.value.trim() !== pending.english) {
      clearPendingProposal();
      $("#english-reading").textContent =
        "English changed — proposal disarmed; THINK IT THROUGH "
        + "again to land a fresh one.";
    }
  });
  $("#english-examples").addEventListener("change", (e) => {
    // Plain-English examples fill the English box only: they
    // neither think nor run, and never touch the seed trace.
    if (e.target.value) fillEnglishBox(e.target.value);
    e.target.value = "";
  });
  $("#principal-select").addEventListener("change", async (e) => {
    const handle = e.target.value;
    if (!handle) return;
    try {
      const data = await api("/api/owner", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ handle }),
      });
      state.principal = data.principal.handle;
      applyState(data.state);
      clearPendingProposal();
      state.lastOutcome = null;
      state.lastRunSeed = null;
      if (state.lastParse) renderChain(state.lastParse);
      state.receipts = [];
      $("#receipts").innerHTML = "<p class='dim'>No runs yet for this principal.</p>";
      if (!$("#view-growth").classList.contains("view-hidden")) loadGrowth();
      renderSeats();  // active marker follows the selection
      logConsole("Switched principal to @" + handle);
    } catch (err) {
      setStatus("error", err.message);
      e.target.value = state.principal || "";
    }
  });
  $("#seats-refresh").addEventListener("click", loadSeats);
  $("#seat-add-form").addEventListener("submit", submitSeatAdd);
  for (const tab of document.querySelectorAll(".tab")) {
    tab.addEventListener("click", () => switchView(tab.dataset.view));
  }
  $("#growth-refresh").addEventListener("click", loadGrowth);
  $("#console-clear").addEventListener("click", clearConsole);
  init();
});

/* ---------- People & AI seats ----------
   Renders GET /api/seats (registered principals + their seats)
   and wires the add/remove seat FORMS to the token-checked
   POST /api/seats (api() attaches X-Studio-Token on every POST).
   All registry text is rendered via textContent — a display
   name or seat label is data, never markup. The panel creates
   no principals: signup is launch.py signup, named in the
   empty state instead of faked here. */

function seatsStatus(text) {
  const el = $("#seats-status");
  if (el) el.textContent = text;
}

function renderSeats() {
  const list = $("#seats-list");
  if (!list) return;
  list.innerHTML = "";
  // Principal pickers (transport + add-seat form) mirror the registry.
  for (const selId of ["#principal-select", "#seat-handle"]) {
    const sel = $(selId);
    if (!sel) continue;
    const keep = selId === "#principal-select"
      ? (state.principal || "") : sel.value;
    sel.innerHTML = "";
    const blank = document.createElement("option");
    blank.value = "";
    blank.textContent = selId === "#principal-select"
      ? "— none selected —" : "— select a principal —";
    sel.appendChild(blank);
    for (const p of state.principals) {
      const opt = document.createElement("option");
      opt.value = p.handle;
      opt.textContent = p.display_name + " (@" + p.handle + ")"
        + (p.is_owner ? " · owner" : "");
      sel.appendChild(opt);
    }
    sel.value = keep;
  }
  if (!state.principals.length) {
    const empty = document.createElement("p");
    empty.className = "dim";
    empty.textContent = "No principals registered yet. Sign up first — "
      + "run launch.py signup and name yourself (the first principal "
      + "may claim owner) — then press Refresh. Studio never invents "
      + "an identity, and seats hang off a named human.";
    list.appendChild(empty);
    return;
  }
  for (const p of state.principals) {
    const block = document.createElement("div");
    block.className = "principal-block"
      + (p.handle === state.principal ? " principal-active" : "");
    const head = document.createElement("div");
    head.className = "principal-head";
    const name = document.createElement("span");
    name.className = "principal-name";
    name.textContent = p.display_name;
    const handle = document.createElement("span");
    handle.className = "principal-handle";
    handle.textContent = "@" + p.handle;
    head.appendChild(name);
    head.appendChild(handle);
    if (p.is_owner) {
      const badge = document.createElement("span");
      badge.className = "seat-badge seat-badge-owner";
      badge.textContent = "owner · certifies";
      head.appendChild(badge);
    }
    if (p.handle === state.principal) {
      const badge = document.createElement("span");
      badge.className = "seat-badge";
      badge.textContent = "active in Studio";
      head.appendChild(badge);
    }
    block.appendChild(head);
    const seats = Array.isArray(p.seats) ? p.seats : [];
    if (!seats.length) {
      const none = document.createElement("p");
      none.className = "dim seats-none";
      none.textContent = "No AI seats yet — add one below.";
      block.appendChild(none);
    }
    for (const seat of seats) {
      const row = document.createElement("div");
      row.className = "seat-row";
      const label = document.createElement("span");
      label.className = "seat-label";
      label.textContent = seat.name + " — " + seat.provider_model;
      const role = document.createElement("span");
      role.className = "seat-badge";
      role.textContent = seat.role;
      // Remove is a real form (handle+seat), intercepted to POST
      // with the session token; without JS it cannot forge one.
      const form = document.createElement("form");
      form.className = "seat-remove-form";
      form.addEventListener("submit", (e) =>
        submitSeatRemove(e, p.handle, seat.name));
      const btn = document.createElement("button");
      btn.type = "submit";
      btn.className = "btn btn-ghost seat-remove";
      btn.textContent = "Remove";
      btn.setAttribute("aria-label",
        "Remove seat " + seat.name + " from @" + p.handle);
      form.appendChild(btn);
      row.appendChild(label);
      row.appendChild(role);
      row.appendChild(form);
      block.appendChild(row);
    }
    list.appendChild(block);
  }
}

async function loadSeats() {
  try {
    const data = await api("/api/seats");
    state.principals = data.principals || [];
    if (data.active_handle) state.principal = data.active_handle;
    renderSeats();
  } catch (err) {
    seatsStatus("Seats unavailable: " + err.message);
  }
}

async function submitSeatAdd(e) {
  e.preventDefault();
  const body = {
    action: "add",
    handle: $("#seat-handle").value,
    seat: $("#seat-name").value.trim(),
    provider_model: $("#seat-provider").value.trim(),
    role: $("#seat-role").value,
  };
  try {
    const data = await api("/api/seats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    state.principals = data.principals || state.principals;
    renderSeats();
    $("#seat-name").value = "";
    $("#seat-provider").value = "";
    seatsStatus("Seat “" + data.seat.name + "” (" + data.seat.role
      + ") added for @" + body.handle + ".");
  } catch (err) {
    seatsStatus("Seat not added: " + err.message);
  }
}

async function submitSeatRemove(e, handle, seatName) {
  e.preventDefault();
  try {
    const data = await api("/api/seats", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action: "remove", handle, seat: seatName }),
    });
    state.principals = data.principals || state.principals;
    renderSeats();
    seatsStatus("Seat “" + seatName + "” removed from @" + handle + ".");
  } catch (err) {
    seatsStatus("Seat not removed: " + err.message);
  }
}

/* Ways to see it (E1 Studio wiring over the #617 catalog):
   plain-English buttons for every representation the engine can
   really resolve; picking one only LOOKS (read-only GET payload,
   rendered as text). It runs nothing, lands no proposal, and
   grants nothing — the English box above stays the center. */
async function loadRepresentations() {
  const box = $("#representations");
  if (!box) return;
  try {
    const data = await api("/api/representations");
    box.textContent = "";
    for (const rep of data.representations || []) {
      const btn = document.createElement("button");
      btn.className = "btn btn-ghost";
      btn.textContent = rep.label;
      btn.title = rep.description;
      btn.disabled = !rep.resolved;
      btn.addEventListener("click", () => showRepresentation(rep));
      box.appendChild(btn);
    }
  } catch (err) {
    box.textContent = "Ways of seeing unavailable: " + err.message;
  }
}

async function showRepresentation(rep) {
  const view = $("#representation-view");
  view.textContent = rep.label + " — " + rep.description + "\nloading…";
  try {
    const data = await api("/api/representation?id=" +
      encodeURIComponent(rep.id) + "&principal=" +
      encodeURIComponent(state.principal || ""));
    const text = JSON.stringify(data.data, null, 2);
    view.textContent = rep.label + " — " + rep.description + "\n" +
      (text.length > 12000 ? text.slice(0, 12000) + "\n… (truncated for display)" : text);
  } catch (err) {
    view.textContent = rep.label + " refused: " + err.message;
  }
}
