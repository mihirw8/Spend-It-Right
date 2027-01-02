"""Direct answers to the questions a manager asks about a plan. Each one is worked out from this plan, and where a change
would settle the worry, the change is planned for real first, so the manager hears its cost before choosing it."""
import math
from core import brain as B
from core.fmt import inr, num, pct
from core.say import F, tag

def ABOUT():
    """Question ids with what each covers. The language model picks from this list; the rules in understand.py do the same."""
    return {"posts_each": "why several posts from the same creator, or wanting fewer posts each", "few_creators": "why so few creators, or wanting more people", "many_creators": "why so many creators",
        "money_on_one": "too much money or budget on one creator", "expensive": "why a creator costs so much, or is pricey", "more_for": "wanting more posts from, or more money for, a creator", "flop": "what happens if posts or creators fail, or don't work",
        "real": "whether the data, creators or views are real, and how old they are", "unspent": "money left over, or using the whole budget", "big_names": "why no famous or big creators, or why small ones", "how_chosen": "how or why these creators were chosen",
        "best": "the best or safest creator", "weakest": "the weakest creator, or which one to remove", "low_views": "why views are low", "more_views": "how to get more views or a better result", "range": "why the range is so wide",
        "held": "money on hold, or why someone is on trial", "what_to_post": "what creators should make or say", "when": "timing, when results arrive, when to post", "topics_why": "why creators from other topics are included", "enough": "whether the budget is enough or should change",
        "next_step": "what to do next, or how to book", "platform": "other platforms such as Instagram or YouTube", "names": "who the creators really are, or contacting them", "audience": "audience age, gender, city, country or language", "sales": "whether it will bring sales",
        "record": "a named creator's followers, usual views or past posts", "yes_no": "a bare yes or no", "staged": "paying in parts, in advance or after results", "trial_fails": "what happens if the trial post fails", "vs_ai": "why not just ask ChatGPT or another AI", "views_target": "wanting a certain number of views", "without": "whether to remove a named creator, or what happens without them", "totals": "how many posts, views or creators, or how much money, in total", "expected": "what expected views, the range or a trial means", "good_plan": "whether this is a good plan, or why to believe it", "most_money": "who gets the most money", "vs_famous": "how this compares with picking the most followed creators", "avoided": "who or what was left out", "price_how": "where prices come from", "guarantee": "whether results are certain or guaranteed", "hello": "greetings", "thanks": "thanks or agreement", "help": "what the assistant can do"}

def s_(n): return "" if n == 1 else "s"
def what_if(s, plan, **change):
    """Plan the change for real. Returns the new plan, facts, and a sentence tail comparing expected views."""
    new = B.plan_of({**s, **change}); a, b = plan["totals"]["expected_views"], new["totals"]["expected_views"]; d = b - a
    f = dict(wv=F(num(b), "model"), wd=F(num(abs(d)), "model"), wn=F(B.count(new["totals"]["creators"], "creator"), "calc"))
    return new, f, ("about the same views, {{wv}}" if abs(d) < .01 * max(1, a) else "about {{wv}} views, {{wd}} " + ("fewer" if d < 0 else "more") + " than now")
def moved(plan, new): return B.compare(plan, new)["money_moved"] > 0
def offer(label, **action): return dict(label=label, action=action)
def value(r): return r["amount"] / max(1, r["expected_views"])
def tests(key, f):
    """A test result's own sentence, as slots."""
    t = ""
    for g in tag(next((c["text"] for c in (B.EVIDENCE or {}).get("checks", []) if c["id"] == key), ""), "test"):
        if "v" in g: f[f"{key}{len(f)}"] = g; t += f"{{{{{key}{len(f) - 1}}}}}"
        else: t += g["t"]
    return t

