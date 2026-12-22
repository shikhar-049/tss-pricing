"""AI Pricing & Profitability Simulator - The Souled Store (oversized graphic tee).

Run locally:  streamlit run app.py
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import replace

import pandas as pd
import streamlit as st

from simulator import ai, charts
from simulator.data import COMPETITORS, REGISTER, SOURCES, competitor_median_overall, competitor_medians
from simulator.engine import (BASE, DEFAULTS, MRP0, SCENARIOS, calibration_report, optimum,
                              promo_stress, run_scenarios, simulate, tornado)
from simulator.fmt import cr, indian, rs
from simulator.leakage import ICON, alerts, leakage_cr
from simulator.spec import DEFAULT_STATE, SLIDERS, inputs_from_state
from simulator.whatif import apply_changes, interpret

AUTHOR = "Haji Ali"        # shown in the footer; edit or clear
MAX_AI_CALLS_PER_SESSION = 12

st.set_page_config(page_title="AI Pricing & Profitability Simulator", page_icon="📈", layout="wide",
                   initial_sidebar_state="expanded")
st.markdown("""
<style>
.block-container {padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1400px;}
[data-testid="stMetricValue"] {font-size: 1.55rem;}
h1 {font-size: 1.9rem !important; margin-bottom: 0.1rem;}
.small-note {color: #7a7a7a; font-size: 0.85rem;}
</style>
""", unsafe_allow_html=True)


# --------------------------------------------------------------------------- #
# State, keys, callbacks (callbacks run BEFORE widgets are rebuilt, so they may set slider keys)
# --------------------------------------------------------------------------- #
for _k, _v in DEFAULT_STATE.items():
    st.session_state.setdefault(_k, _v)
st.session_state.setdefault("ai_calls", 0)


def current_state() -> dict:
    return {k: float(st.session_state[k]) for k in DEFAULT_STATE}


def api_key() -> str:
    try:
        k = st.secrets.get("GEMINI_API_KEY", "")
    except Exception:          # no secrets file in local runs
        k = ""
    return k or os.environ.get("GEMINI_API_KEY", "") or st.session_state.get("user_key", "")


def generator():
    """Gemini generator, or None if there is no key or the per-session budget is used up."""
    key = api_key()
    if not key or st.session_state["ai_calls"] >= MAX_AI_CALLS_PER_SESSION:
        return None
    st.session_state["ai_calls"] += 1
    return ai.make_generator(key)


def cb_reset():
    for k, v in DEFAULT_STATE.items():
        st.session_state[k] = v
    st.session_state.pop("whatif_msg", None)


def cb_scenario(name: str):
    sc = SCENARIOS[name]
    st.session_state["mrp_change_pct"] = sc["mrp_change"] * 100
    st.session_state["discount_pct"] = sc["discount"] * 100


def cb_optimum():
    p, d, _ = optimum(inputs_from_state(current_state()))
    st.session_state["mrp_change_pct"] = round(p * 100, 1)
    st.session_state["discount_pct"] = round(d * 100, 1)


def cb_whatif():
    text = st.session_state.get("whatif_text", "").strip()
    if not text:
        return
    changes, used = interpret(text, generator())
    if not changes:
        st.session_state["whatif_msg"] = ("warn", text, used, [])
        return
    new, notes = apply_changes(current_state(), changes)
    for k, v in new.items():
        st.session_state[k] = v
    st.session_state["whatif_msg"] = ("ok", text, used, notes)


# --------------------------------------------------------------------------- #
# Sidebar: scenario presets + sliders
# --------------------------------------------------------------------------- #
with st.sidebar:
    st.header("Controls")
    st.caption("Preset scenarios")
    c1, c2, c3 = st.columns(3)
    c1.button("Base", on_click=cb_scenario, args=("Base case",), width="stretch")
    c2.button("Volume", on_click=cb_scenario, args=("Volume push",), width="stretch",
              help="Volume push: 25% blended discount, list price unchanged.")
    c3.button("Premium", on_click=cb_scenario, args=("Premium positioning",), width="stretch",
              help="Premium positioning: list price +15%, 5% discount.")
    st.button("Jump to model optimum", on_click=cb_optimum, width="stretch", type="primary",
              help="Set list price and discount to the profit-maximising point for the current assumptions.")
    st.button("Reset everything to calibrated base", on_click=cb_reset, width="stretch")

    GROUPS = [("price", "Pricing & demand", True), ("cost", "Cost structure", True),
              ("channel", "Channel & returns", False), ("growth", "Marketing", False),
              ("advanced", "Advanced assumptions", False)]
    for gkey, gname, opened in GROUPS:
        with st.expander(gname, expanded=opened):
            for s in [x for x in SLIDERS if x.group == gkey]:
                st.slider(s.label, min_value=s.lo, max_value=s.hi, step=s.step, format=s.fmt, key=s.key,
                          help=s.help or None)

    with st.expander("Gemini API key (optional)"):
        st.text_input("API key", type="password", key="user_key",
                      help="Used only in this browser session. Without a key, the app uses its built-in rule-based verdict and parser.")
        st.caption(f"AI calls this session: {st.session_state['ai_calls']}/{MAX_AI_CALLS_PER_SESSION}")


# --------------------------------------------------------------------------- #
# Simulation for the current state
# --------------------------------------------------------------------------- #
inputs = inputs_from_state(current_state())
r = simulate(inputs)
base = simulate(DEFAULTS)
opt = optimum(inputs)
al = alerts(inputs, r, base)


def delta(x: float, suffix: str = "%", decimals: int = 1):
    return None if abs(x) < 0.05 else f"{x:+.{decimals}f}{suffix}"


def pchg(a: float, b: float) -> float:
    return (a / b - 1) * 100 if b else 0.0


# --------------------------------------------------------------------------- #
# Header + what-if bar
# --------------------------------------------------------------------------- #
st.title("AI Pricing & Profitability Simulator")
st.markdown("**The Souled Store** · oversized graphic tee · online D2C · annualised, modelled. "
            "Calibrated to FY25 reported ratios; every assumption is labelled in the *Method & sources* tab.")

with st.form("whatif", border=False):
    fc1, fc2 = st.columns([7, 1])
    fc1.text_input("What-if", key="whatif_text", label_visibility="collapsed",
                   placeholder="Ask a what-if: \"What happens if COGS rises 12% and I run a 15% festive sale?\"")
    fc2.form_submit_button("Apply", type="primary", on_click=cb_whatif)
msg = st.session_state.get("whatif_msg")
if msg:
    kind, text, used, notes = msg
    engine_label = "Gemini" if used == "gemini" else "built-in rules"
    if kind == "ok":
        st.success(f"Applied via {engine_label}: " + " · ".join(notes) if notes else f"Applied via {engine_label} (no slider needed to move).")
    else:
        st.warning("I could not find a change I can model in that sentence. Try naming a driver and a number, "
                   "e.g. *COGS up 12%*, *15% sale*, *COD RTO to 35%*, *raise price 10%*.")
st.caption("What-ifs are measured against today's calibrated values, so \"COGS +12%\" always means 12% above the base COGS, "
           "and untouched sliders keep their current positions.")

# --------------------------------------------------------------------------- #
# KPI strip
# --------------------------------------------------------------------------- #
k1, k2, k3, k4 = st.columns(4)
k1.metric("Selling price (incl. GST)", rs(r.selling_price), delta(pchg(r.selling_price, base.selling_price)), border=True,
          help=f"MRP {rs(MRP0 * (1 + inputs.mrp_change))} less {inputs.discount:.1%} discount. GST slab: {r.gst:.0%}.")
k2.metric("Net realised price (ex-GST)", rs(r.net_price, 0), delta(pchg(r.net_price, base.net_price)), border=True,
          help="What the brand keeps per unit sold, before returns, after GST.")
k3.metric("Projected volume", f"{indian(r.gross_orders)} /mo", delta(pchg(r.gross_orders, base.gross_orders)), border=True,
          help=f"Gross orders placed per month. Demand multiplier vs base: {r.demand_factor:.2f}x. "
               f"{indian(r.kept_units)} units are kept after RTO and returns.")
k4.metric("Revenue", cr(r.revenue_cr), delta(pchg(r.revenue_cr, base.revenue_cr)), border=True,
          help="Annualised revenue from units kept, ex-GST.")
k5, k6, k7, k8 = st.columns(4)
k5.metric("Gross margin", f"{r.gm_pct:.1%}", delta((r.gm_pct - base.gm_pct) * 100, " pts"), border=True)
k6.metric("Contribution / order", rs(r.cm_per_order),
          None if abs(r.cm_per_order - base.cm_per_order) < 0.5 else f"{r.cm_per_order - base.cm_per_order:+,.0f}", border=True,
          help="Revenue less every variable cost (COGS, logistics, payment fees, marketing, royalties), per gross order.")
k7.metric("EBITDA", cr(r.ebitda_cr), delta(r.ebitda_cr - base.ebitda_cr, " Cr"), border=True,
          help=f"EBITDA margin {r.ebitda_margin:.1%} (base {base.ebitda_margin:.1%}).")
bev_txt = indian(r.bev_orders) + " /mo" if math.isfinite(r.bev_orders) else "None"
k8.metric("Break-even volume", bev_txt, delta(pchg(r.bev_orders, base.bev_orders)) if math.isfinite(r.bev_orders) else None,
          delta_color="inverse", border=True,
          help="Gross orders per month at which contribution equals fixed costs. Lower is safer.")

tab_over, tab_scen, tab_sens, tab_mkt, tab_method = st.tabs(
    ["Overview", "Scenarios", "Sensitivity", "Market", "Method & sources"])

# ============================================================================ OVERVIEW
with tab_over:
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.plotly_chart(charts.waterfall_fig(r), width="stretch")
        st.plotly_chart(charts.leakage_fig(leakage_cr(r)), width="stretch")
    with right:
        facts = ai.build_facts(inputs, r, base, opt, al)
        fh = hashlib.md5(json.dumps(facts, sort_keys=True, default=str).encode()).hexdigest()
        rec = ai.rule_based_recommendation(facts)
        cached = st.session_state.get("ai_rec")
        stale = False
        if cached:
            if cached["hash"] == fh:
                rec = cached["rec"]
            else:
                stale = True
        with st.container(border=True):
            st.subheader("Executive recommendation")
            st.markdown(f"**{rec['headline']}**")
            for b in rec["bullets"]:
                st.markdown(f"- {b}")
            if rec["source"] == "gemini":
                bad = rec.get("unverified", [])
                if bad:
                    st.warning("Figures not found in the simulation, treat with caution: " + ", ".join(bad))
                else:
                    st.caption("Written by Gemini. Every figure was checked against the simulation output.")
            else:
                st.caption(rec.get("note", "Deterministic verdict computed from the simulation (no LLM call)."))
            if stale:
                st.caption("Your inputs changed since the last Gemini verdict, so the rule-based one is shown.")
            have_key = bool(api_key())
            budget = st.session_state["ai_calls"] < MAX_AI_CALLS_PER_SESSION
            if st.button("Rewrite with Gemini", disabled=not (have_key and budget),
                         help="Needs a Gemini API key (sidebar or app secrets)." if not have_key else None):
                gen = generator()
                if gen is not None:
                    st.session_state["ai_rec"] = {"hash": fh, "rec": ai.recommend(facts, gen)}
                    st.rerun()
        st.subheader("Margin-leakage alerts")
        for a in al:
            with st.container(border=True):
                st.markdown(f"{ICON[a.severity]} **{a.title}**")
                st.caption(a.detail)

# ============================================================================ SCENARIOS
with tab_scen:
    st.markdown("Three commercial plays, run through the same engine with **your current cost and demand assumptions**.")
    res = run_scenarios(inputs)
    cols = st.columns(3)
    for col, (name, rr) in zip(cols, res.items()):
        sc = SCENARIOS[name]
        with col, st.container(border=True):
            st.markdown(f"**{name}**")
            st.caption(f"List price {sc['mrp_change']:+.0%} (MRP {rs(MRP0 * (1 + sc['mrp_change']))}) · discount {sc['discount']:.0%} "
                       f"→ selling {rs(rr.selling_price)}")
            m1, m2 = st.columns(2)
            if name == "Base case":
                m1.metric("EBITDA", cr(rr.ebitda_cr), "reference", delta_color="off", delta_arrow="off")
            else:
                m1.metric("EBITDA", cr(rr.ebitda_cr), delta(rr.ebitda_cr - res["Base case"].ebitda_cr, " Cr") or "same as base")
            m2.metric("EBITDA margin", f"{rr.ebitda_margin:.1%}")
            m3, m4 = st.columns(2)
            m3.metric("Volume", f"{rr.gross_orders / res['Base case'].gross_orders * 100:.0f}", help="Index, base case = 100")
            m4.metric("Contribution / order", rs(rr.cm_per_order))
    g1, g2 = st.columns(2)
    g1.plotly_chart(charts.scenario_fig(res), width="stretch")
    g2.plotly_chart(charts.volume_fig(res), width="stretch")
    table = pd.DataFrame({
        name: {
            "Selling price (incl. GST)": rs(rr.selling_price),
            "Gross orders / month": indian(rr.gross_orders),
            "Return rate": f"{rr.return_rate:.1%}",
            "Revenue (annual)": cr(rr.revenue_cr),
            "Gross margin": f"{rr.gm_pct:.1%}",
            "Contribution margin": f"{rr.cm_pct:.1%}",
            "EBITDA (annual)": cr(rr.ebitda_cr),
            "EBITDA margin": f"{rr.ebitda_margin:.1%}",
            "Break-even orders / month": indian(rr.bev_orders) if math.isfinite(rr.bev_orders) else "None",
        } for name, rr in res.items()})
    st.dataframe(table, width="stretch")
    st.download_button("Download scenario table (CSV)", table.to_csv().encode("utf-8"), "scenarios.csv", "text/csv")

# ============================================================================ SENSITIVITY
with tab_sens:
    op, od, orr = opt
    pinned = orr.selling_price >= inputs.price_ceiling - 15
    st.markdown(
        f"**Profit-maximising point:** list price {op:+.1%} (MRP {rs(MRP0 * (1 + op))}), discount {od:.1%} → selling price "
        f"{rs(orr.selling_price)}, EBITDA **{cr(orr.ebitda_cr)}** a year ({orr.ebitda_margin:.1%} margin), "
        f"**{cr(orr.ebitda_cr - base.ebitda_cr)} above the base case.**"
        + (" The optimum sits at the peer-price ceiling: above it, the model has no market evidence that demand holds." if pinned else ""))
    st.plotly_chart(charts.heatmap_fig(inputs, (op, od), base.ebitda_cr, orr.ebitda_cr), width="stretch")
    st.caption("Colour is centred on the base-case EBITDA and capped at ±₹25 Cr, so blue cells beat today and red cells lose to it "
               "(hover for exact values). Cells to the right of and below the dashed line sell above the highest peer price observed.")
    t1, t2 = st.columns(2, gap="large")
    with t1:
        around = st.segmented_control("Sensitivity around", ["Model optimum", "Your selection"], default="Model optimum",
                                      key="tornado_where", help="Which price point to stress-test.") or "Model optimum"
        t_inputs = replace(inputs, mrp_change=op, discount=od) if around == "Model optimum" else inputs
        rows = tornado(t_inputs)
        st.plotly_chart(charts.tornado_fig(rows, around.lower()), width="stretch")
        top = rows[0]
        st.caption(f"The biggest swing factor is **{top['driver'].lower()}**: ±20% moves annual EBITDA by about "
                   f"{cr(top['span'] / 2)}."
                   + (" Elasticity shows no effect when your selection equals today's price, because demand pivots around that price."
                      if around == "Your selection" and abs(inputs.mrp_change) < 1e-9 and abs(inputs.discount - 0.08) < 1e-9 else ""))
    with t2:
        f1, f2, on_rows, off_rows = charts.elasticity_figs(inputs)
        st.plotly_chart(f1, width="stretch")
        st.plotly_chart(f2, width="stretch")
    zero_disc = all(x["opt_discount"] == 0 for x in on_rows)
    st.markdown(
        "**Elasticity is the one number nobody can observe without a price test**, so the stress test re-solves the optimum "
        "for elasticities from -0.8 to -3.0. "
        + ("In every case the profit-maximising discount is **0%**, even though the best list price moves. "
           "That holds while shoppers react to the net price only; the second table below tests that assumption."
           if zero_disc else
           "The best discount changes with elasticity, so treat the headline optimum with care."))
    st.dataframe(pd.DataFrame([{
        "Elasticity": f"{x['elasticity']:.1f}", "Best list-price change": f"{x['opt_price_change']:+.0%}",
        "Best discount": f"{x['opt_discount']:.0%}", "Best selling price": rs(x["opt_selling_price"]),
        "EBITDA gain vs today": cr(x["uplift_cr"]), "Margin gain": f"{x['uplift_pts'] * 100:+.1f} pts"}
        for x in on_rows]), hide_index=True, width="stretch", height=(len(on_rows) + 1) * 35 + 3)

    p_rows = promo_stress(inputs)
    prices = [x["opt_selling_price"] for x in p_rows]
    st.markdown(
        "**Second unknown: do shoppers react to the discount label, or only to the price they pay?** A promo response of 1.0 means "
        "only the net price matters. Above 1.0, a visible discount sells more than the same cut in list price would. "
        f"The best route then shifts to a higher list price with a deeper discount, but the net selling price barely moves "
        f"(**{rs(min(prices))} to {rs(max(prices))}** across these cases). So the robust finding is the net price near the highest peer price, "
        "not the discount label. Which route is better is something only a live test can show. The search is limited to ±20% on list price.")
    st.dataframe(pd.DataFrame([{
        "Promo response": f"{x['promo_multiplier']:.2f}", "Best list-price change": f"{x['opt_price_change']:+.0%}",
        "Best discount": f"{x['opt_discount']:.0%}", "Best selling price": rs(x["opt_selling_price"]),
        "EBITDA gain vs today": cr(x["uplift_cr"]), "Margin gain": f"{x['uplift_pts'] * 100:+.1f} pts"}
        for x in p_rows]), hide_index=True, width="stretch", height=(len(p_rows) + 1) * 35 + 3)

# ============================================================================ MARKET
with tab_mkt:
    st.plotly_chart(charts.competitor_fig(r.selling_price, base.selling_price, inputs.price_ceiling), width="stretch")
    med = competitor_median_overall()
    prem = r.selling_price / med - 1
    st.markdown(f"Your selling price of **{rs(r.selling_price)}** is **{prem:+.0%}** versus the peer median of **{rs(med)}**. "
                "The three value peers list at ₹1,299-1,499 MRP and sell at roughly 40-60% off; The Souled Store sells close to MRP "
                "and relies on licensed IP (Marvel, DC, anime) to hold the premium. Bonkers Corner is the only peer priced in the same band.")
    mk = pd.DataFrame([{
        "Brand": n, "Listings sampled": len(d["prices"]), "Lowest (₹)": min(d["prices"]),
        "Median (₹)": int(competitor_medians()[n]), "Highest (₹)": max(d["prices"]),
        "Typical MRP (₹)": d["typical_mrp"], "Typical discount": f"{1 - competitor_medians()[n] / d['typical_mrp']:.0%}"}
        for n, d in COMPETITORS.items()])
    st.dataframe(mk, hide_index=True, width="stretch")
    with st.expander("Raw listing prices and where they came from"):
        for n, d in COMPETITORS.items():
            st.markdown(f"**{n}** · {d['source']}  \nSelling prices (₹): {', '.join(f'{p:,}' for p in sorted(d['prices']))}")
    st.caption("Snapshot of public retailer listings (Nykaa Fashion, Nykaa Man, BigBasket, NDTV Shopping) taken in December 2026. "
               "Prices move daily; this is a sample of oversized graphic or printed men's tees, not a census.")

# ============================================================================ METHOD
with tab_method:
    st.subheader("How the model works")
    st.markdown("Every slider flows through one chain: **price → demand → order funnel → P&L.**")
    st.latex(r"V = V_0 \cdot \max\!\Big(0,\; 1 + \varepsilon\,\frac{P-P_0}{P_0} + (k-1)\,\varepsilon\,y + (c-1)\,\varepsilon\,\frac{\max(0,\,P-P_{max})}{P_0}\Big)")
    st.markdown("""
- **P** is the GST-inclusive selling price (MRP × (1 − discount)); **P₀** is today's ₹1,195; **ε** is price elasticity.
- With the two advanced multipliers at their neutral values this is exactly *New volume = Base volume × (1 + elasticity × % price change)*.
- **y** is the discount-driven part of the price move and **k** the promo-response multiplier (1 = customers see only net price).
  **c** is the guardrail: beyond the highest peer price, demand is *c* times as price-sensitive, because there is no market evidence above it.
- **Order funnel:** gross orders → less RTO (undelivered, blended COD and prepaid) → delivered → less returns (rate rises with discount depth) → units kept. Only kept units earn revenue.
- **P&L (monthly, then ×12):** revenue = kept × price ÷ (1 + GST); less COGS, write-offs on unsellable returns, forward and reverse logistics, gateway and COD fees, marketing (marginal CAC premium on extra volume), royalties; = contribution; less fixed costs = EBITDA.
- **Break-even** is the gross-order volume at which contribution covers fixed costs.""")
    st.subheader("Calibration: does the base case reproduce reality?")
    cal = []
    for x in calibration_report():
        fmtv = (lambda v: f"{v:.1%}") if x["kind"] == "pct" else (lambda v: f"₹{v:,.1f} Cr")
        cal.append({"Metric": x["metric"], "FY25 reported": fmtv(x["reported"]), "Model base case": fmtv(x["model"]), "Basis": x["note"]})
    st.table(pd.DataFrame(cal).set_index("Metric"))
    st.caption("The model is a single-product, online-only slice of a multi-category, multi-channel company. Company-wide ratios "
               "are applied to this slice, which is the main simplification.")
    st.subheader("Assumption register")
    st.table(pd.DataFrame(REGISTER, columns=["key", "Assumption", "Type", "Value", "Basis"]).drop(columns="key").set_index("Assumption"))
    st.markdown("**Sourced** = taken from a public source. **Calibrated** = back-solved so the base case matches a reported ratio. "
                "**Assumption** = analyst judgement, exposed as a slider so it can be stress-tested.")
    st.subheader("Limitations")
    st.markdown("""
- **Elasticity is assumed, not estimated.** It sits between published estimates for T-shirts and for apparel overall. A real price test would replace it.
- **"No discount" depends on how shoppers respond to discounts.** If they react more to a visible discount than to the same cut in list price, the optimum becomes a higher list price with a deeper discount at about the same net price (see Sensitivity).
- **Unit COGS, CAC and fixed costs are derived from company-wide FY25 ratios**, not from product-level data the company has not published.
- **Two sources disagree on FY25 EBITDA margin** (9.7% reported by Entrackr vs 8.1% on a filings-based aggregator). The model uses 9.7%.
- **The 8% base discount is anchored on one marketplace listing** and the brand's own catalogue; blended realised discounts are not public.
- **Peer prices are a December 2026 snapshot** of listing prices, not sales-weighted averages.
- **Outputs are modelled estimates, not forecasts.** They show direction and relative size, not a guaranteed result.""")
    st.subheader("Sources")
    for sid, (title, url, note) in SOURCES.items():
        st.markdown(f"**{sid}** · [{title}]({url})  \n<span class='small-note'>{note}</span>", unsafe_allow_html=True)

st.divider()
st.caption("Independent analytical project built from public information. Not affiliated with, endorsed by, or using any non-public data "
           "from The Souled Store." + (f" Built by {AUTHOR}." if AUTHOR else ""))
