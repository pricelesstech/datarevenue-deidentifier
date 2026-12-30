// The engine with no screen, for a Data Revenue page that shows its own screens (the client
// portal). That page loads engine.html in a hidden frame and sends the same calls the
// stand-alone page sends its worker: scan, start, package. The client's files are handed to
// this frame as File objects and processed in this tab; nothing is sent over the network, and
// the page that embeds this gets back only the finished zip, the summary and the private key.
//
// Messages in (from the embedding page):   {deid: 1, id, method, args}
// Messages out:  {deid: 1, type: "hello", version: 1}             this frame is listening
//                {deid: 1, type: "questions", questions}          the buyer questions
//                {deid: 1, type: "boot", msg, pct, ready, error}  engine loading
//                {deid: 1, type: "progress", msg, n, total}
//                {deid: 1, id, result} or {deid: 1, id, error}    the answer to one call
"use strict";
(function () {
  // Only Data Revenue pages (and a developer's own machine) may embed the engine.
  function allowed(origin) {
    let u;
    try { u = new URL(origin); } catch (e) { return false; }
    const h = u.hostname;
    if (u.protocol === "https:" && (h === "datarevenue.io" || h.endsWith(".datarevenue.io"))) return true;
    return h === "localhost" || h === "127.0.0.1" || h.endsWith(".localhost") || h.endsWith(".test");
  }
  if (window.parent === window) return;
  const METHODS = new Set(["scan", "start", "package"]);
  let parentOrigin = null, worker = null;
  const backlog = [];
  const send = (m, transfer) => {
    m.deid = 1;
    if (parentOrigin) window.parent.postMessage(m, parentOrigin, transfer || []);
    else backlog.push(m);                       // boot messages before the first call
  };

  function boot() {
    worker = new Worker("worker.js");
    worker.onmessage = (ev) => {
      const m = ev.data, r = m.result, transfer = [];
      if (r) for (const k of ["zip", "html", "key"]) if (r[k] instanceof ArrayBuffer) transfer.push(r[k]);
      send(m, transfer);
    };
    fetch("py/deid/ui/buyer_questions.json").then((r) => r.json())
      .then((questions) => send({type: "questions", questions})).catch(() => {});
  }

  window.addEventListener("message", (ev) => {
    const m = ev.data;
    if (ev.source !== window.parent || !m || m.deid !== 1) return;
    if (!allowed(ev.origin)) return;
    if (!parentOrigin) {
      parentOrigin = ev.origin;
      backlog.splice(0).forEach((b) => send(b));
    }
    if (ev.origin !== parentOrigin) return;
    if (m.type === "hello") { send({type: "hello", version: 1}); return; }
    if (!METHODS.has(m.method)) { send({id: m.id, error: "Unknown call"}); return; }
    worker.postMessage({id: m.id, method: m.method, args: m.args});
  });

  boot();
  // The embedding page says hello first (it knows this frame's address; this frame does not
  // know who embeds it until a message arrives).
})();