def answer(a, s, plan):
    """Returns (text with slots, facts, offers)."""
    q = a.get("about"); P, T = plan["picks"], plan["totals"]; nm = lambda i: B.name(i, s["topics"]); ids = [i for i in a.get("ids") or [] if i in B.BY]
    one = next((r for r in P if ids and r["id"] == ids[0]), None); cap = plan["brief"]["max_posts"]; share = plan["brief"]["max_share"]
    if q == "hello": return "Hello. Ask me why anyone is in or out of this plan, or tell me what you'd change.", {}, []
    if q == "thanks": return "Glad that helps. Ask me anything else, or approve the plan when you're happy with it.", {}, []
    if q == "help": return "I plan which creators to pay and explain why. Ask me why someone is in or out, what happens if they flop, or what other budgets would buy. You can also just tell me what to change, like a smaller budget or one post each.", {}, []
    if q == "yes_no": return "I'm not sure which suggestion you mean, so I've changed nothing. Tap its button, or tell me what to change in a few words.", {}, []
    if q == "platform": return "I use TikTok data only, from public posts up to early {{y}}. Every forecast was learned from those, so I'd be guessing about any other platform.", {"y": F("2025", "data")}, []
    if q == "names": return "I keep creators' names hidden, because these are real public accounts and nobody has agreed to take part. Every number about them is real except the price.", {}, []
    if q == "audience": return "I don't know that. The data shows what creators post and how many people watch, but not who those viewers are or where they live. Ask each creator for their audience breakdown before you book.", {}, []
    if q == "real": return "The posts, views and follower counts are real, from public TikTok accounts. The view forecasts come from our own model, trained on those posts. The prices are simulated. The data stops in early {{y}}, so I plan as if today were {{d}}.", dict(y=F("2025", "data"), d=F("13 January 2025", "data")), []
    if q == "record":
        if not ids: return None
        c = B.BY[ids[0]]; t = B.main_topic(c, s["topics"]); f = dict(fo=F(num(c["followers"]), "data"), u=F(num(c["usual"]), "data"), h=F(c["history_posts"], "data"), fi=F(pct(c["topics"].get(t, 0)), "data"), pr=F(inr(c["price"]), "price"))
        return f"{nm(ids[0])} has {{{{fo}}}} followers and usually gets about {{{{u}}}} views a post, judging from {{{{h}}}} recent posts. About {{{{fi}}}} of those are about {B.low(B.TOPIC.get(t, 'your topic'))}. I price them at {{{{pr}}}} a post, which is simulated.", f, [offer("Why are they in or out?", type="why", who=ids[0])]
    if not P: return "There's nobody in the plan yet, so there's nothing to explain. Try a wider topic or a bigger budget.", {}, []
    big = max(P, key=lambda r: r["amount"]); f = dict(v=F(num(T["expected_views"]), "model"), lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model"), n=F(B.count(len(P), "creator"), "calc"), cap=F(cap, "calc"), share=F(pct(share), "calc"), all=F(B.cpm(T["spent"], T["expected_views"]), "price"))
    from core import cmo
    def proof(f):
        """The published plan test, but only for the way of planning it measured."""
        if cmo.usual(s): return tests("plan", f)
        t, g = cmo.tested(cmo.strategy(s)); f.update(g); return t or "My published tests used the plan without the rule that creators must pay back."
    def spread():
        """The offer that answers most worries about leaning on a few people."""
        if s.get("spread"): return " The money is already spread as wide as I'd take it.", {}, []
        new, g, tail = what_if(s, plan, spread=True)
        return (f" If I spread it wider, the plan has {{{{wn}}}} and I'd expect {tail}.", g, [offer("Spread it wider", type="spread", on=True)]) if moved(plan, new) else (" Spreading it wider wouldn't change this plan.", {}, [])

    if q == "views_target":
        want = a.get("n")
        if not want: return answer({"about": "more_views"}, s, plan)
        f["want"] = F(num(want), "you")
        if T["expected_views"] >= want: return "This plan already expects {{v}} views, more than the {{want}} you want. It could still land anywhere from {{lo}} to {{hi}}, so I wouldn't promise it.", f, []
        lo, hi, best = s["budget"], B.MAX_BUDGET, None
        if B.plan_of({**s, "budget": hi})["totals"]["expected_views"] >= want:
            for _ in range(12):   # the smallest budget that gets there, to the nearest ₹10,000 or so
                mid = (lo + hi) / 2
                if B.plan_of({**s, "budget": mid})["totals"]["expected_views"] >= want: hi = mid
                else: lo = mid
            step = 50_000 if hi >= 1_000_000 else 10_000; best = next((b for k in range(6) if (b := min(B.MAX_BUDGET, math.ceil(hi / step + k) * step)) and B.plan_of({**s, "budget": b})["totals"]["expected_views"] >= want), None)
        if not best:
            top = B.plan_of({**s, "budget": B.MAX_BUDGET})["totals"]; f.update(tv=F(num(top["expected_views"]), "model"))
            return "I can't plan {{want}} views for this brief. Even with no shortage of money, the creators who fit and are worth their price add up to about {{tv}}. This plan expects {{v}}. Wider topics are the way to go higher.", f, []
        f.update(nb=F(inr(best), "calc"), xv=F(num(B.plan_of({**s, "budget": best})["totals"]["expected_views"]), "model"))
        return "To expect {{want}} views I'd need about {{nb}}, against {{v}} views on your budget today. That's an expectation at simulated prices, not a promise. I haven't changed your budget.", f, [offer(f"Use {inr(best)}", type="budget", money=best)]
    if q == "vs_ai": return "A general AI can write you a plan, but it has no record of how these creators' posts did, so its numbers would be guesses. " + tests("language_model", f) + " I also check every limit by calculation, so the money always adds up.", f, []
    if q == "staged":
        first = sum(r["price_per_post"] for r in P); later = T["spent"] - first + T["held"]; f.update(fi=F(inr(first), "price"), la=F(inr(later), "price"), day=F(P[0]["checkpoint"]["day"], "calc"))
        return "Yes, and I'd do it that way. Book one post with each creator first, which costs {{fi}}." + (" The other {{la}} waits until day {{day}}, and only goes to those who reach their mark." if later else " This plan has no second posts, so that's all of it.") + " Whether someone takes part of a fee in advance is between you and them. Your budget stays the same.", f, []
    if q == "trial_fails":
        pil = [r for r in P if r["decision"] == "pilot"]; r = one if one in pil else pil[0] if pil else None
        if not r: return "Nobody in this plan is on trial. The same rule still holds for everyone: if a first post misses its mark by day {{day}}, don't book the next.", {"day": F(P[0]["checkpoint"]["day"], "calc")}, []
        f.update(h=F(inr(r["held"]), "price"), pr=F(inr(r["price_per_post"]), "price"), mk=F(num(r["per_post"]["low"]), "model"), day=F(r["checkpoint"]["day"], "calc"))
        return f"You'd stop with {nm(r['id'])} there. The trial has failed if the post is below {{{{mk}}}} views by day {{{{day}}}}. You'd have spent {{{{pr}}}}" + (", and the {{h}} on hold would go to the next creator in line instead." if r["held"] else " and nothing more."), f, [offer("Drop them now", type="exclude", ids=[r["id"]])]
    if q == "totals":
        f.update(ps=F(sum(r["posts"] for r in P), "calc"), sp=F(inr(T["spent"]), "price"), h=F(inr(T["held"]), "price"))
        return "{{n}} and {{ps}} posts, for {{sp}}." + (" Another {{h}} is on hold for a trial creator." if T["held"] else "") + " I expect about {{v}} views in all, and most likely somewhere between {{lo}} and {{hi}}.", f, []
    if q == "expected": return "Expected views are my best estimate for the whole plan: {{v}}. It's an average, and one post taking off can lift it a lot. The range is {{lo}} to {{hi}}. On past plans, about eight in ten real totals landed in a range like it. A trial means I'd pay for one post first, because something in that creator's numbers needs checking.", f, []
    if q == "good_plan": return "It's the best plan I can find for your budget and limits, but not a sure thing. I expect {{v}} views, and it could be anywhere from {{lo}} to {{hi}}. " + proof(f) + " The main doubts are the prices, which are simulated, and the fact that my data has no posts marked as ads.", f, [offer("What could go wrong?", type="risks")]
    if q == "vs_famous":
        m = B.most_followed_plan(B.DATA, B.brief_of(s))["totals"]; f.update(mv=F(num(m["expected_views"]), "model"), mn=F(B.count(m["creators"], "creator"), "calc")); d = T["expected_views"] / max(1, m["expected_views"])
        return "With the same budget, the most-followed creators who fit would give you {{mn}} and about {{mv}} expected views. This plan expects {{v}}" + (". " if d > 1 else ", which is no better this time. ") + (proof(f) if cmo.usual(s) else ""), f, []
    if q == "avoided":
        L = B.left_out(s, plan)[:3]; out = []
        for i, x in enumerate(L): f[f"o{i}"] = x["text"]; out.append(x)
        for i, x in enumerate(out):
            f.pop(f"o{i}"); parts = []
            for j, g in enumerate(x["text"]):
                if "v" in g: f[f"o{i}_{j}"] = g; parts.append(f"{{{{o{i}_{j}}}}}")
                else: parts.append(g["t"])
            out[i] = f"{x['name']}: {''.join(parts)}"
        return ("The ones worth knowing about. " + " ".join(out)) if out else "Nobody worth mentioning. Everyone who fits your brief is either in the plan or poorer value.", f, []
    if q == "price_how": return "No real prices are available, so I use a simulated price list that goes up with followers. It runs from {{p0}} a post for small accounts to {{p1}} for the biggest. Get real quotes before you book, because the order of the picks depends on them.", dict(p0=F(inr(B.CHEAPEST), "price"), p1=F(inr(max(c["price"] for c in B.BY.values())), "price")), []
    if q == "without":
        if not one: return answer({"about": "weakest"}, s, plan) if not ids else (f"{nm(ids[0])} isn't in this plan, so there's nothing to remove.", {}, [])
        new, g, tail = what_if(s, plan, exclude=s["exclude"] + [one["id"]], include=[i for i in s["include"] if i != one["id"]]); f.update(g, am=F(inr(one["amount"]), "price"), c=F(B.cpm(one["amount"], one["expected_views"]), "price")); worse = new["totals"]["expected_views"] < .99 * T["expected_views"]
        return ("I'd keep them. " if worse else "You could, and you'd lose very little. ") + f"{nm(one['id'])} gets {{{{am}}}} at {{{{c}}}} per thousand views, against {{{{all}}}} across the plan. Without them I'd share that money out again and expect {tail}.", f, [offer("Drop them", type="exclude", ids=[one["id"]])]
    if q == "set_count":
        k = a.get("n") or 0; lo = plan["brief"]["min_creators"]
        if k == len(P): return "That's what this plan already has: {{n}}.", f, []
        if k > len(P): return answer({"about": "few_creators"}, s, plan)
        if k < lo: return "I won't go below {{mn}}, because then one flop could sink the campaign.", {"mn": F(B.count(lo, "creator"), "calc")}, []
        keep = sorted(P, key=lambda r: -r["expected_views"])[:k]; drop = [r["id"] for r in P if r not in keep]; new, g, tail = what_if(s, plan, exclude=s["exclude"] + drop); f.update(g, k=F(k, "you"), lv=F(num(sum(r["expected_views"] for r in keep)), "model"), ls=F(inr(sum(r["amount"] for r in keep)), "price"))
        return f"The {{{{k}}}} who bring the most views are {B.join(nm(r['id']) for r in keep)}. On their own they'd cost {{{{ls}}}} for about {{{{lv}}}} of the {{{{v}}}} views. The others are cheap cover in case one of them flops. If you drop them, I'd plan their money again, which gives {{{{wn}}}} and {tail}.", f, [offer(f"Drop the other {len(drop)}", type="exclude", ids=drop)]
    if q == "most_money":
        r = big; f.update(am=F(inr(r["amount"]), "price"), sh=F(pct(r["amount"] / max(1, T["spent"])), "calc"), vs=F(pct(r["expected_views"] / max(1, T["expected_views"])), "calc")); tie = [x for x in P if x["amount"] == r["amount"]]
        return (f"{nm(r['id'])} does, with {{{{am}}}}. That's {{{{sh}}}} of the spend for {{{{vs}}}} of the views." if len(tie) == 1 else f"{B.join(nm(x['id']) for x in tie)} get the same, {{{{am}}}} each.") + " No one can get more than {{share}} of the budget.", f, []
    if q == "posts_each":
        if one and one["posts"] == 1:
            if one["decision"] == "pilot": return answer({"about": "held", "ids": ids}, s, plan)
            f.update(nx=F(pct(2 * one["price_per_post"] / s["budget"]), "calc"))
            return f"{nm(one['id'])} gets one post. " + ("A second would put {{nx}} of your budget on them, over my {{share}} limit." if 2 * one["price_per_post"] / s["budget"] > share else "I expect the rest of the money to bring more views with the others."), f, []
        if one: f.update(k=F(f"{one['posts']} post{s_(one['posts'])}", "calc"), c=F(B.cpm(one["amount"], one["expected_views"]), "price"))
        multi = [r for r in P if r["posts"] > 1]; f["m"] = F(f"{len(multi)} of {len(P)}", "calc")
        if not multi: return "Nobody gets more than one paid post in this plan.", f, []
        t = f"{nm(one['id'])} gets {{{{k}}}} because they're good value, at {{{{c}}}} per thousand views against {{{{all}}}} across the plan. " if one and value(one) < T["spent"] / max(1, T["expected_views"]) else f"{nm(one['id'])} gets {{{{k}}}}, at {{{{c}}}} per thousand views against {{{{all}}}} across the plan. They bring a lot of views in one go, even if each one costs more. " if one else "Because I expect a second post from a strong creator to bring more views for the money than a first post from a weaker one. {{m}} creators get more than one, and nobody gets more than {{cap}}. "
        t += "You don't pay for them all at once: if the first post misses its mark by day {{day}}, you stop there."; f["day"] = F(multi[0]["checkpoint"]["day"], "calc"); off = []
        new, g, tail = what_if(s, plan, max_posts=1); f.update(g); left = new["totals"]["unspent"]
        t += f" With one post each, I'd back {{{{wn}}}} and expect {tail}" + (", with {{left}} left unspent." if left > .05 * s["budget"] else "."); f["left"] = F(inr(left), "calc"); off.append(offer("One post each", type="max_posts", n=1))
        if max(r["posts"] for r in P) > 2: off.append(offer("Two at most", type="max_posts", n=2))
        return t, f, off
    if q == "few_creators":
        top = sorted(P, key=lambda r: -r["amount"])[:3]; f.update(tp=F(pct(sum(r["amount"] for r in top) / max(1, T["spent"])), "calc"), tv=F(pct(sum(r["expected_views"] for r in top) / max(1, T["expected_views"])), "calc"))
        x, g, off = spread(); f.update(g)
        return "{{n}} is where the money works hardest. " + (f"{B.join(nm(r['id']) for r in top)} take {{{{tp}}}} of the spend and bring {{{{tv}}}} of the views, so there isn't much left for others. " if len(P) > 3 else "Few others who fit your brief give enough views for their price. ") + x.strip(), f, off
    if q == "many_creators":
        small = sorted(P, key=lambda r: r["amount"])[:max(1, len(P) // 2)]; am, vw = sum(r["amount"] for r in small), sum(r["expected_views"] for r in small); f.update(k=F(len(small), "calc"), am=F(inr(am), "price"), ap=F(pct(am / max(1, T["spent"])), "calc"), vp=F(pct(vw / max(1, T["expected_views"])), "calc"))
        new, g, tail = what_if(s, plan, exclude=s["exclude"] + [r["id"] for r in small]); f.update(g)
        return f"Because any single post can flop, and small creators are cheap insurance. The {{{{k}}}} smallest cost {{{{am}}}} together. That's {{{{ap}}}} of the spend for {{{{vp}}}} of the views. Without them I'd expect {tail}.", f, [offer(f"Drop the {len(small)} smallest", type="exclude", ids=[r["id"] for r in small])]
    if q == "money_on_one":
        r = one or big; rest = [x for x in P if x["amount"] == r["amount"]]; f.update(am=F(inr(r["amount"]), "price"), sh=F(pct(r["amount"] / s["budget"]), "calc"), vs=F(pct(r["expected_views"] / max(1, T["expected_views"])), "calc"), k=F(f"{r['posts']} post{s_(r['posts'])}", "calc"), pr=F(inr(r["price_per_post"]), "price"), c=F(B.cpm(r["amount"], r["expected_views"]), "price"))
        t = f"{nm(r['id'])} gets {{{{am}}}}, which is {{{{sh}}}} of your budget, for {{{{k}}}} at {{{{pr}}}}. " + ("In return I expect {{vs}} of all the views. " if r["expected_views"] / max(1, T["expected_views"]) >= r["amount"] / max(1, T["spent"]) else "They bring {{vs}} of the views, which is less than their share of the money. ") + "Without them I'd expect {{wo}} in all. " + "My limit for any one creator is {{share}}."
        f["wo"] = F(num(B.plan_of({**s, "exclude": s["exclude"] + [r["id"]], "include": [i for i in s["include"] if i != r["id"]]})["totals"]["expected_views"]), "model")
        x, g, off = spread(); f.update(g); return t + x, f, off + ([offer("Drop them", type="exclude", ids=[r["id"]])] if one else [])
    if q == "expensive":
        r = one; c = B.BY[ids[0]] if ids else None
        if not c: r = max(P, key=lambda r: r["price_per_post"]); c = B.BY[r["id"]]
        cost = c["price"] / max(1, c["pred"]["avg"]); avg = T["spent"] / max(1, T["expected_views"]); f.update(pr=F(inr(c["price"]), "price"), fo=F(num(c["followers"]), "data"), c=F(inr(cost * 1000), "price"), pv=F(num(c["pred"]["avg"]), "model"))
        t = f"{nm(c['id'])} costs {{{{pr}}}} a post because my simulated prices go up with followers, and they have {{{{fo}}}}. What matters is the views: about {{{{pv}}}} a post, or {{{{c}}}} per thousand against {{{{all}}}} across the plan. " + ("So they're expensive to book but cheap for what you get." if cost < .97 * avg else "So you do pay more per view here than on average." if cost > 1.03 * avg else "So they cost about the same per view as the rest.")
        below = sorted({x["price_per_post"] for x in P if x["price_per_post"] < c["price"]})
        if r and below: new, g, tail = what_if(s, plan, max_price=below[-1], include=[i for i in s["include"] if B.BY[i]["price"] <= below[-1]]); f.update(g, mp=F(inr(below[-1]), "price")); t += f" If nobody could cost more than {{{{mp}}}} a post, I'd expect {tail}."; return t, f, [offer(f"Cap posts at {inr(below[-1])}", type="max_price", money=below[-1])]
        return t, f, []
    if q == "more_for":
        r = one or big
        if ids and not one: return f"{nm(ids[0])} isn't in this plan. I can show what adding them would change.", f, [offer("Show me", type="why_not", who=ids[0])]
        f.update(k=F(f"{r['posts']} post{s_(r['posts'])}", "calc"), am=F(inr(r["amount"]), "price"), nx=F(pct((r["amount"] + r["price_per_post"]) / s["budget"]), "calc"))
        t = f"{nm(r['id'])} already has {{{{k}}}} for {{{{am}}}}. "
        if r["decision"] == "pilot": return t + "I won't add more until their trial post reports, because their numbers need checking.", f, []
        if r["posts"] >= cap: return t + "That's the most I give anyone, because a repeat post rests on the same forecast. If the forecast is wrong, every post misses.", f, []
        return t + ("One more would put {{nx}} of your budget on one person, and my limit is {{share}}." if (r["amount"] + r["price_per_post"]) / s["budget"] > share else "The rest of the money buys more views with other creators."), f, []
    if q == "flop":
        r = one or max(P, key=lambda r: r["expected_views"]); later = sum(x["amount"] - x["price_per_post"] for x in P) + T["held"]; f.update(rv=F(num(r["expected_views"]), "model"), rp=F(pct(r["expected_views"] / max(1, T["expected_views"])), "model"), re=F(num(T["expected_views"] - r["expected_views"]), "model"), sv=F(inr(later), "calc"), sp=F(pct(later / s["budget"]), "calc"), day=F(r["checkpoint"]["day"], "calc"), mk=F(num(r["per_post"]["low"]), "model"))
        t = f"If {nm(r['id'])} brings nothing, you lose about {{{{rv}}}} views and the rest should still bring {{{{re}}}}. You'd know by day {{{{day}}}}: below {{{{mk}}}} views on the first post, stop there." if one else f"You won't lose it all at once. Book one post with each creator first, and if it misses its mark by day {{{{day}}}}, don't book the next. That keeps {{{{sv}}}} of your budget, {{{{sp}}}}, uncommitted until you've seen results. If most of them land low, I'd expect about {{{{lo}}}} views in total. The biggest single risk is {nm(r['id'])}, with {{{{rp}}}} of the views."
        x, g, off = spread(); f.update(g); return t + x, f, off + ([offer("Drop them", type="exclude", ids=[r["id"]])] if one else [])
    if q == "unspent":
        left = T["unspent"]; f.update(left=F(inr(left), "calc"), ch=F(inr(B.CHEAPEST), "price"), held=F(inr(T["held"]), "price")); hold = " Another {{held}} is on hold, and I'd release it only if the trial post does well." if T["held"] else ""
        if not left: return "Nothing is left over." + hold, f, []
        if left < B.CHEAPEST: return "{{left}} is left because it's too little to buy a post. The cheapest costs {{ch}}." + hold, f, []
        return "I'd keep {{left}} back. Everyone else who fits either costs more than that, breaks a limit, or brings too few views for the price, so spending it would only make the plan look fuller." + hold + " A wider topic is the best way to put it to work.", f, []
    if q == "big_names":
        b = B.biggest_left_out(s, plan); top = max(P, key=lambda r: r["followers"]); f.update(tf=F(num(top["followers"]), "data")); t = f"Because I pay for views, not fame. The biggest account in this plan is {nm(top['id'])}, with {{{{tf}}}} followers. "; off = []
        if b:
            f.update(bf=F(num(b["followers"]), "data"), bp=F(inr(b["price"]), "price"), bc=F(B.cpm(b["price"], b["pred"]["avg"]), "price")); worse = b["price"] / max(1, b["pred"]["avg"]) > T["spent"] / max(1, T["expected_views"])
            t += f"The biggest I left out is {nm(b['id'])}, with {{{{bf}}}}. They cost {{{{bp}}}} a post, which works out at {{{{bc}}}} per thousand views against {{{{all}}}} for this plan. " + ("" if worse else "They're fair value, but one post takes a large share of your budget. "); off = [offer(f"Show what adding {nm(b['id'])} changes", type="why_not", who=b["id"])]
        return t + (proof(f) if cmo.usual(s) else ""), f, off
    if q == "how_chosen":
        ok = [c for c in B.BY.values() if B.engine_fit(c, s["topics"]) >= plan["brief"]["min_fit"]]; f.update(tot=F(B.plainnum(len(B.BY)), "data"), ok=F(B.plainnum(len(ok)), "data"))
        return ("I started with {{tot}} creators and kept the {{ok}} who really post about your topics. Then I forecast each one's next post, divided it by the price, and backed " + {"views": "the best value first.", "steady": "those with the best low forecast first, because your goal is steady views.", "fit": "those closest to your topics first, because of your goal.", "efficient": "the best value first, leaving out anyone who costs more than twice the average per view."}[cmo.strategy(s)] + (" I also dropped anyone who wouldn't pay back on your own figures." if s.get("payback") else "") + " Anyone with odd numbers gets a single trial post, and nobody gets more than {{cap}} posts or {{share}} of the budget. Followers don't count towards the ranking."), f, [offer(f"Show {n}", type="evidence", agent=i) for i, n in (("intel", "Influencer Intel"), ("auditor", "Campaign Auditor"))]
    if q == "best":
        r = min([x for x in P if x["decision"] != "pilot"] or P, key=value); pil = [x for x in P if x["decision"] == "pilot" and value(x) < value(r)]; f.update(c=F(B.cpm(r["amount"], r["expected_views"]), "price"), rv=F(num(r["expected_views"]), "model"), am=F(inr(r["amount"]), "price"))
        bv = max(P, key=lambda x: x["expected_views"]); f.update(bv=F(num(bv["expected_views"]), "model"))
        return f"{nm(r['id'])} is the best value: about {{{{rv}}}} views for {{{{am}}}}, or {{{{c}}}} per thousand." + (f" {nm(bv['id'])} brings the most views, about {{{{bv}}}}." if bv is not r else " They also bring the most views.") + (f" {nm(pil[0]['id'])} looks even cheaper, but their numbers need checking, so they only get a trial." if pil else ""), f, []
    if q == "weakest":
        r = max(P, key=value); new, g, tail = what_if(s, plan, exclude=s["exclude"] + [r["id"]], include=[i for i in s["include"] if i != r["id"]]); f.update(g, c=F(B.cpm(r["amount"], r["expected_views"]), "price"), am=F(inr(r["amount"]), "price"))
        return f"{nm(r['id'])} is the weakest value, at {{{{c}}}} per thousand views against {{{{all}}}} across the plan. They cost {{{{am}}}} in all. Without them I'd re-plan that money and expect {tail}. " + ("I'd keep them." if new["totals"]["expected_views"] < .99 * T["expected_views"] else "You'd lose very little."), f, [offer("Drop them", type="exclude", ids=[r["id"]])]
    if q in ("low_views", "more_views"):
        b2 = min(B.MAX_BUDGET, round(s["budget"] * 1.2 / 5000) * 5000); opts = [("With {{nb}} to spend", dict(budget=float(b2)), offer(f"Use {inr(b2)}", type="budget", money=b2))]
        if s.get("max_posts"): opts.append(("Without the limit on posts each", dict(max_posts=None), offer("Lift the post limit", type="max_posts", n=None)))
        if s.get("spread"): opts.append(("If I back the strongest creators harder", dict(spread=False), offer("Back the strongest harder", type="spread", on=False)))
        if s.get("max_price"): opts.append(("Without the price cap", dict(max_price=None), offer("Lift the price cap", type="max_price", money=None)))
        f["nb"] = F(inr(b2), "calc"); L = []; off = []
        if cmo.strategy(s) != "views": opts.append(("If you aimed for the most views", dict(goal="awareness"), offer("Aim for most views", type="goal", goal="awareness")))
        for i, (lead, ch, o) in enumerate(opts[-2:] if len(opts) > 2 else opts):
            new, g, tail = what_if(s, plan, **ch)
            if new["totals"]["expected_views"] > 1.01 * T["expected_views"]: f.update({k + str(i): v for k, v in g.items()}); L.append(f"{lead}, I'd expect " + tail.replace("}}", f"{i}}}}}") + "."); off.append(o)
        t = "I'm being careful. Past plans built on raw forecasts came in lower than hoped, so I cut every estimate before showing you {{v}}. It could still reach {{hi}} if a post takes off. " if q == "low_views" else ("This is already the most views I can find for the money within your limits. " if cmo.usual(s) else f"Your goal is {B.low(cmo.label(cmo.goal_of(s)[0]))}, so this plan gives up some views for it. ")
        return t + (" ".join(L) if L else "More money or wider topics are the ways to raise it."), f, off
    if q in ("range", "guarantee"):
        return ("No, I can't promise a number. " if q == "guarantee" else "Because one post can take off or go nowhere, and nobody can say which beforehand. ") + "I expect {{v}} views, with a range of {{lo}} to {{hi}}. On past plans, about eight in ten real totals landed in a range like that, but this one could still fall outside. " + (tests("plan_range", f) if q == "guarantee" else "It's wide because past results really were that spread out.") + (" Plan around the low end, and treat anything above it as a bonus." if q == "guarantee" else ""), f, []
    if q == "held":
        pil = [r for r in P if r["decision"] == "pilot"]; r = one if one in pil else pil[0] if pil else None
        if one and one not in pil: return f"{nm(one['id'])} isn't on trial. Their numbers look normal, so I'd book their first post as planned.", f, []
        if not r:
            w = max(P, key=lambda r: (r["per_post"]["high"] + 1) / (r["per_post"]["low"] + 1)); f.update(wl=F(num(w["per_post"]["low"]), "model"), wh=F(num(w["per_post"]["high"]), "model"))
            return f"Nothing is on hold, because nobody here has numbers that need checking. The one I'm least sure about is {nm(w['id'])}: one post could get {{{{wl}}}} views or {{{{wh}}}}, the widest gap in the plan.", f, []
        f.update(h=F(inr(r["held"]), "price"), mk=F(num(r["per_post"]["low"]), "model"), day=F(r["checkpoint"]["day"], "calc")); t = ""
        for i, g in enumerate(tag(r["audit"]["flags"][0]["text"], "data")):
            if "v" in g: f[f"a{i}"] = g; t += f"{{{{a{i}}}}}"
            else: t += g["t"]
        return f"{nm(r['id'])} looks strong, but something in their numbers needs checking. {t} So I'd pay for one post now" + (" and hold {{h}}" if r["held"] else "") + ". If it gets at least {{mk}} views by day {{day}}, " + ("release the rest." if r["held"] else "book them again.") + " It may have a good explanation.", f, [offer("Drop them", type="exclude", ids=[r["id"]])]
    if q == "what_to_post":
        L = [one] if one else sorted(P, key=lambda r: -r["amount"])[:3]; bits = []
        for r in L: tg = B.asked_tags(r); bits.append(f"{nm(r['id'])} should post about {B.low(B.TOPIC.get(r.get('post_topic'), 'your topic'))}" + (f" with {B.join('#' + x['tag'] for x in tg)}" if tg else ""))
        return ". ".join(bits) + ". " + ("" if one else "Every creator's line in the plan shows theirs. ") + "I can suggest topics and hashtags, but the script is yours and theirs to write.", f, []
    if q == "when":
        f["day"] = F(P[0]["checkpoint"]["day"], "calc"); return "Count views {{day}} days after each post goes up. That's when you decide whether to book the next one. I don't have evidence for a best day or hour to post, so let each creator keep to their usual time.", f, []
    if q == "topics_why":
        tp = s["topics"]; main = [t for t, w in tp.items() if w >= max(tp.values())]; rest = [t for t in tp if t not in main]
        if not rest: return f"Everyone here was picked for posting about {B.join(B.low(B.TOPIC[t]) for t in main)}. Some of them post about other things too, which is normal.", f, []
        new, g, tail = what_if(s, plan, topics={t: tp[t] for t in main}); f.update(g); m = B.join(B.low(B.TOPIC[t]) for t in main)
        return f"You told me who it's for, so I also looked where those people spend time: {B.join(B.low(B.TOPIC[t]) for t in rest)}. If I kept to creators who post about {m}, I'd back {{{{wn}}}} and expect {tail}.", f, [offer(f"Only {m}", type="topics", set={t: tp[t] for t in main})]
    if q == "next_step": return "If you're happy, approve the plan. Then get real quotes, since my prices are simulated, and book one post with each creator. Check views on day {{day}} before you book anyone again.", {**f, "day": F(P[0]["checkpoint"]["day"], "calc")}, []
    return None
