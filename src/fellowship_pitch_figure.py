"""Build the single evidence-to-product figure used in the fellowship proposal."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "artifacts/reports/fellowship_evidence_synthesis.json"
RESOLUTION = ROOT / "artifacts/reports/decision_resolution_closure.json"
OUT = ROOT / "artifacts/figures/fellowship_problem_resolution.png"


def load_pitch_data() -> dict:
    evidence = json.loads(EVIDENCE.read_text())
    resolution = json.loads(RESOLUTION.read_text())

    disagreement = [
        {
            "run": row["run"],
            "pct": float(row["pass_at_1"]["task_disagreement_pct"]),
        }
        for row in evidence["aggregation"]
    ]
    mrd = [
        row
        for row in resolution["decision_resolution_curve"]["mrd"]
        if row["discordance"] == 0.1
        and row["budget_frac"] in {0.4, 0.6, 0.8}
    ]
    mrd.sort(key=lambda row: row["budget_frac"])
    five_point = next(
        row
        for row in resolution["decision_resolution_curve"]["rows"]
        if row["discordance"] == 0.1
        and row["budget_frac"] == 0.4
        and row["requested_gap_pp"] == 5.0
    )

    if len(disagreement) != 4 or len(mrd) != 3:
        raise ValueError("unexpected proposal-figure source rows")
    if any(row["mrd_pp"] is None for row in mrd):
        raise ValueError("missing minimum-resolvable-gap value")

    return {
        "disagreement": disagreement,
        "mrd": mrd,
        "five_point_resolution": float(
            five_point["correct_resolution_probability"]
        ),
    }


def render(path: Path = OUT) -> Path:
    data = load_pitch_data()
    path.parent.mkdir(parents=True, exist_ok=True)

    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11.0,
            "axes.labelsize": 9.5,
            "xtick.labelsize": 8.8,
            "ytick.labelsize": 8.8,
        }
    )
    fig, (ax_problem, ax_product) = plt.subplots(
        1, 2, figsize=(11.2, 3.65), gridspec_kw={"width_ratios": [1.05, 0.95]}
    )
    fig.subplots_adjust(left=0.16, right=0.985, top=0.77, bottom=0.29, wspace=0.39)

    labels = [row["run"] for row in data["disagreement"]]
    values = [row["pct"] for row in data["disagreement"]]
    y = list(range(len(labels)))
    bars = ax_problem.barh(y, values, color="#64748B", height=0.58)
    ax_problem.set_yticks(y, labels)
    ax_problem.invert_yaxis()
    ax_problem.set_xlim(0, 21.5)
    ax_problem.set_xlabel("Tasks with a different pass/fail verdict (%)")
    ax_problem.set_title("Observed problem: task verdicts change", loc="left", pad=9)
    ax_problem.grid(axis="x", alpha=0.22)
    ax_problem.spines[["top", "right"]].set_visible(False)
    for bar, value in zip(bars, values, strict=True):
        ax_problem.text(
            value + 0.35,
            bar.get_y() + bar.get_height() / 2,
            f"{value:.1f}%",
            va="center",
            fontsize=9,
            color="#172033",
        )

    budgets = [100 * row["budget_frac"] for row in data["mrd"]]
    gaps = [row["mrd_pp"] for row in data["mrd"]]
    ax_product.plot(
        budgets,
        gaps,
        marker="o",
        markersize=6,
        linewidth=2.3,
        color="#2156A5",
    )
    ax_product.fill_between(budgets, gaps, 0, color="#DBEAFE", alpha=0.55)
    ax_product.set_xlim(35, 85)
    ax_product.set_ylim(0, 9)
    ax_product.set_xticks(budgets)
    ax_product.set_xlabel("Paired tasks audited (%)")
    ax_product.set_ylabel("Minimum gap for 80% resolution (pp)")
    ax_product.set_title("Proposed product: a resolution curve", loc="left", pad=9)
    ax_product.grid(alpha=0.22)
    ax_product.spines[["top", "right"]].set_visible(False)
    for x, value in zip(budgets, gaps, strict=True):
        ax_product.annotate(
            f"{value:.1f}pp",
            (x, value),
            xytext=(0, 8),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            fontweight="bold",
            color="#173F7A",
        )
    ax_product.text(
        0.02,
        0.04,
        f"At 40%, a 5pp gap resolves only {100 * data['five_point_resolution']:.0f}% of the time",
        transform=ax_product.transAxes,
        fontsize=8.4,
        color="#B33A2E",
        bbox={"boxstyle": "round,pad=0.28", "facecolor": "#FFF1EE", "edgecolor": "none"},
    )

    fig.suptitle(
        "From observed task disagreement to a budgeted decision certificate",
        fontsize=15,
        y=0.96,
    )
    fig.text(
        0.01,
        0.045,
        "Note: Left - four complete RuVerBench judge-by-domain populations (4,916 criterion labels); released labels are the fixed reference. "
        "Right - illustrative N=480, q=10%, 1pp margin, not an APEX estimate; pair-specific q is measured before the budget is frozen.",
        fontsize=7.55,
        color="#526077",
        wrap=True,
    )
    fig.savefig(path, dpi=220, facecolor="white", bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    return path


if __name__ == "__main__":
    print(render())
