"""Sequence diagram: alert -> diagnose -> gate -> plan -> approve. Run: python3 sequence.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

names = ["User\n(web UI)", "FastAPI\nroutes", "Watcher", "Diagnoser\n(RAG)", "LLM\nrouter", "Evidence\ngate", "Planner\n+ tools", "PostgreSQL\n+ audit"]
cols = ["#dbeafe", "#e5e7eb", "#dcfce7", "#dcfce7", "#fef3c7", "#fee2e2", "#dcfce7", "#fef9c3"]
X = [i * 1.7 for i in range(len(names))]
U, A, W, D, L, G, P, DB = range(8)
msgs = [
 (U, A, "1 Planner: 'Run to next alert' (POST /replay/step)", "sync"),
 (A, W, "2 score new 60-min windows", "sync"),
 (W, DB, "3 save scores; 2 unusual hours open an Alert + evidence", "sync"),
 (A, U, "4 alert shown", "ret"),
 (U, A, "5 Planner: 'Diagnose' (POST /alerts/{id}/diagnose)", "sync"),
 (A, D, "6 diagnose(alert)", "sync"),
 (D, DB, "7 hybrid retrieval: pgvector + BM25 + RRF", "sync"),
 (D, L, "8 prompt: evidence + retrieved passages", "sync"),
 (L, D, "9 JSON: failure mode, findings, checks, actions + citations", "ret"),
 (D, G, "10 check every statement (6 checks)", "sync"),
 (G, D, "11 kept / removed with reasons; verdict", "ret"),
 (D, DB, "12 save Diagnosis; audit event", "sync"),
 (A, U, "13 cited diagnosis and verdict shown", "ret"),
 (U, A, "14 Planner: 'Draft work order' (POST /diagnoses/{id}/plan)", "sync"),
 (A, P, "15 plan(diagnosis)", "sync"),
 (P, L, "16 ask model for next step (at most 5 steps)", "sync"),
 (P, P, "17 run tools: stock, slot, cost; code recomputes cost", "self"),
 (P, DB, "18 save WorkOrder (pending_approval); audit", "sync"),
 (U, A, "19 Supervisor: Approve / Reject + note (POST .../decision)", "sync"),
 (A, DB, "20 role check + drafter is not approver; book slot; audit", "sync"),
 (A, U, "21 status: approved or rejected", "ret"),
]
dy = 0.7
H = len(msgs) * dy + 2.2
fig, ax = plt.subplots(figsize=(9.5, H * 0.62), dpi=170)
ax.set_xlim(-0.9, X[-1] + 0.9); ax.set_ylim(-H + 1.0, 1.3); ax.axis("off")
ax.set_title("Figure 8: Sequence diagram - alert, diagnose, gate, plan, approve", fontsize=12, pad=6)
for n, c, xx in zip(names, cols, X):
    ax.text(xx, 0.7, n, ha="center", va="center", fontsize=8.5, bbox=dict(boxstyle="round,pad=0.3", fc=c, ec="black"))
    ax.plot([xx, xx], [0.2, -H + 1.2], color="#777777", lw=0.9, ls=(0, (4, 3)))
y = -0.25
for a, b, t, kind in msgs:
    xa, xb = X[a], X[b]
    if kind == "self":
        ax.plot([xa, xa + 0.4, xa + 0.4, xa], [y, y, y - 0.3, y - 0.3], color="black", lw=1.1)
        ax.annotate("", xy=(xa, y - 0.3), xytext=(xa + 0.1, y - 0.3), arrowprops=dict(arrowstyle="-|>", color="black"))
        ax.text(xa - 0.1, y - 0.55, t, fontsize=8, ha="right", va="center", bbox=dict(fc="white", ec="none", pad=0.5))
        y -= 0.6
    else:
        ax.annotate("", xy=(xb, y), xytext=(xa, y), arrowprops=dict(arrowstyle="-|>", color="black", lw=1.1, ls="--" if kind == "ret" else "-"))
        ax.text((xa + xb) / 2, y + 0.09, t, fontsize=8, ha="center", va="bottom", bbox=dict(fc="white", ec="none", pad=0.5))
    y -= dy
fig.savefig("sequence.png", bbox_inches="tight", facecolor="white")
