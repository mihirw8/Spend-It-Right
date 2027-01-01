{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const SRC = { you: "You told me this", model: "Predicted by our trained model", data: "From real posts, recorded before the plan date", price: "Simulated price, not a real quote", calc: "Worked out from this plan", test: "Measured when we tested on later posts", real: "What the posts really got by day 7", placeholder: "Placeholder. This part isn't finished yet" };
// every figure arrives with its source, so it can always be questioned
const say = segs => (segs || []).map(g => g.v === undefined ? esc(g.t) : `<button type="button" class="fig s-${esc(g.s)}" data-src="${esc(g.s)}">${esc(g.v)}</button>`).join("");
const words = segs => (segs || []).map(g => g.v ?? g.t).join("");
const HUES = ["#8fd0f0", "#f7b3d2", "#cfe08a", "#f6bd8f", "#cabdf7", "#9fe0cf"];
const EX = ["We're launching a sunscreen for college students and we have ₹10 lakh.", "A budget gaming headset for students. We can spend ₹8 lakh, and nothing violent please.", "High-protein snack bars for working adults, ₹5 lakh."];
const MINE = "spend-it-right-v2";
let cur = null, past = [], talk = [], goal = null, approved = null, real = null, busy = false, openRows = new Set(), showAll = false, testsOpen = false, aimOpen = false;

/* opening screen */
{ let d = ""; const N = 26; for (const [R, A, n, c] of [[196, 88, 9, N], [92, 22, 14, 12]]) for (let k = 0; k < c; k++) { let p = ""; for (let i = 0; i <= 540; i++) { const t = i * Math.PI / 270, r = R + A * Math.sin(n * t + k * 2 * Math.PI / c) * Math.cos(k * Math.PI / c * 2); p += (i ? "L" : "M") + (r * Math.cos(t)).toFixed(1) + " " + (r * Math.sin(t)).toFixed(1); } d += `<path d="${p}Z"/>`; } $("#rosette").innerHTML = d; }
$("#examples").innerHTML = EX.map((x, i) => `<button type="button" data-ex="${i}">${esc(x)}</button>`).join("");
$("#examples").onclick = e => { const b = e.target.closest("button"); if (b) { $("#goal-text").value = EX[b.dataset.ex]; begin(); } };
$("#goal").onsubmit = e => { e.preventDefault(); begin(); };
const enter = (el, f) => el.addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); f(); } });
enter($("#goal-text"), begin);

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: AbortSignal.timeout(75000) });
  if (!r.ok) throw new Error(r.status); return r.json();
}
async function begin() {
  const text = $("#goal-text").value.trim(); if (!text || busy) { $("#goal-text").focus(); return; }
  busy = true; $("#goal-go").disabled = true; $("#goal-go").textContent = "Working out your plan";
  const ask = (t) => { $("#ask").textContent = t; $("#ask").hidden = false; };
  try {
    const r = await post("/api/turn", { text, goal });
    if (r.ask) { goal = r.goal; ask(r.ask); $("#goal-text").value = ""; $("#goal-text").placeholder = "Type your answer"; $("#goal-text").focus(); }
    else { cur = r; past = []; talk = []; approved = null; real = null; goal = null; openRows.clear(); showAll = false; scrollTo(0, 0); draw(); }
  } catch { ask("I couldn't reach the planner. Check your connection and try again."); }
  busy = false; $("#goal-go").disabled = false; $("#goal-go").textContent = "Plan it";
}

