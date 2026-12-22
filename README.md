# AI Pricing & Profitability Simulator

An interactive model of one question: **how should an Indian D2C apparel brand price and discount a hero product, and what does each choice do to profit?**

The case is the oversized graphic tee at The Souled Store. Every slider flows through one chain, *price → demand → order funnel → P&L*, and the base case is calibrated to the brand's reported FY25 ratios.

**Live app:** `https://<your-app-name>.streamlit.app` (add after deploying, see below)
**Memo:** [`docs/Pricing_Memo.pdf`](docs/Pricing_Memo.pdf) (1 page, SCQA)

> Independent analytical project built from public information. Not affiliated with, endorsed by, or using any non-public data from The Souled Store. All outputs are modelled estimates, not forecasts.

![Overview tab](docs/img/overview.png)

## What it found (modelled, at elasticity -1.5)

| | Selling price | Annual EBITDA | EBITDA margin |
|---|---|---|---|
| Base case (MRP ₹1,299, 8% off) | ₹1,195 | ₹28.7 Cr | 9.7% |
| Volume push (25% off) | ₹974 | -₹22.8 Cr | -7.6% |
| Premium (+15% MRP, 5% off) | ₹1,419 | ₹28.2 Cr | 14.0% |
| **Model optimum (MRP ₹1,299, no discount)** | ₹1,299 | **₹42.3 Cr** | **14.9%** |

- Removing the blended discount lifts modelled EBITDA by **₹13.6 Cr (+48%)** and margin by **5.2 points**, while volume falls about 13% and revenue about 4%.
- **The net price is the robust finding.** Re-solving for every elasticity from -0.8 to -3.0, the best discount is 0% each time (gain ₹3.5 Cr to ₹25.2 Cr). That assumes shoppers react to the net price only. If they react more to a visible discount (promo response 1.25-2.0), the best route becomes a higher MRP with 15-17% off, but the net selling price still lands at ₹1,294-₹1,303 and the gain at ₹11.5-20.6 Cr. Which route wins is something only a live test can show.
- **A volume push destroys value.** At 25% off, contribution per order falls from ₹188 to ₹37 and break-even volume climbs to 7.8 lakh orders a month, above any realistic capacity.
- **Unit COGS is the biggest swing factor:** ±20% moves annual EBITDA by about ₹23 Cr.
- The optimum is pinned at ₹1,299 by a guardrail: no peer in the sample lists above ₹1,300, so the model refuses to extrapolate demand beyond it. Without the guardrail the optimum would be +10.5% MRP and ₹47.6 Cr, which is why the guardrail is shown, not hidden.

## Features

- **Live P&L engine.** 22 sliders (price, discount, elasticity, COGS, shipping, RTO, returns, CAC, royalties, fixed costs...) recompute revenue, gross margin, contribution per order, EBITDA and break-even volume.
- **Elasticity wired into volume**, so price and demand cannot move independently: `V = V0 × (1 + ε × ΔP/P0)`.
- **Three preset scenarios** with side-by-side KPIs.
- **2D sensitivity heatmap** of EBITDA across list-price change (-20% to +20%) and discount (0-30%), with the profit-maximising cell marked.
- **Elasticity and promo-response stress tests, tornado chart and peer benchmark** (Bewakoof, Snitch, WROGN, Bonkers Corner).
- **AI layer, built to be checkable:**
  - *Margin-leakage alerts* are deterministic rules computed in code (negative contribution, break-even above capacity, return and COD-RTO leakage and so on).
  - *Executive recommendation:* a deterministic 3-bullet verdict, optionally rewritten by Gemini from a facts JSON. Every number in the LLM text is checked against the facts, and unmatched figures are flagged.
  - *Natural-language what-if bar* ("COGS rises 12% and I run a 15% festive sale") sets the sliders. A rule-based parser handles it with no API key, and Gemini handles looser phrasing.
  - With no key the whole app still works.
- **Assumption register.** Each input is tagged *Sourced*, *Calibrated* or *Assumption* with its source. See [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).

![Sensitivity tab](docs/img/sensitivity.png)

## Run it locally

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
streamlit run app.py
python -m pytest -q                                 # 76 tests
pip install -r requirements-memo.txt && python scripts/build_memo.py   # rebuild the PDF memo from the model
```

Optional Gemini: get a free key at <https://aistudio.google.com/apikey>, then either paste it in the sidebar, set `GEMINI_API_KEY`, or copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`. Override the model order with `GEMINI_MODELS="model-a,model-b"`.

## Deploy free on Streamlit Community Cloud

1. Push this folder to a public GitHub repo.
2. Go to <https://share.streamlit.io>, choose **Create app**, pick the repo, branch `main`, main file `app.py`.
3. In **Advanced settings > Secrets**, add `GEMINI_API_KEY = "your-key"` (optional).
4. Deploy, then paste the live URL at the top of this README and on your resume.

## How it is verified

- **Calibration tests** assert the base case reproduces FY25 COGS (42.6%), marketing (11.6%), logistics (₹28.1 Cr) and EBITDA (9.7%).
- **Elasticity test** checks the engine against the brief's formula exactly when the advanced multipliers are neutral.
- **Independent hand calculation** of the full P&L, plus a golden snapshot, so a silent change to any cost line fails a test. I confirmed this by deliberately breaking the model: dropping the royalty line, dropping the RTO write-off and flipping the elasticity sign are all caught.
- **App smoke tests** drive the real Streamlit UI (sliders, what-if, presets, extreme inputs) with `streamlit.testing`.
- **GitHub Actions** runs the suite on every push.

## Repo layout

```
app.py                 Streamlit UI (5 tabs)
simulator/engine.py    demand, funnel, P&L, scenarios, heatmap, optimum, stress, tornado
simulator/data.py      sources, FY25 figures, competitor prices, assumption register
simulator/spec.py      slider definitions
simulator/ai.py        facts JSON, verdict, Gemini call, number verification
simulator/leakage.py   rule-based margin-leakage alerts
simulator/whatif.py    natural-language what-if parser
simulator/charts.py    Plotly figures
tests/                 76 tests
docs/                  memo, assumption register, screenshots
```

## Limitations (also shown in the app)

- Elasticity is **assumed**, between published T-shirt (about -1.17) and apparel-wide (-1.93) estimates. A real price test would replace it.
- Unit COGS, CAC and fixed costs are derived from **company-wide** FY25 ratios; product-level figures are not public.
- "No discount" depends on shoppers reacting to net price only (see above).
- Two sources disagree on FY25 EBITDA margin (9.7% vs 8.1%). The model uses 9.7%.
- The 8% base discount rests on one marketplace listing. Peer prices are a December 2026 snapshot of listing prices, not sales-weighted.

## License

MIT, see [LICENSE](LICENSE).
