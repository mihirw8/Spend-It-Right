{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const SRC = { you: "You told me this", model: "Predicted by our trained model", data: "From real posts, recorded before the plan date", price: "Simulated price, not a real quote", calc: "Worked out from this plan", test: "Measured when we tested on later posts", real: "What the posts really got by day 7", placeholder: "Placeholder. This part isn't finished yet" };
// every figure arrives with its source, so it can always be questioned
const say = segs => (segs || []).map(g => g.v === undefined ? esc(g.t) : `<button type="button" class="fig s-${esc(g.s)}" data-src="${esc(g.s)}">${esc(g.v)}</button>`).join("");
const words = segs => (segs || []).map(g => g.v ?? g.t).join("");
const HUES = ["#b4bffb", "#f2bcd9", "#d8c6fb", "#a9d2f3", "#d3d6e6", "#e6b9c0"];
const EX = ["We're launching a sunscreen for college students and we have ₹10 lakh.", "A budget gaming headset for students. We can spend ₹8 lakh, and nothing violent please.", "High-protein snack bars for working adults, ₹5 lakh."];
const MINE = "spend-it-right-v3";
let cur = null, past = [], talk = [], goal = null, approved = null, real = null, busy = false, openRows = new Set(), showAll = false, aimOpen = false, tab = "overview", draft = {};
const TABS = [["overview", "Overview"], ["creators", "Creators"], ["business", "Business"], ["risks", "Risks and proof"], ["memo", "Memo and briefs"]];

/* opening screen */
const BEATS = ["You start with one budget: <b>₹10,00,000</b>.", "It's split across <b>10 creators</b>. A wider piece means more money. Gold is held back until a trial post does well.", "Each creator's share, lifted by the views we expect. That's about <b>1.8M</b> views in all.", "Cut it to <b>₹6,00,000</b> and it plans again: <b>9 creators</b>, about <b>1.0M</b> views."];
// the moving scene loads after the page is usable, and never for people who asked for less motion or less data. They keep the still picture
function scene() {
  if (scene.on || cur || matchMedia("(prefers-reduced-motion:reduce)").matches || navigator.connection?.saveData) return; scene.on = true; const C = $("#hero"), B = $(".beats"), mark = n => { $("#beat").innerHTML = BEATS[n]; for (const b of B.querySelectorAll("[data-beat]")) b.toggleAttribute("aria-current", +b.dataset.beat === n); };
  import("/hero.js").then(m => m.mount(C, { onbeat: mark })).then(h => { C.parentElement.classList.add("live"); B.hidden = false; mark(0); let off = false; const hold = v => { off = v; h.pause(v); $("#hold").textContent = v ? "Play" : "Pause"; $("#hold").setAttribute("aria-pressed", v); };
    B.onclick = e => { const b = e.target.closest("button"); if (!b) return; if (b.id === "hold") return hold(!off); hold(true); h.go(+b.dataset.beat); }; }).catch(() => {});
}
$("#examples").innerHTML = EX.map((x, i) => `<button type="button" data-ex="${i}" title="${esc(x)}">${["Sunscreen, ₹10 lakh", "Gaming headset, ₹8 lakh", "Snack bars, ₹5 lakh"][i]}</button>`).join("");
$("#examples").onclick = e => { const b = e.target.closest("button"); if (b) { $("#goal-text").value = EX[b.dataset.ex]; begin(); } };
$("#again").onclick = () => { $("#goal").scrollIntoView({ block: "center" }); $("#goal-text").focus({ preventScroll: true }); };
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
    const r = await post("/api/turn", { text, goal, aim: $("#goal-aim").value || null, unit: $("#goal-unit").value.trim() || null });
    if (r.field) { ask(r.ask); $("#goal-unit").focus(); } else if (r.ask) { goal = r.goal; ask(r.ask); $("#goal-text").value = ""; $("#goal-text").placeholder = "Type your answer"; $("#goal-text").focus(); }
    else { cur = r; past = []; talk = []; approved = null; real = null; goal = null; openRows.clear(); showAll = false; draft = {}; scrollTo(0, 0); draw(); }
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
  return `<article class="row" id="r-${esc(r.id)}"><div class="txt"><h3><i class="dot" style="--c:${hue[r.topic]}"></i>${esc(r.name)}${r.decision === "pilot" ? '<span class="tag">Trial first</span>' : ""}${r.fair?.over ? '<span class="tag over">Costs more than it makes you</span>' : ""}${r.asked ? '<span class="tag new">You asked</span>' : isNew ? '<span class="tag new">New</span>' : ""}<small>${esc(r.followers)} followers</small></h3>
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
  const diff = ch && (ch.added.length || ch.removed.length || ch.changed.length) ? `<section class="diff"><h2>What changed</h2><dl>${ch.removed.length ? `<dt>Out</dt><dd>${names(ch.removed)}</dd>` : ""}${ch.added.length ? `<dt>In</dt><dd>${names(ch.added)}</dd>` : ""}${ch.changed.length ? `<dt>Changed</dt><dd>${ch.changed.map(x => `${esc(x.name)} (${esc(x.frm)}, now ${esc(x.to)})`).join(", ")}</dd>` : ""}</dl></section>` : "";
  const S = {};
  S.overview = `${approved ? `<section class="signed"><h1>Approved: ${esc(v.spent_text)} across ${v.rows.length} creator${v.rows.length > 1 ? "s" : ""}.</h1>
    <ol><li>Get real quotes before you book. The prices here are simulated.</li><li>Book the first post with each creator and count views after seven days.</li>${sample ? `<li>${say(sample.stop).replace("If the first post gets", `For ${esc(sample.name)}, if the first post gets`)} Each creator has their own mark in the Creators section.</li>` : ""}${held.length ? `<li>Keep ${esc(v.held_text)} back until the trial posts report.</li>` : ""}</ol>
    <div>${v.can_replay && !real ? '<button type="button" data-do="replay">See what really happened</button>' : ""}<button type="button" class="alt" data-do="memo">Memo for the CEO or CFO</button><button type="button" class="alt" data-do="copy">Copy the plan</button><button type="button" class="alt" data-do="print">Print or save as PDF</button><button type="button" class="alt" data-do="reopen">Change something</button></div></section>${real ? replay() : ""}` : ""}
  <section class="top"><p class="reading">${say(v.reading)} ${approved ? "" : '<button type="button" data-do="correct">Not quite right?</button>'}</p>${v.focus && !approved ? aim(v.focus) : ""}${approved ? "" : `<h1>${say(v.head)}</h1>`}<p class="sub">${say(v.under || v.sub)}</p>${v.worth ? `<p class="sub pays">${say(v.worth)}</p>` : ""}
   ${v.few ? '<p class="note">This is fewer than four creators, so one quiet week would hurt. A wider topic or more budget would help.</p>' : ""}</section>
  ${diff}
  ${v.range ? `<section class="panel"><h2>Views to expect</h2>${spread(v.range)}<p class="basis">Based on past TikTok posts up to 13 January 2025. It's a range, not a promise.</p></section>` : ""}
  ${v.rows.length ? `<section class="panel money"><h2>Where the money goes</h2><div role="group" aria-label="Where the money goes"><div id="strip-slot"></div></div><p class="key">${Object.entries(hue).map(([t, c]) => `<span><i style="--c:${c}"></i>${esc(v.rows.find(r => r.topic === t).name.replace(/ creator \d+$/, ""))}</span>`).join("")}${v.held ? '<span><i class="h"></i>On hold until the trial post reports</span>' : ""}<span>${esc(v.budget_text)} in all. Prices are simulated, not real quotes.</span></p>${ph.length ? `<p class="note">Still being built: ${esc(ph.join(" and "))}. Don't rely on those parts yet.</p>` : ""}</section>` : ""}
  ${v.question && !approved ? `<section class="ask"><h2>${esc(v.question.text)}</h2><p>${say(v.question.yes.effect)}</p><div><button type="button" data-q="yes">${esc(v.question.yes.label)}</button><button type="button" data-q="no">${esc(v.question.no.label)}</button></div></section>` : ""}
  ${approved && past.length ? `<details class="tests"><summary>How we got here</summary>${history(versions())}</details>` : ""}`;
  S.creators = `${v.rows.length ? `<section><h3 class="big">Who I'd back</h3>${v.focus?.roles.length ? `<p class="jobs">${v.focus.roles.map(x => `<span><b>${esc(x.name)}</b> ${say([x.posts])}, ${say([x.money])}</span>`).join("")}<small>A suggested job for each post.</small></p>` : ""}${few.map(r => row(r, hue, ch)).join("")}${few.length < v.rows.length ? `<button type="button" class="small all" data-do="all">Show ${v.rows.length - few.length} smaller bets</button>` : ""}</section>` : ""}
  <section class="out"><h3 class="big">Who I left out</h3><ul>${v.left_out.map(x => `<li><div><b>${esc(x.name)}</b><br>${say(x.text)}</div>${approved ? "" : `<button type="button" class="small" data-why="${esc(x.id)}" data-name="${esc(x.name)}">Why not?</button>`}</li>`).join("") || "<li>Nobody else fits this brief.</li>"}</ul></section>`;
  S.business = business(v.business);
  S.risks = `${v.risks.length ? `<section class="wrong"><h3 class="big">What could prove me wrong</h3><ul>${v.risks.map(x => `<li>${say(x)}</li>`).join("")}</ul></section>` : ""}
  ${v.agents?.length ? `<section><h3 class="big">What each agent found</h3><div class="agents">${v.agents.map(c => `<article class="panel"><h3>${esc(c.title)}</h3><dl>${c.rows.map(([h, x]) => `<dt>${esc(h)}</dt><dd>${say(x)}</dd>`).join("")}</dl></article>`).join("")}</div><p class="soft">${esc(v.agents[0].note)}</p></section>` : ""}
  ${v.tests?.length ? `<section class="proven"><h3 class="big">How I've been tested</h3><p>On real posts from ${esc(v.test_dates)}, which the model never saw in training.</p><dl>${v.tests.map(t => `<div><dt>${esc(t.title)}</dt><dd>${say(t.text)}</dd></div>`).join("")}</dl></section>` : ""}`;
  S.memo = papers(v);
  P.innerHTML = TABS.map(([k, n]) => `<div class="pane" id="p-${k}" role="region" aria-label="${n}">${k === "overview" ? "" : `<h2 class="sec">${n}</h2>`}${S[k]}</div>`).join("") + `<p class="foot">Planned as if today were 13 January 2025, from real public TikTok posts. Creator names are hidden. Tap any underlined figure to see where it comes from.</p>`;
  tabs();
  const slot = $("#strip-slot"); if (slot) { const s = keep || document.createElement("div"); s.className = "strip"; slot.replaceWith(s); strip(v); }
  $("#undo").disabled = !past.length || approved; $("#approve").hidden = approved; $("#approve").disabled = !v.rows.length; $("#dock").hidden = approved;
  $("#saved").innerHTML = approved ? "Approved" : past.length ? `Version ${past.length + 1}<span>, see history</span>` : ""; $("#saved").disabled = approved || !past.length; chips(); reply(); save();
}
/* one page, with a small menu that jumps to each part and marks where you are */
function tabs() { $("#tabs").innerHTML = TABS.map(([k, n]) => `<button type="button" data-tab="${k}">${n}</button>`).join(""); tab = ""; spy(); }
function spy() { if ($("#work").hidden) return; const end = innerHeight + scrollY >= document.documentElement.scrollHeight - 4; let k = "overview"; for (const x of document.querySelectorAll(".pane")) if (end || x.getBoundingClientRect().top < 190) k = x.id.slice(2);
  if (k === tab) return; tab = k; const L = $("#tabs"); for (const b of L.children) { if (b.dataset.tab === k) { b.setAttribute("aria-current", "true"); L.scrollLeft = b.offsetLeft - (L.clientWidth - b.offsetWidth) / 2; } else b.removeAttribute("aria-current"); } }
let due = 0; addEventListener("scroll", () => { due ||= requestAnimationFrame(() => { due = 0; spy(); }); }, { passive: true });
const calm = matchMedia("(prefers-reduced-motion:reduce)");
function go(k) { const behavior = calm.matches ? "auto" : "smooth"; k === "overview" ? scrollTo({ top: 0, behavior }) : $("#p-" + k).scrollIntoView({ behavior, block: "start" }); }
$("#tabs").onclick = e => { const b = e.target.closest("button"); if (b) go(b.dataset.tab); };
const BIZ = [["target", "Your sales target", "Work it out"], ["pay", "Does it pay back?", "Work it out"], ["leak", "Where buyers drop off", "Find the leak"]];
// each card shows its sums in big numbers, beside one labelled box for every figure it needs
function business(b) {
  const big = x => `<div class="${esc(x.kind)}"><dt>${esc(x.label)}</dt><dd>${say([x.fig])}</dd></div>`;
  return `<section class="biz"><p class="soft">These sums use only your own figures. I never guess one, and none of this is a sales forecast.</p>${BIZ.map(([g, title, act]) => { const c = b[g]; return `<article class="panel" id="b-${g}"><h3>${title}</h3>${approved ? "" : `<form data-g="${g}" novalidate>${c.boxes.map(x => `<label><span>${esc(x.label)}</span><input name="${esc(x.id)}" value="${esc(draft[g]?.[x.id] ?? x.value)}" placeholder="like ${esc(x.eg)}" maxlength="40" autocomplete="off"></label>`).join("")}<button>${act}</button></form>`}<div class="sum">${c.steps?.length ? `<dl class="nums steps3">${c.steps.map((x, i) => big({ label: x.name, fig: x.fig, kind: "" }) + (c.big[i] ? `<div class="to"><dt>${esc(c.big[i].label)}</dt><dd>${say([c.big[i].fig])}</dd></div>` : "")).join("")}</dl>` : c.big.length ? `<dl class="nums">${c.big.map(big).join("")}</dl>` : ""}${c.share != null ? `<div class="reach"><div><i style="width:${Math.max(1, c.share * 100)}%"></i></div><small>This plan's expected views are ${say([c.share_text])} of the views needed.</small></div>` : ""}<p>${esc(c.say)}</p>${approved ? "" : c.keep ? '<button type="button" class="small" data-do="payback">Keep only creators who pay back</button>' : c.kept ? '<button type="button" class="small" data-do="nopayback">Bring back the other creators</button>' : ""}</div></article>`; }).join("")}</section>`;
}
const planKey = v => v.rows.map(r => r.id + r.amount).join();
const sheet = c => `<div class="sheet"><h3>${esc(c.title)}</h3><dl>${c.rows.map(([h, x], i) => `<dt>${esc(h)}</dt><dd data-line="${i}" contenteditable="plaintext-only" role="textbox" aria-label="${esc(h)}" spellcheck="false">${esc(words(x))}</dd>`).join("")}</dl><button type="button" data-copy>Copy this brief</button></div><p class="soft">${esc(c.note)}</p>`;
const latest = v => talk.findLast(t => t.card?.kind === "brief" && t.plan === planKey(v))?.card;
function papers(v) {
  const c = latest(v), lost = talk.at(-1)?.lost;
  return `<section class="panel memo"><div><h2>Memo for your CEO or CFO</h2><p>One page with the money, the expected views, the risks and the next steps. It says ${approved ? "this plan is approved" : "this is a draft until you approve the plan"}.</p></div><button type="button" class="main" data-do="memo">Open the memo</button></section>
  ${v.rows.length ? `<section><h3 class="big">Creator briefs</h3><p>Pick a creator and I'll write their brief. Click any line of it to change the words.</p><div class="picks">${v.rows.map(r => `<button type="button" data-brief="${esc(r.id)}" data-name="${esc(r.name)}"${c?.title.includes(r.name) ? ' aria-current="true"' : ""}>${esc(r.name)}<small>${r.posts} post${r.posts > 1 ? "s" : ""}, ${esc(r.amount_text)}</small></button>`).join("")}</div>${lost ? '<p class="note" role="status">I couldn\'t write that one just now. Try again.</p>' : ""}${c ? sheet(c) : ""}</section>` : ""}`;
}
function replay() {
  const m = Math.max(...real.rows.map(r => r.ratio), 1.2), c = Math.min(m, 4);
  return `<section class="real"><h3 class="big">${say(real.head)}</h3><p>${say(real.sub)}${real.versus ? " " + say(real.versus.text) : ""}</p>${real.versus ? versus(real.versus) : ""}${real.rows.map(r => `<div class="bar"><b>${esc(r.name)}</b><div class="track"><div class="fill" style="width:${Math.min(100, r.ratio / c * 100)}%"></div><div class="mark" style="left:${100 / c}%"></div></div><span>${esc(r.got)} views</span>${r.note ? `<span class="n">${esc(r.note)}</span>` : ""}</div>`).join("")}<p class="key"><span><i style="--c:var(--teal)"></i>Real views</span><span><i style="--c:var(--ink)"></i>What I expected</span></p></section>`;
}
// low, planned and high on one line, so the size of the doubt is visible
function spread(r) { const p = n => n / r.high * 100; return `<div class="spread" style="--l:${p(r.low)}%;--m:${p(r.mid)}%"><div class="line"><i></i><b></b></div><div class="ends"><span><small>Low end</small>${say(r.low_t)}</span><span class="m"><small>Expected</small>${say(r.mid_t)}</span><span><small>High end</small>${say(r.high_t)}</span></div></div>`; }
// extra detail under an answer, only when it was asked for
function card(c) {
  if (!c) return "";
  if (c.kind === "history") return history(c.versions);
  if (c.kind === "duo") return `<table class="duo"><thead><tr><td></td>${c.names.map(n => `<th scope="col">${esc(n)}</th>`).join("")}</tr></thead><tbody>${c.rows.map(([h, xs]) => `<tr><th scope="row">${esc(h)}</th>${xs.map(x => `<td>${say(x)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
  if (c.kind === "brief") return '<button type="button" class="open" data-open="memo">Open the brief</button>';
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
function versus(v) { const m = Math.max(v.ours, v.theirs, 1); return `<div class="vs">${[["This plan", v.ours, "var(--teal)"], ["Most-followed creators", v.theirs, "#9797b5"]].map(([n, x, c]) => `<div><b>${n}</b><div class="track"><div class="fill" style="width:${x / m * 100}%;background:${c}"></div></div><span>${big(x)} views</span></div>`).join("")}</div>`; }
function chips() {
  const v = cur.view, c = [], b = v.budget, r = n => "₹" + n.toLocaleString("en-IN");
  if (b > 60000) c.push(`Cut the budget to ${r(Math.round(b * .6 / 10000) * 10000)}`);
  if (v.left_out.length) c.push("Why not the most followed one?"); const g = v.focus?.id; if (["sales", "profit", "acquisition", "traffic"].includes(g)) c.unshift("Where do buyers drop off?", cur.state.target ? "Will it pay for itself?" : "I have a sales target"); else if (g === "awareness") c.splice(1, 0, "I want sales"); c.push("Write a brief for the biggest bet", "Write a memo for my CFO", "Compare budgets", "Will it pay for itself?", "What could go wrong?"); if (!cur.state.spread) c.push("Make it safer"); c.push("What did each agent change?");
  $("#chips").innerHTML = [...new Set(c)].map(x => `<button type="button">${esc(x)}</button>`).join("");
}
function reply(wait) {
  const L = $("#log"), n = talk.length - 1;
  L.innerHTML = talk.length ? talk.map((t, k) => `<div class="turn${k === n ? " last" : ""}${t.shut ? " shut" : ""}"><p class="you">${esc(t.you)}</p>${k === n ? '<button type="button" class="x" aria-label="Close this answer">×</button>' : ""}<div class="me">${wait && k === n ? '<span class="dots">Looking at the plan</span>' : say(t.me)}${t.compare ? compare(t.compare) : ""}${card(t.card)}${t.by === "rules" ? '<p class="aside">The AI writer was busy, so this is the planner\'s own wording.</p>' : ""}</div>${!wait && k === n && t.offers?.length ? `<div class="go">${t.offers.map((o, i) => `<button type="button" data-offer="${i}">${esc(o.label)}</button>`).join("")}</div>` : ""}</div>`).join("") : '<div class="hello"><h2>Question this plan</h2><p>Ask why someone is in or out, change the money, or tell me what worries you. The plan updates as we talk.</p></div>';
  const last = L.lastElementChild; if (wide.matches) L.scrollTop = last.offsetTop - 16; else last.scrollTop = 0;
}
const wide = matchMedia("(min-width:1080px)");
const save = () => { try { localStorage.setItem(MINE, JSON.stringify({ cur, past: past.length > 15 ? [past[0], ...past.slice(-14)] : past, talk: talk.slice(-12), approved, real })); } catch {} };

const MINEKEYS = ["target", "target_orders", "aov", "rate", "profit", "seen", "extra"];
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
      Object.assign(talk.at(-1), { me: r.reply, offers: r.offers, compare: r.compare, card: r.card, by: r.by, plan: planKey(r.view) }); const y = scrollY, was = cur.state, typed = action?.type === "figures"; cur = { state: r.state, view: r.view, changes: r.changes, why };
      // go to the part an answer belongs to, so its figures are on screen
      const brief = r.card?.kind === "brief", biz = !typed && action?.type !== "forget" && MINEKEYS.some(k => JSON.stringify(was[k] ?? null) !== JSON.stringify(r.state[k] ?? null)), redone = ["added", "removed", "changed"].some(k => r.changes?.[k]?.length);
      if (brief && !wide.matches) talk.at(-1).shut = true;
      if (typed && moved) { delete draft[action.group]; if (!wide.matches) talk.at(-1).shut = true; }
      draw(); scrollTo(0, redone && !typed ? 0 : y); if (brief) $(".sheet")?.scrollIntoView({ block: "center" }); else if (biz) $("#p-business").scrollIntoView(); if (typed) $(`#b-${action.group} form button`)?.focus({ preventScroll: true });
    }
  } catch { Object.assign(talk.at(-1), { me: [{ t: "I couldn't reach the planner, so nothing has changed. Try sending that again." }], lost: true }); if (action?.type === "brief") draw(); else reply(); $("#say-text").value ||= action ? "" : text; }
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
$("#plan").addEventListener("toggle", e => { if (e.target.matches(".aim")) aimOpen = e.target.open; }, true);
$("#saved").onclick = () => showHistory("Show the history"); $("#undo").onclick = undo; $("#approve").onclick = approve;
$("#fresh").onclick = () => { try { localStorage.removeItem(MINE); } catch {} cur = null; goal = null; $("#work").hidden = true; $("#start").hidden = false; $("#ask").hidden = true; $("#goal-text").value = ""; scrollTo(0, 0); $("#goal-text").focus({ preventScroll: true }); scene(); };
$("#log").onclick = e => { const k = e.target.closest("[data-open]"); if (k) { if (!wide.matches) { talk.at(-1).shut = true; reply(); } return go(k.dataset.open); } const t = talk.at(-1), u = e.target.closest("[data-budget]"); if (u) return send(`Use ${u.dataset.text}`, { type: "budget", money: +u.dataset.budget }); if (e.target.closest(".x")) { t.shut = true; reply(); } const o = e.target.closest("[data-offer]"); if (o) { const x = t.offers[o.dataset.offer]; if (x.dismiss) { t.shut = true; reply(); } else send(x.label, x.action); } };
$("#plan").addEventListener("input", e => { const g = e.target.form?.dataset.g, n = e.target.dataset.line; if (g) (draft[g] ??= {})[e.target.name] = e.target.value; else if (n) { latest(cur.view).rows[n][1] = [{ t: e.target.textContent }]; save(); } });
$("#plan").addEventListener("submit", e => { e.preventDefault(); const g = e.target.dataset.g, vals = Object.fromEntries(new FormData(e.target)), given = [...e.target.elements].filter(x => x.name && x.value.trim()).map(x => `${x.labels[0].textContent.toLowerCase()} ${x.value.trim()}`); send(given.length ? `My figures: ${given.join(", ")}` : "Clear those figures", { type: "figures", group: g, values: vals }); });
$("#plan").onclick = async e => {
  const b = e.target.closest("button"); if (!b || b.classList.contains("fig") || b.form) return; const d = b.dataset;
  if ("copy" in d) { const L = [...b.parentNode.querySelectorAll("h3,dt,dd")].map(x => x.tagName === "DT" ? x.textContent + ": " : x.textContent + "\n").join(""); navigator.clipboard.writeText(L).then(() => b.textContent = "Copied", () => b.textContent = "Copying is blocked here"); return; }
  if (d.more) { openRows.has(d.more) ? openRows.delete(d.more) : openRows.add(d.more); draw(); $(`[data-more="${d.more}"]`)?.focus(); }
  else if (d.row) { const i = cur.view.rows.findIndex(r => r.id === d.row); if (i > 7) showAll = true; openRows.add(d.row); draw(); $("#r-" + d.row).scrollIntoView({ behavior: "smooth", block: "center" }); }
  else if (d.why) send(`Why not ${d.name}?`, { type: "why_not", who: d.why });
  else if (d.drop) send(`Drop ${d.name}`, { type: "exclude", ids: [d.drop] });
  else if (d.q) { const q = cur.view.question; d.q === "yes" ? send(q.yes.label, q.yes.action) : send(q.no.label, q.no.action || { type: "keep" }); }
  else if (d.do === "all") { showAll = true; draw(); }
  else if (d.do === "correct") { const i = $("#say-text"); i.value = "Actually, focus on "; i.focus(); }
  else if (d.goal) { aimOpen = false; send(`Make the goal ${d.name.toLowerCase()}`, { type: "goal", goal: d.goal }); }
  else if (d.stage) { aimOpen = false; send(`We're at this stage: ${d.name.toLowerCase()}`, { type: "stage", stage: d.stage }); }
  else if (d.brief) send(`Write a brief for ${d.name}`, { type: "brief", ids: [d.brief] });
  else if (d.do === "forget") send("Forget my business details", { type: "forget" });
  else if (d.do === "payback") send("Keep only creators who pay back", { type: "payback", on: true });
  else if (d.do === "nopayback") send("Bring back the other creators", { type: "payback", on: false });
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
if (!cur) { const later = window.requestIdleCallback || (f => setTimeout(f, 300)); document.readyState === "complete" ? later(scene) : addEventListener("load", () => later(scene)); }
}