/* plan page */
function strip(v) {
  const el = $(".strip"); if (!el) return; const hue = hues(v), want = [];
  for (const r of v.rows) { want.push({ k: r.id, w: r.amount, c: hue[r.topic], n: r.name, t: r.amount_text, id: r.id }); if (r.held) want.push({ k: r.id + "h", w: r.held, c: hue[r.topic], n: "On hold", t: r.held_text, id: r.id, cls: "hold" }); }
  if (v.unspent > 0) want.push({ k: "spare", w: v.unspent, n: "Not spent", t: v.unspent_text, cls: "spare" });
  const old = new Map([...el.children].map(x => [x.dataset.k, x])), W = el.clientWidth || 800;
  for (const x of want) {
    let b = old.get(x.k); old.delete(x.k);
    if (!b) { b = document.createElement("button"); b.type = "button"; b.dataset.k = x.k; b.style.flexGrow = 0; }
    b.className = x.cls || ""; if (x.c) b.style.setProperty("--c", x.c); b.dataset.row = x.id || ""; b.setAttribute("aria-label", `${x.n}, ${x.t}`); b.title = `${x.n}, ${x.t}`;
    const px = W * x.w / v.budget; b.innerHTML = px > 108 && x.cls !== "hold" ? `<span>${esc(x.n)}</span><b>${esc(x.t)}</b>` : "";
    el.append(b); b.offsetWidth; requestAnimationFrame(() => b.style.flexGrow = x.w / v.budget * 100);
  }
  for (const b of old.values()) b.remove();
}
function hues(v) { const o = {}; for (const r of [...v.rows].sort((a, b) => b.amount - a.amount)) o[r.topic] ??= HUES[Math.min(Object.keys(o).length, HUES.length - 1)]; return o; }
const CHEV = '<svg viewBox="0 0 18 18" aria-hidden="true"><path d="M3 6l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2.2"/></svg>';
function row(r, hue, ch) {
  const isNew = ch?.added.some(x => x.id === r.id), moved = ch?.changed.find(x => x.id === r.id), o = openRows.has(r.id);
  return `<article class="row" id="r-${esc(r.id)}"><div class="txt"><h3><i class="dot" style="--c:${hue[r.topic]}"></i>${esc(r.name)}${r.decision === "pilot" ? '<span class="tag">Trial first</span>' : ""}${r.fair?.over ? '<span class="tag over">Costs more than it makes you</span>' : ""}${r.asked ? '<span class="tag">You asked</span>' : isNew ? '<span class="tag new">New</span>' : ""}<small>${esc(r.followers)} followers</small></h3>
  <div class="words"><p>${say(r.why)}</p><p class="brief">${esc(r.ask)}${(r.tags || []).map(t => `<span>${esc(t)}</span>`).join(" ")}</p>${r.flag?.length ? `<p class="flag">${say(r.flag)}</p>` : ""}${r.doubt ? `<p class="doubt">${say(r.doubt)}</p>` : ""}</div></div>
  <div class="num a"><b>${esc(r.amount_text)}</b><small>${r.posts} post${r.posts > 1 ? "s" : ""}${r.held ? `, ${esc(r.held_text)} held` : ""}${moved ? `<br>was ${esc(moved.frm)}` : ""}</small></div>
  <div class="num v"><b>${esc(r.views)}</b><small>views</small></div>
  <div class="num c"><b>${esc(r.cpm)}</b><small>per 1,000</small></div>
  <button type="button" class="more" data-more="${esc(r.id)}" aria-expanded="${o}" aria-label="More about ${esc(r.name)}">${CHEV}</button>
  ${o ? `<div class="deep">${r.jobs?.length ? `<p class="job">${r.jobs.length > 1 ? "Suggested jobs, in order" : "Suggested job"}: ${esc(r.jobs.join(", then ").toLowerCase())}.</p>` : ""}${r.agents.map(a => `<div><h4>${esc(a.label)}<small>${esc(a.agent)}</small></h4>${say(a.text)}</div>`).join("")}<div class="end"><span>${say(r.stop)}${r.fair ? `<br>${say(r.fair.text)}` : ""}</span>${approved ? "" : `<button type="button" class="small" data-brief="${esc(r.id)}" data-name="${esc(r.name)}">Write their brief</button><button type="button" class="small" data-drop="${esc(r.id)}" data-name="${esc(r.name)}">Drop them</button>`}</div></div>` : ""}</article>`;
}
// what the plan is aiming for, and the one place to change it. The same change works in chat
function aim(f) {
  const opt = (L, k) => L.map(o => `<button type="button" data-${k}="${esc(o.id)}" data-name="${esc(o.label)}" aria-pressed="${o.on}">${esc(o.label)}</button>`).join("");
  return `<details class="aim"${aimOpen ? " open" : ""}><summary><span>Goal</span><b>${esc(f.label)}${f.second ? `, then ${esc(f.second.toLowerCase())}` : ""}</b>${f.note ? `<small>${esc(f.note)}</small>` : ""}<i>${approved ? "" : "Change"}</i></summary>${approved ? "" : `<div><p>What should this campaign do? The choice of creators changes with it.</p><div class="opts">${opt(f.options, "goal")}</div><p>Where is the company now?</p><div class="opts">${opt(f.stages, "stage")}</div>${f.known.length ? `${f.known.some(x => !/^(goal|stage)$/.test(x.id)) ? `<p>What you've told me</p><ul>${f.known.filter(x => !/^(goal|stage)$/.test(x.id)).map(x => `<li>${esc(x.name)}: ${say(x.text)}</li>`).join("")}</ul>` : ""}<button type="button" class="wipe" data-do="forget">Forget my business details</button>` : ""}</div>`}</details>`;
}
const PH = { audit: "checking creators' numbers", trends: "the topic forecast" };
function draw() {
  $("#start").hidden = true; $("#work").hidden = false;
  document.body.classList.toggle("done", approved); const v = cur.view, ch = approved ? null : cur.changes, hue = hues(v), P = $("#plan"), keep = $(".strip"), few = showAll || v.rows.length <= 9 ? v.rows : v.rows.slice(0, 8);
  const ph = v.placeholders.map(p => PH[p]).filter(Boolean), names = xs => xs.map(x => `${esc(x.name)} (${esc(x.text)})`).join(", ");
  const held = v.rows.filter(r => r.held), sample = v.rows[0];
  P.innerHTML = (approved ? `<section class="signed"><h1>Approved: ${esc(v.spent_text)} across ${v.rows.length} creator${v.rows.length > 1 ? "s" : ""}.</h1>
    <ol><li>Get real quotes before you book. The prices here are simulated.</li><li>Book the first post with each creator and count views after seven days.</li>${sample ? `<li>${say(sample.stop).replace("If the first post gets", `For ${esc(sample.name)}, if the first post gets`)} Each creator below has their own mark.</li>` : ""}${held.length ? `<li>Keep ${esc(v.held_text)} back until the trial posts report.</li>` : ""}</ol>
    <div>${v.can_replay && !real ? '<button type="button" data-do="replay">See what really happened</button>' : ""}<button type="button" class="alt" data-do="memo">Memo for the CEO or CFO</button><button type="button" class="alt" data-do="copy">Copy the plan</button><button type="button" class="alt" data-do="print">Print or save as PDF</button><button type="button" class="alt" data-do="reopen">Change something</button></div></section>${real ? replay() : ""}${past.length ? `<details class="tests"><summary>How we got here</summary>${history(versions())}</details>` : ""}` : "") +
  `<section class="top"><div class="in"><p class="reading">${say(v.reading)} ${approved ? "" : '<button type="button" data-do="correct">Not quite right?</button>'}</p>${v.focus && !approved ? aim(v.focus) : ""}${approved ? "" : `<h1>${say(v.head)}</h1>`}${v.range ? spread(v.range) : ""}<p class="sub">${say(v.under || v.sub)}</p><p class="basis">Based on past TikTok posts up to 13 January 2025. Prices are simulated, not real quotes.</p>
   ${v.few ? '<p class="note">This is fewer than four creators, so one quiet week would hurt. A wider topic or more budget would help.</p>' : ""}
  ${v.rows.length ? `<div class="money" role="group" aria-label="Where the money goes"><div id="strip-slot"></div><p class="key">${Object.entries(hue).map(([t, c]) => `<span><i style="--c:${c}"></i>${esc(v.rows.find(r => r.topic === t).name.replace(/ creator \d+$/, ""))}</span>`).join("")}${v.held ? '<span><i class="h"></i>On hold until the trial post reports</span>' : ""}<span>${esc(v.budget_text)} in all. Prices are simulated.</span></p>${ph.length ? `<p class="note">Still being built: ${esc(ph.join(" and "))}. Don't rely on those parts yet.</p>` : ""}</div>` : ""}</div></section>
  ${v.rows.length && !approved ? `<p class="crew">Three agents shaped this plan. See the evidence from ${[["intel", "Influencer Intel"], ["trend", "Trend Scout"], ["auditor", "Campaign Auditor"]].map(([k, n], i) => `${i === 2 ? " and " : i ? ", " : ""}<button type="button" data-agent="${k}" data-name="${n}">${n}</button>`).join("")}.</p>` : ""}
  ${v.worth ? `<section class="worth"><h2>Will it pay for itself?</h2><p>${say(v.worth)}</p><p class="soft">Your figures, not a sales forecast.</p></section>` : ""}
  ${ch && (ch.added.length || ch.removed.length || ch.changed.length) ? `<section class="diff"><h2>What changed</h2><dl>${ch.removed.length ? `<dt>Out</dt><dd>${names(ch.removed)}</dd>` : ""}${ch.added.length ? `<dt>In</dt><dd>${names(ch.added)}</dd>` : ""}${ch.changed.length ? `<dt>Changed</dt><dd>${ch.changed.map(x => `${esc(x.name)} (${esc(x.frm)}, now ${esc(x.to)})`).join(", ")}</dd>` : ""}</dl></section>` : ""}
  ${v.question && !approved ? `<section class="ask"><h2>${esc(v.question.text)}</h2><p>${say(v.question.yes.effect)}</p><div><button type="button" data-q="yes">${esc(v.question.yes.label)}</button><button type="button" data-q="no">${esc(v.question.no.label)}</button></div></section>` : ""}
  ${v.rows.length ? `<section><h2 class="big">Who I'd back</h2>${v.focus?.roles.length ? `<p class="jobs">${v.focus.roles.map(x => `<span><b>${esc(x.name)}</b> ${say([x.posts])}, ${say([x.money])}</span>`).join("")}<small>A suggested job for each post.</small></p>` : ""}${few.map(r => row(r, hue, ch)).join("")}${few.length < v.rows.length ? `<button type="button" class="small all" data-do="all">Show ${v.rows.length - few.length} smaller bets</button>` : ""}</section>` : ""}
  <section class="two"><div class="out"><h2 class="big">Who I left out</h2><ul>${v.left_out.map(x => `<li><div><b>${esc(x.name)}</b><br>${say(x.text)}</div>${approved ? "" : `<button type="button" class="small" data-why="${esc(x.id)}" data-name="${esc(x.name)}">Why not?</button>`}</li>`).join("") || "<li>Nobody else fits this brief.</li>"}</ul></div>
  ${v.risks.length ? `<div class="wrong"><h2 class="big">What could prove me wrong</h2><ul>${v.risks.map(x => `<li>${say(x)}</li>`).join("")}</ul></div>` : ""}</section>
  ${v.tests?.length ? `<details class="tests"${testsOpen ? " open" : ""}><summary>How I've been tested</summary><p>On real posts from ${esc(v.test_dates)}, which the model never saw in training.</p><dl>${v.tests.map(t => `<div><dt>${esc(t.title)}</dt><dd>${say(t.text)}</dd></div>`).join("")}</dl></details>` : ""}
  <p class="foot">Planned as if today were 13 January 2025, from real public TikTok posts. Creator names are hidden. Tap any underlined figure to see where it comes from.</p>`;
  const slot = $("#strip-slot"); if (slot) { const s = keep || document.createElement("div"); s.className = "strip"; slot.replaceWith(s); strip(v); }
  $("#undo").disabled = !past.length || approved; $("#approve").hidden = approved; $("#approve").disabled = !v.rows.length; $("#dock").hidden = approved;
  $("#saved").innerHTML = approved ? "Approved" : past.length ? `Version ${past.length + 1}<span>, see history</span>` : ""; $("#saved").disabled = approved || !past.length; chips(); reply(); save();
}
function replay() {
  const m = Math.max(...real.rows.map(r => r.ratio), 1.2), c = Math.min(m, 4);
  return `<section class="real"><h2 class="big">${say(real.head)}</h2><p>${say(real.sub)}${real.versus ? " " + say(real.versus.text) : ""}</p>${real.versus ? versus(real.versus) : ""}${real.rows.map(r => `<div class="bar"><b>${esc(r.name)}</b><div class="track"><div class="fill" style="width:${Math.min(100, r.ratio / c * 100)}%"></div><div class="mark" style="left:${100 / c}%"></div></div><span>${esc(r.got)} views</span>${r.note ? `<span class="n">${esc(r.note)}</span>` : ""}</div>`).join("")}<p class="key"><span><i style="--c:#8c1a5b"></i>Real views</span><span><i style="--c:#f2a51d"></i>What I expected</span></p></section>`;
}
// low, planned and high on one line, so the size of the doubt is visible
function spread(r) { const p = n => n / r.high * 100; return `<div class="spread" style="--l:${p(r.low)}%;--m:${p(r.mid)}%"><div class="line"><i></i><b></b></div><div class="ends"><span><small>Low end</small>${say(r.low_t)}</span><span class="m"><small>Expected</small>${say(r.mid_t)}</span><span><small>High end</small>${say(r.high_t)}</span></div></div>`; }
// extra detail under an answer, only when it was asked for
function card(c) {
  if (!c) return "";
  if (c.kind === "history") return history(c.versions);
  if (c.kind === "duo") return `<table class="duo"><thead><tr><td></td>${c.names.map(n => `<th scope="col">${esc(n)}</th>`).join("")}</tr></thead><tbody>${c.rows.map(([h, xs]) => `<tr><th scope="row">${esc(h)}</th>${xs.map(x => `<td>${say(x)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  if (c.kind === "brief") return `<div class="sheet"><h3>${esc(c.title)}</h3><dl>${c.rows.map(([h, x]) => `<dt>${esc(h)}</dt><dd contenteditable="plaintext-only" role="textbox" aria-label="${esc(h)}" spellcheck="false">${esc(words(x))}</dd>`).join("")}</dl><button type="button" data-copy>Copy this brief</button></div><p class="aside">${esc(c.note)}</p>`;
  return `<dl class="proof">${c.rows.map(([h, x]) => `<dt>${esc(h)}</dt><dd>${say(x)}</dd>`).join("")}</dl><p class="aside">${esc(c.note)}</p>`;
}
// every version of the plan, with the message that led to it
function versions() {
  return [...past, cur].map((p, i, L) => {
    const v = p.view, o = i && L[i - 1].view, ids = x => x.rows.map(r => r.id), plus = o ? ids(v).filter(x => !ids(o).includes(x)).length : 0, minus = o ? ids(o).filter(x => !ids(v).includes(x)).length : 0;
    const bits = [plus && `${plus} in`, minus && `${minus} out`, o && o.budget !== v.budget && `budget was ${o.budget_text}`].filter(Boolean);
    return { why: i ? p.why || "A change" : "First plan", sum: `${v.budget_text}, ${v.rows.length} creator${v.rows.length === 1 ? "" : "s"}, about ${big(v.expected)} views`, diff: o ? bits.join(", ") || "Same creators" : "" };
  });
}
const history = L => `<ol class="steps">${L.map(x => `<li><b>${esc(x.why)}</b><span>${esc(x.sum)}</span>${x.diff ? `<small>${esc(x.diff)}</small>` : ""}</li>`).join("")}</ol>`;
function showHistory(you) { talk.push({ you, me: [{ t: past.length ? "Here's every version so far, with what you said each time." : "This is still the first plan, so nothing has changed yet." }], card: { kind: "history", versions: versions() } }); reply(); save(); }
function compare(c) { const m = Math.max(...c.map(x => x.high)); return `<table class="cmp"><caption>Expected views, with the low to high range</caption><tbody>${c.map(x => `<tr${x.now ? ' class="now"' : ""}><th scope="row">${esc(x.text)}<small>${esc(x.cpm)} per 1,000</small></th><td><b>${esc(x.views_t)}</b><div class="rng"><i style="left:${x.low / m * 100}%;right:${100 - x.high / m * 100}%"></i><u style="left:${x.views / m * 100}%"></u></div><small>${esc(x.low_t)} to ${esc(x.high_t)}</small></td><td>${x.budget === cur.state.budget ? "<small>This plan</small>" : `<button type="button" data-budget="${x.budget}" data-text="${esc(x.text)}">Use this</button>`}</td></tr>`).join("")}</tbody></table>`; }
const big = n => n >= 999500 ? (n / 1e6).toFixed(1) + "M" : n >= 1000 ? Math.round(n / 1e3) + "K" : String(Math.round(n));
function versus(v) { const m = Math.max(v.ours, v.theirs, 1); return `<div class="vs">${[["This plan", v.ours, "#8c1a5b"], ["Most-followed creators", v.theirs, "#6c5563"]].map(([n, x, c]) => `<div><b>${n}</b><div class="track"><div class="fill" style="width:${x / m * 100}%;background:${c}"></div></div><span>${big(x)} views</span></div>`).join("")}</div>`; }
function chips() {
  const v = cur.view, c = [], b = v.budget, r = n => "₹" + n.toLocaleString("en-IN");
  if (b > 60000) c.push(`Cut the budget to ${r(Math.round(b * .6 / 10000) * 10000)}`);
  if (v.left_out.length) c.push("Why not the most followed one?"); const g = v.focus?.id; if (["sales", "profit", "acquisition", "traffic"].includes(g)) c.unshift("Where do buyers drop off?", cur.state.target ? "Will it pay for itself?" : "I have a sales target"); else if (g === "awareness") c.splice(1, 0, "I want sales"); c.push("Write a brief for the biggest bet", "Write a memo for my CFO", "Compare budgets", "Will it pay for itself?", "What could go wrong?"); if (!cur.state.spread) c.push("Make it safer"); c.push("What did each agent change?");
  $("#chips").innerHTML = [...new Set(c)].map(x => `<button type="button">${esc(x)}</button>`).join("");
}
function reply(wait) {
  const L = $("#log"), n = talk.length - 1;
  L.innerHTML = talk.length ? talk.map((t, k) => `<div class="turn${k === n ? " last" : ""}${t.shut ? " shut" : ""}"><p class="you">${esc(t.you)}</p>${k === n ? '<button type="button" class="x" aria-label="Close this answer">×</button>' : ""}<div class="me">${wait && k === n ? '<span class="dots">Looking at the plan</span>' : say(t.me)}${t.compare ? compare(t.compare) : ""}${card(t.card)}</div>${!wait && k === n && t.offers?.length ? `<div class="go">${t.offers.map((o, i) => `<button type="button" data-offer="${i}">${esc(o.label)}</button>`).join("")}</div>` : ""}</div>`).join("") : '<div class="hello"><h2>Question this plan</h2><p>Ask why someone is in or out, change the money, or tell me what worries you. The plan updates as we talk.</p></div>';
  const last = L.lastElementChild; if (wide.matches) L.scrollTop = last.offsetTop - 16; else last.scrollTop = 0;
}
const wide = matchMedia("(min-width:1080px)");
const save = () => { try { localStorage.setItem(MINE, JSON.stringify({ cur, past: past.length > 15 ? [past[0], ...past.slice(-14)] : past, talk: talk.slice(-12), approved, real })); } catch {} };

async function send(text, action) {
  if (busy || !cur) return; text = text.trim(); if (!text) return; busy = true;
  const history = talk.slice(-3).flatMap(t => ["Manager: " + t.you, "You: " + words(t.me)]);
  talk.push({ you: text, me: [] }); reply(true); $("#plan").classList.add("busy"); const slow = setTimeout(() => { const d = $(".dots"); if (d) d.textContent = "Thinking it over. Open questions can take a few seconds"; }, 1500);
  try {
    const r = await post("/api/turn", { text, action, state: cur.state, history });
    if (r.do) { talk.pop(); r.do === "undo" ? undo() : r.do === "history" ? showHistory(text) : r.do === "memo" ? (reply(), memo()) : approve(); }
    else {
      const moved = JSON.stringify({ ...r.state, last: 0, asked: 0, asking: 0 }) !== JSON.stringify({ ...cur.state, last: 0, asked: 0, asking: 0 });
      const why = moved ? text : cur.why; if (moved) past.push({ state: cur.state, view: cur.view, why: cur.why }); else r.changes = null;
      Object.assign(talk.at(-1), { me: r.reply, offers: r.offers, compare: r.compare, card: r.card }); const y = scrollY; cur = { state: r.state, view: r.view, changes: r.changes, why }; draw(); scrollTo(0, moved ? 0 : y);
    }
  } catch { talk.at(-1).me = [{ t: "I couldn't reach the planner, so nothing has changed. Try sending that again." }]; reply(); $("#say-text").value ||= action ? "" : text; }
  clearTimeout(slow); $("#plan").classList.remove("busy"); busy = false;
}
function undo() { const p = past.pop(); if (!p) { talk.push({ you: "Undo", me: [{ t: "This is the first version, so there's nothing to undo." }] }); reply(); return; } cur = { ...p, changes: null }; talk.push({ you: "Undo", me: [{ t: "Done. You're back to the version before." }] }); draw(); }
// approved holds the server's fingerprint of this exact plan, so results can't be shown for any other
async function approve() {
  if (!cur || approved) return; const b = $("#approve"), at = cur; b.disabled = true;
  try { const r = await post("/api/approve", cur.state); if (cur !== at) return; approved = r.approval; real = null; draw(); scrollTo(0, 0); }
  catch { talk.push({ you: "Approve plan", me: [{ t: "I couldn't record your approval, so the plan is still open. Try again." }] }); b.disabled = false; reply(); }
}

// the memo is written by the server from this exact plan, and says approved only if this plan was
async function memo() {
  const M = $("#memo"); let m; try { m = await post("/api/memo", { state: cur.state, approval: approved }); } catch { talk.push({ you: "Write the memo", me: [{ t: "I couldn't write the memo just now. Try again in a moment." }] }); reply(); return; }
  M.innerHTML = `<div class="bar"><button type="button" data-m="print">Print or save as PDF</button><button type="button" data-m="close">Close</button></div><article><p class="stamp${m.approved ? " yes" : ""}">${esc(m.status)}</p><h1>${esc(m.title)}</h1>${m.sections.slice(0, 3).map(part).join("")}
   <table><thead><tr><th scope="col">Creator</th><th scope="col">Posts</th><th scope="col">Cost</th>${m.sums.held ? '<th scope="col">Held</th>' : ""}<th scope="col">Expected views</th></tr></thead><tbody>${m.table.map(r => `<tr><th scope="row">${esc(r.name)}</th><td>${r.posts}</td><td>${esc(r.amount)}</td>${m.sums.held ? `<td>${esc(r.held)}</td>` : ""}<td>${esc(r.views)}</td></tr>`).join("")}</tbody><tfoot><tr><th scope="row">Total</th><td>${m.sums.posts}</td><td>${esc(m.sums.amount)}</td>${m.sums.held ? `<td>${esc(m.sums.held)}</td>` : ""}<td>${esc(m.sums.views)}</td></tr></tfoot></table>
   ${m.sections.slice(3).map(part).join("")}<p class="ref">Plan ${esc(m.mark)}, data ${esc(m.data)}. Creator names are hidden. Every figure comes from the plan itself.</p></article>`;
  M.showModal(); M.scrollTop = 0;
}
const part = s => `<section><h2>${esc(s.title)}</h2>${s.lines.map(l => `<p>${esc(words(l))}</p>`).join("")}</section>`;
$("#memo").onclick = e => { const k = e.target.dataset.m; if (k === "close" || e.target === $("#memo")) $("#memo").close(); else if (k === "print") print(); };
$("#say").onsubmit = e => { e.preventDefault(); const i = $("#say-text"), t = i.value; i.value = ""; send(t); };
$("#chips").onclick = e => { const b = e.target.closest("button"); if (b) send(b.textContent); };
$("#plan").addEventListener("toggle", e => { if (e.target.matches(".tests")) testsOpen = e.target.open; if (e.target.matches(".aim")) aimOpen = e.target.open; }, true);
$("#saved").onclick = () => showHistory("Show the history"); $("#undo").onclick = undo; $("#approve").onclick = approve;
$("#fresh").onclick = () => { try { localStorage.removeItem(MINE); } catch {} cur = null; goal = null; $("#work").hidden = true; $("#start").hidden = false; $("#ask").hidden = true; $("#goal-text").value = ""; $("#goal-text").focus(); };
$("#log").onclick = e => { const k = e.target.closest("[data-copy]"); if (k) { const L = [...k.parentNode.querySelectorAll("h3,dt,dd")].map(x => x.tagName === "DT" ? x.textContent + ": " : x.textContent + "\n").join(""); navigator.clipboard.writeText(L).then(() => k.textContent = "Copied", () => k.textContent = "Copying is blocked here"); return; } const t = talk.at(-1), u = e.target.closest("[data-budget]"); if (u) return send(`Use ${u.dataset.text}`, { type: "budget", money: +u.dataset.budget }); if (e.target.closest(".x")) { t.shut = true; reply(); } const o = e.target.closest("[data-offer]"); if (o) { const x = t.offers[o.dataset.offer]; if (x.dismiss) { t.shut = true; reply(); } else send(x.label, x.action); } };
$("#plan").onclick = async e => {
  const b = e.target.closest("button"); if (!b || b.classList.contains("fig")) return; const d = b.dataset;
  if (d.more) { openRows.has(d.more) ? openRows.delete(d.more) : openRows.add(d.more); draw(); $(`[data-more="${d.more}"]`)?.focus(); }
  else if (d.row) { const i = cur.view.rows.findIndex(r => r.id === d.row); if (i > 7) showAll = true; openRows.add(d.row); draw(); $("#r-" + d.row).scrollIntoView({ behavior: "smooth", block: "center" }); }
  else if (d.agent) send(`Show ${d.name}'s evidence`, { type: "evidence", agent: d.agent });
  else if (d.why) send(`Why not ${d.name}?`, { type: "why_not", who: d.why });
  else if (d.drop) send(`Drop ${d.name}`, { type: "exclude", ids: [d.drop] });
  else if (d.q) { const q = cur.view.question; d.q === "yes" ? send(q.yes.label, q.yes.action) : send(q.no.label, q.no.action || { type: "keep" }); }
  else if (d.do === "all") { showAll = true; draw(); }
  else if (d.do === "correct") { const i = $("#say-text"); i.value = "Actually, focus on "; i.focus(); }
  else if (d.goal) { aimOpen = false; send(`Make the goal ${d.name.toLowerCase()}`, { type: "goal", goal: d.goal }); }
  else if (d.stage) { aimOpen = false; send(`We're at this stage: ${d.name.toLowerCase()}`, { type: "stage", stage: d.stage }); }
  else if (d.brief) send(`Write a brief for ${d.name}`, { type: "brief", ids: [d.brief] });
  else if (d.do === "forget") send("Forget my business details", { type: "forget" });
  else if (d.do === "memo") memo();
  else if (d.do === "print") print();
  else if (d.do === "reopen") { approved = null; real = null; draw(); }
  else if (d.do === "copy") { const v = cur.view, t = [`Creator plan, ${v.budget_text} (simulated prices)`, words(v.reading), words(v.sub), "", ...v.rows.map(r => `${r.name}: ${r.posts} post${r.posts > 1 ? "s" : ""}, ${r.amount_text}${r.held ? `, ${r.held_text} held` : ""}. Expect ${r.views} views. ${r.ask}${(r.tags || []).join(", ")}${r.tags?.length ? "." : ""} ${words(r.stop)}`)].join("\n"); try { await navigator.clipboard.writeText(t); b.textContent = "Copied"; } catch { b.textContent = "Copying is blocked here"; } }
  else if (d.do === "replay") { b.disabled = true; b.textContent = "Looking up the results"; try { real = await post("/api/outcome", { state: cur.state, approval: approved }); draw(); $(".real").scrollIntoView({ behavior: "smooth", block: "start" }); } catch (x) { if (x.message === "409") { approved = null; talk.push({ you: "See what really happened", me: [{ t: "This plan isn't the one you approved any more, so please look it over and approve it again." }] }); draw(); scrollTo(0, 0); return; } b.disabled = false; b.textContent = "Couldn't load them. Try again"; } }
};
/* where a figure comes from */
const tip = $("#tip"); let pinned = null;
const show = f => { tip.textContent = SRC[f.dataset.src] || ""; tip.hidden = false; const r = f.getBoundingClientRect(), t = tip.getBoundingClientRect(); tip.style.left = Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2)) + "px"; tip.style.top = (r.top - t.height - 8 > 0 ? r.top - t.height - 8 : r.bottom + 8) + "px"; };
const hide = () => { tip.hidden = true; pinned = null; };
addEventListener("pointerover", e => { const f = e.target.closest?.(".fig"); if (f && e.pointerType === "mouse") show(f); else if (!pinned && e.pointerType === "mouse") hide(); });
addEventListener("click", e => { const f = e.target.closest?.(".fig"); if (f) { show(f); pinned = f; } else hide(); });
addEventListener("focusout", hide); addEventListener("scroll", hide, { passive: true }); addEventListener("keydown", e => e.key === "Escape" && hide());
addEventListener("resize", () => cur && !$("#work").hidden && strip(cur.view));

try { const s = JSON.parse(localStorage.getItem(MINE)); if (s?.cur?.view?.rows && s.cur.state) { ({ cur, past, talk, approved, real } = s); if (typeof approved !== "string") { approved = null; real = null; } talk.forEach(t => t.shut = true); draw(); } } catch { try { localStorage.removeItem(MINE); } catch {} }
}
