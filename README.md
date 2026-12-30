# CASCADE — AI-Powered Resilience Intelligence Engine

An end-to-end **supply-chain cascading failure prediction, simulation, and recovery optimization platform** built for **OpenVerse '26 (Round 2)**.

> **Core claim:** Predicting that a component will fail is not enough. CASCADE models how disruptions propagate through a dynamic dependency network, quantifies expected downstream damage & tail risk (`CVaR95`), and selects budget-constrained recovery portfolios that outperform naive risk-ranking and centrality baselines.

---

## Live Architecture

```
Unstructured Incident Text
   │  (deterministic parser active; Adaption Labs adapter ready)
   ▼
51-Node, 5-Tier Dependency Graph  (NetworkX)
   │  12 Suppliers → 6 Factories → 8 Warehouses → 10 DCs → 15 Retail
   │  94 primary weighted edges + 18 standby backup reroute links
   ├──► 4-Layer Directed Message-Passing GNN  (PyTorch CPU · ~0.21–0.27 ms)
   └──► Tier-Vectorized Monte Carlo Simulator (NumPy · Inventory Buffers · Starvation Cliffs · Contagion · CRN)
           ▼
   Budget-Constrained Recovery Optimizer
   (Cost-normalized + absolute marginal-gain greedy + 1-swap local search minimizing Expected Loss + 0.25 × CVaR95)
           ▼
   FastAPI REST API + SQLite Run Store + React / TypeScript / React Flow Dashboard
```

---

## Quickstart (One Command)

```powershell
# Serves BOTH the FastAPI API and the built React dashboard at http://127.0.0.1:8000
.\CASCADE\start.ps1
```

Or run manually:
```powershell
# Backend tests (7/7 passing)
python -m pytest CASCADE/backend/tests -v

# Reproducible benchmark suite (saves JSON, CSV, and GNN checkpoint to CASCADE/artifacts/)
python -u CASCADE/backend/run_benchmarks.py

# Production frontend build
cd CASCADE/frontend
npm install
npm run build
```

---

## Verified Benchmark Results (`400 eval / 160 search trials`, shared CRN seeds)

### Multi-Scenario Comparison (Avoided Loss vs. No Action)
| Scenario | Budget | No Action Loss | Highest Centrality | Highest Individual Risk | CASCADE Optimizer | Δ vs. Risk-Rank |
|---|---:|---:|---:|---:|---:|---:|
| **Supplier S04 Fire** | \$180k | \$3,028,715 | \$1,404,036 (46.4%) | \$1,693,162 (55.9%) | **\$1,795,640 (59.3%)** | **+\$102,477 (+3.38%)** |
| **Dual Shock (S01+S05)** | \$220k | \$1,839,949 | \$479,160 (26.0%) | \$566,269 (30.8%) | **\$655,068 (35.6%)** | **+\$88,799 (+4.83%)** |
| **Factory F02 Failure** | \$160k | \$2,775,460 | \$302,360 (10.9%) | \$1,607,397 (57.9%) | \$1,595,840 (57.5%) | −\$11,557 (−0.42%)* |
| **W03 + D05 Outage** | \$150k | \$3,263,957 | \$397,791 (12.2%) | \$1,749,790 (53.6%) | \$1,749,790 (53.6%) | \$0 (same optimum) |

*\*Honest reporting: on F02, CASCADE optimizes `expected_loss + 0.25 × CVaR95` on the search seed, resulting in a 0.42% mean-loss gap on the held-out evaluation seed.*

### S04 Budget Sweep (Avoided Loss $)
| Budget | Risk-Rank Avoided | Centrality Avoided | CASCADE Avoided | Δ vs. Risk-Rank |
|---:|---:|---:|---:|---:|
| **\$100,000** | \$290,573 | \$1,292,896 | **\$1,546,443** | **+\$1,255,870 (5.3×)** |
| **\$140,000** | \$1,709,152 | \$1,281,442 | **\$1,724,866** | **+\$15,714** |
| **\$180,000** | \$1,707,784 | \$1,374,677 | **\$1,734,175** | **+\$26,392** |
| **\$240,000** | \$1,780,138 | \$1,649,341 | **\$1,810,703** | **+\$30,565** |
| **\$300,000** | \$1,768,979 | \$1,775,143 | **\$1,867,064** | **+\$98,084** |

### Graph ML Risk Predictor (80 Train / 24 Held-Out Episodes)
- **4-Layer Directed GNN**: MAE **0.0579**, RMSE **0.0735**, R² **0.8184** (~0.21 ms/episode)
- **Node-only MLP** (no message passing): MAE **0.0837**, RMSE **0.1238** (**30.8%** higher MAE than GNN)
- **Local Structural Baseline**: MAE **0.2146** (**73.0%** higher MAE than GNN)

---

## Dashboard Views (Use Real Screenshots for Your Round 2 PPT)
1. **Resilience Canvas** — Interactive 51-node React Flow dependency graph with **No Action / CASCADE Optimized / Risk Delta (Δ)** toggle, animated cyan backup reroutes, node badges (`REPAIR`, `PROTECT`, `BUFFER`), and Node Inspector drawer with capacity recovery curve.
2. **Strategy Lab** — Side-by-side 5-strategy CRN table, Daily Expected Loss trajectory, Monte Carlo Loss Distribution histogram, budget/risk-aversion/stress sliders, and interactive What-If portfolio sandbox.
3. **Benchmarks & AI** — Empirical S04 budget sweep curve, 4-scenario matrix, GNN vs. MLP vs. Structural bar chart, and live GNN vs. Monte Carlo parity scatter plot.
4. **History & Arch** — SQLite-persisted run history, one-click JSON export, system pipeline diagram, and Adaption Labs integration hook.
