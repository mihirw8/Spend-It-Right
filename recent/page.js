// Everything from the spreadsheet is put on the page as text, never as HTML.
const $ = s => document.querySelector(s); let state = null, file = null;
const el = (t, c, x, ...k) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; e.append(...k.filter(Boolean)); return e };
const TRY = ["A home decor and craft brand, ₹10 lakh", "Travel luggage, ₹12 lakh", "A jewellery brand, ₹8 lakh", "A tea brand, ₹10 lakh", "Sunscreen for college students, ₹10 lakh"];
const ASK = { home: "A home decor brand", art: "Craft kits", fashion: "A fashion brand", travel: "A travel brand", parenting: "A baby products brand", tech: "A new phone", comedy: "A comedy show", food: "A food brand", coffee: "A tea brand", fitness: "Gym wear for fitness", books: "A new book", sports: "A sports brand", lifestyle: "A lifestyle brand" };
const msg = t => { $("#msg").hidden = !t; $("#msg").textContent = t || "" };
async function post(url, body, raw) {
  try { const r = await fetch(url, { method: "POST", headers: { "x-local": "1", ...(raw ? {} : { "content-type": "application/json" }) }, body: raw ? body : JSON.stringify(body) }); return await r.json() }
  catch { return { error: "The app isn't answering. Check that the black window running it is still open." } }
}
function status(d) {
  if (d.error) msg(d.error); file = d.file; $("#need").hidden = !!file; $("#f").hidden = !file; $("#tries").replaceChildren(); $("#about").replaceChildren(); if (!file) return;
  TRY.forEach(x => { const b = el("button", "", x); b.onclick = () => { $("#t").value = x; go(x) }; $("#tries").append(b) });
  const b = el("button", "fig", "Use another file"); b.onclick = () => $("#file").click();
  $("#about").append(`${file.creators} creators, ${file.when}. ${file.usable} have reels of their own with views, ${file.reels} reels in all, read on ${file.checked}. Estimates are the middle of each creator's own reels this week. This is not our trained model, which needs at least ten older posts. Prices are simulated. `, b);
}
function card(r) {
  const h = el("h4", "", r.name), L = el("div", "", null, h);
  if (r.who) { const a = el(r.who.url ? "a" : "span", "who", `${r.who.name} (@${r.who.handle})`); if (r.who.url) { a.href = r.who.url; a.target = "_blank"; a.rel = "noreferrer" } L.append(a) }
  L.append(el("p", "", r.why), el("p", "soft", r.basis)); if (r.out) L.append(el("p", "warn", r.out)); if (r.check) L.append(el("p", "warn", r.check)); r.notes.forEach(n => L.append(el("p", "soft", n)));
  const u = el("ul", "reels"); r.list.forEach(p => { const x = `${p.day}: ${p.views} views`, i = el("li", p.on ? "on" : ""); if (p.url && /^https:\/\/www\.instagram\.com\//.test(p.url)) { const a = el("a", "", x); a.href = p.url; a.target = "_blank"; a.rel = "noreferrer"; i.append(a) } else i.textContent = x; u.append(i) }); L.append(u);
  const m = el("div", "m", null, el("b", "", r.posts ? r.amount_t : r.price_t), el("small", "", r.posts ? `${r.posts} post${r.posts > 1 ? "s" : ""} at ${r.price_t}` : "a post"), el("small", "", `About ${r.est_t} views a post`), el("small", "", `${r.per1000} per thousand`), el("small", "", `${r.followers} followers`));
  return el("article", "c", null, L, m);
}
function draw(p) {
  const P = $("#res"); P.replaceChildren(el("p", "soft", `Looking for creators who post about ${p.looking}, with ${p.budget}.`), el("h2", "", p.head), el("p", "sub", p.sub));
  if (p.picks.length) P.append(el("h3", "", "Who I'd back"), ...p.picks.map(card));
  if (p.rest.length) P.append(el("h3", "", "They fit, but I left them out"), ...p.rest.map(card));
  if (p.no_reel.length) P.append(el("p", "soft", `${p.no_reel.join(", ")} also posted about this, but with no reel of their own this week, so there are no views to judge by.`));
  if (p.picks.length) P.append(el("p", "soft", "One week is too little to check followers, steady reach or trends, so I haven't judged those. New reels were still gaining views when they were read."));
  if (!p.picks.length) { const d = el("div", "key"); p.menu.forEach(m => { const t = `${m.label}: ${m.n}`; if (!ASK[m.topic]) return d.append(el("span", "", t)); const b = el("button", "small", t); b.onclick = () => { const x = `${ASK[m.topic]}, ₹10 lakh`; $("#t").value = x; go(x) }; d.append(b) }); P.append(el("h3", "", "What these creators post about"), d) }
}
async function go(text) {
  const d = await post("/recent/plan", { text, state, names: $("#names").checked }); msg(d.error || d.ask || d.say);
  if (d.plan) { state = d.state; draw(d.plan); $("#t").placeholder = "Try another product, change the budget, or ask about creator 12"; if (text) $("#t").value = "" }
}
$("#f").onsubmit = e => { e.preventDefault(); const t = $("#t").value.trim(); if (t) go(t) };
$("#names").onchange = () => state && go("");
$("#pick").onclick = () => $("#file").click();
$("#file").onchange = async e => { const f = e.target.files[0]; if (!f) return; msg(""); const d = await post("/recent/file", f, true); if (d.error) msg(d.error); else { state = null; $("#res").replaceChildren(); status(d) } e.target.value = "" };
fetch("/recent/status").then(r => r.json()).then(status);
