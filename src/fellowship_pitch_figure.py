"""Build the single evidence-to-product figure used in the fellowship proposal."""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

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


def render_validation_design(path: Path | None = None) -> Path:
    """Draw the proposed validation procedure; contains no simulated results."""
    from matplotlib.patches import FancyBboxPatch

    path = path or ROOT / "artifacts/figures/fellowship_audit_validation.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.15, 1.40))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    ax.text(0.012, 0.94, "HOW THE VALIDATION WORKS", fontsize=9.5,
            weight="bold", color="#2156A5", va="top")
    ax.text(0.99, 0.94, "Proposed study; not results", fontsize=8,
            color="#526077", ha="right", va="top")
    panels = [
        (0.01, "1  Full review", "A and B on the same 80 tasks\nThree reviewers per output\nEstablish the expert reference"),
        (0.351, "2  Budgeted review", "Reveal only some expert labels\nRandom or score-guided audits\nKeep other labels hidden"),
        (0.692, "3  Check the decision", "Compare with the full reference\nCorrect, wrong or unresolved?\nHow much review time?"),
    ]
    for x, title, body in panels:
        ax.add_patch(FancyBboxPatch((x, 0.19), 0.298, 0.60,
            boxstyle="round,pad=0.003,rounding_size=0.02",
            facecolor="#F0F5FB", edgecolor="#CCD9E9", linewidth=0.65))
        ax.text(x+0.011, 0.72, title, fontsize=9.6, weight="bold", color="#172033", va="top")
        ax.text(x+0.011, 0.535, body, fontsize=8.2, linespacing=1.2, color="#172033", va="top")
    for x in (0.317, 0.658):
        ax.annotate("", xy=(x+0.028, 0.50), xytext=(x, 0.50),
            arrowprops={"arrowstyle":"->", "color":"#2156A5", "lw":1.4})
    ax.text(0.012, 0.075, "Fresh reviewers on 20 sampled tasks test whether the expert reference changes.",
            fontsize=8.5, color="#526077", va="center")
    fig.savefig(path, dpi=300, facecolor="white", pad_inches=0)
    plt.close(fig)
    return path


def render_reference_design(path: Path | None = None) -> Path:
    """Draw separate fixed-reference and repeat-panel checks for proposal v9."""
    from matplotlib.patches import FancyBboxPatch

    path = path or ROOT / "artifacts/figures/fellowship_audit_reference_v9.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(7.15, 1.10))
    fig.subplots_adjust(left=0, right=1, top=1, bottom=0)
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    ax.text(0.012, 0.95, "TWO VALIDATION QUESTIONS", fontsize=9,
            weight="bold", color="#2156A5", va="top")
    ax.text(0.99, 0.95, "Proposed study; no new human results", fontsize=7.5,
            color="#526077", ha="right", va="top")
    panels = [
        (0.01, "Frozen paired outputs", "Full professional reference\nIndividual ratings + review time"),
        (0.35, "Budgeted audit replay", "Validity against the fixed reference\nCorrect, wrong or unresolved"),
        (0.69, "Independent repeat panels", "How much does the reference shift?\nDo comparisons remain useful?"),
    ]
    for x, title, body in panels:
        ax.add_patch(FancyBboxPatch((x, 0.11), 0.30, 0.65,
            boxstyle="round,pad=0.003,rounding_size=0.018",
            facecolor="#F0F5FB", edgecolor="#CCD9E9", linewidth=0.65))
        ax.text(x+0.010, 0.67, title, fontsize=8.5, weight="bold",
                color="#172033", va="top")
        ax.text(x+0.010, 0.43, body, fontsize=7.6, linespacing=1.3,
                color="#172033", va="top")
    ax.annotate("", xy=(0.34, 0.435), xytext=(0.315, 0.435),
                arrowprops={"arrowstyle": "->", "color": "#2156A5", "lw": 1.2})
    ax.text(0.668, 0.43, "+", fontsize=13, color="#2156A5", ha="center", va="center")
    fig.savefig(path, dpi=300, facecolor="white", pad_inches=0)
    plt.close(fig)
    return path


def load_f27_figure_data() -> dict:
    """Recompute verdict counts and mean range widths from saved observations."""
    predictions = ROOT / "data/processed/public_judge_predictions.csv"
    if not predictions.exists():
        predictions = ROOT / "data/derived/judge_predictions.csv"
    disclosure = ROOT / "artifacts/reports/information_disclosure_replay.json"
    evidence = json.loads(EVIDENCE.read_text())
    replay = json.loads(disclosure.read_text()) if disclosure.exists() else None
    by_run = defaultdict(lambda: defaultdict(list))
    with predictions.open(newline="") as handle:
        records = list(csv.DictReader(handle))
    identities = {(r["run"], r["task_id"], r["criterion_index"]) for r in records}
    if len(identities) != len(records) or len(records) != 4916:
        raise ValueError("Unexpected or duplicate prediction records")
    for row in records:
        if row["gold"] not in {"True", "False"} or row["prediction"] not in {"True", "False"}:
            raise ValueError("Nonbinary criterion judgment")
        by_run[row["run"]][row["task_id"]].append(row)
    disagreement = []
    for canonical in evidence["aggregation"]:
        tasks = by_run[canonical["run"]]
        changed = sum(
            all(r["gold"] == "True" for r in rows)
            != all(r["prediction"] == "True" for r in rows)
            for rows in tasks.values()
        )
        pct = 100 * changed / len(tasks)
        if abs(pct - canonical["pass_at_1"]["task_disagreement_pct"]) > 1e-9:
            raise ValueError("Task disagreement does not match the saved evidence")
        disagreement.append({"run": canonical["run"], "pct": pct,
                             "changed": changed, "tasks": len(tasks)})

    if replay is None:
        # The public application package includes the exact selected F27 releases
        # and witnesses, without depending on unrelated local/JudgmentBench data.
        from src.reproduce_fellowship_figure import summary_records, verify_saved
        package = json.loads((ROOT / "artifacts/reports/fellowship_figure1b.json").read_text())
        verify_saved(package, predictions)
        labels = ("Summary\n(D0)", "+ Category\ncounts (D1)",
                  "50% of tasks\nlinked", "75% of tasks\nlinked", "100% of tasks\nlinked")
        stages = [{"label": label, "width_pp": row["width_mean_pp"]}
                  for label, row in zip(labels, summary_records(package), strict=True)]
        return {"disagreement": disagreement, "stages": stages, "n_orders": 10,
                "n_tasks": package["n_tasks"], "records": len(records)}

    run = next(r for r in replay["ruverbench"] if r["run"] == "DR Gemini 3.1 Pro")
    if len(run["orders"]) != 10:
        raise ValueError("Expected ten prespecified disclosure orders")
    stages = []
    for key, label in (("baseline", "Summary\n(D0)"),
                       ("category_disclosure", "+ Category\ncounts (D1)")):
        row = run[key]
        lo, hi = row["pass_rate_bounds_pp"]
        width = hi - lo
        if abs(width - row["feasible_width_pp"]) > 1e-9:
            raise ValueError("Saved width differs from endpoint subtraction")
        stages.append({"label": label, "width_pp": width})
    for fraction in (0.5, 0.75, 1.0):
        rows = [r for r in run["task_link_rows"] if r["requested_fraction"] == fraction]
        if len(rows) != 10 or len({r["order"] for r in rows}) != 10:
            raise ValueError("Incomplete disclosure-order coverage")
        widths = [r["pass_rate_bounds_pp"][1] - r["pass_rate_bounds_pp"][0] for r in rows]
        width = mean(widths)
        canonical = next(r for r in run["task_link_curve"] if r["requested_fraction"] == fraction)
        if abs(width - canonical["width_mean_pp"]) > 1e-9:
            raise ValueError("Order-level endpoint widths do not reproduce the mean")
        if any(r["new_reference_labels"] != 0 or r["restored_tasks"] != int(fraction * run["n_tasks"])
               for r in rows):
            raise ValueError("Disclosure is not a fixed-label task-fraction replay")
        stages.append({"label": f"{fraction:.0%} of tasks\nlinked", "width_pp": width})
    if any(a["width_pp"] < b["width_pp"] - 1e-9 for a, b in zip(stages, stages[1:])):
        raise ValueError("Selected disclosure stages are not nested")
    if abs(stages[-1]["width_pp"]) > 1e-9:
        raise ValueError("Full links must recover the exact reference pass rate")
    return {"disagreement": disagreement, "stages": stages, "n_orders": 10,
            "n_tasks": run["n_tasks"], "records": len(records)}


def render_f27_evidence() -> tuple[Path, Path]:
    """Export a proposal-ready static figure without replacing historical figures.

    Contract: left, four horizontal bars of task disagreement, zero-based percent;
    right, five discrete disclosure stages, mean feasible width in pp, zero-based.
    Real fixed labels; ten prespecified retrospective orders, no CI or cost claims.
    D0 and category-count disclosure are distinct stages. Fractions count tasks,
    with every within-task reference link restored for each selected task.
    A single blue palette and direct labels remain readable in grayscale.
    Deliver PNG (300 dpi) and vector SVG; visually inspect the PNG after export.
    """
    data = load_f27_figure_data()
    base = ROOT / "artifacts/figures/fellowship_f27_evidence"
    outputs = (base.with_suffix(".png"), base.with_suffix(".svg"))
    blue, ink, gray, grid = "#2156A5", "#172033", "#526077", "#E2E6EC"
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 10,
                         "axes.labelsize": 10, "axes.edgecolor": "#9AA4B1",
                         "xtick.color": gray, "ytick.color": gray,
                         "svg.fonttype": "none"}):
        fig, (left, right) = plt.subplots(1, 2, figsize=(11.8, 4.3),
            gridspec_kw={"width_ratios": [1, 1.16]})
        fig.subplots_adjust(left=0.183, right=0.982, bottom=0.30, top=0.80, wspace=0.43)
        for ax in (left, right):
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_axisbelow(True)
            ax.tick_params(length=3, labelsize=9.2)
        rows = data["disagreement"]
        bars = left.barh(range(4), [r["pct"] for r in rows], height=0.55,
                         facecolor=blue, edgecolor=blue, linewidth=0.8)
        left.set_yticks(range(4), [r["run"] for r in rows])
        left.invert_yaxis()
        left.set_xlim(0, 23.0)
        left.set_xticks([0, 5, 10, 15, 20])
        left.set_xlabel("Tasks with a different pass/fail verdict (%)", labelpad=9)
        left.grid(axis="x", color=grid, linewidth=0.65)
        left.set_title("A  Task verdict disagreement", loc="left", pad=37,
                       fontsize=12.0, fontweight="bold", color=ink)
        left.text(0, 1.095, "4,916 judgments; 494 distinct tasks", transform=left.transAxes,
                  fontsize=9.5, color=gray)
        for bar, row in zip(bars, rows):
            left.text(row["pct"] + 0.45, bar.get_y() + bar.get_height()/2,
                      f"{row['pct']:.1f}%", va="center", fontsize=10.2,
                      color=ink, fontweight="bold")

        stages = data["stages"]
        x = list(range(len(stages)))
        values = [r["width_pp"] for r in stages]
        right.plot(x, values, color=blue, linewidth=1.8, marker="o", markersize=6,
                   clip_on=False)
        right.plot([1], [values[1]], marker="o", markerfacecolor="white",
                   markeredgecolor=blue, markeredgewidth=1.5, markersize=6, zorder=4)
        right.set_xlim(-0.23, 4.23)
        right.set_ylim(0, 14.8)
        right.set_yticks([0, 3, 6, 9, 12])
        right.set_xticks(x, [r["label"] for r in stages])
        right.set_ylabel("Feasible range width (percentage points)", labelpad=9)
        right.set_xlabel("Information disclosed (selected stages)", labelpad=9)
        right.grid(axis="y", color=grid, linewidth=0.65)
        right.set_title("B  Reference-pass-rate range width", loc="left", pad=37,
                        fontsize=12.0, fontweight="bold", color=ink)
        right.text(0, 1.095, "DeepResearch / Gemini; 284 tasks", transform=right.transAxes,
                   fontsize=9.5, color=gray)
        for xi, val in zip(x, values):
            right.annotate(f"{val:.2f}", (xi, val), xytext=(0, 9),
                           textcoords="offset points", ha="center", fontsize=10.4,
                           color=ink, fontweight="bold")
        fig.text(0.018, 0.127,
            "Left: released labels are the reference; DR = DeepResearch (284 tasks), AC = AgenticCoding (210 tasks).",
            fontsize=8.4, color=gray)
        fig.text(0.018, 0.079,
            "Right: mean width across 10 prespecified orders, with real labels fixed. Category counts are added before task links.",
            fontsize=8.4, color=gray)
        fig.text(0.018, 0.031,
            "Identification ranges, not confidence intervals. Link restoration does not measure an expert-review budget.",
            fontsize=8.4, color=gray)
        base.parent.mkdir(parents=True, exist_ok=True)
        for path in outputs:
            fig.savefig(path, dpi=300, facecolor="white", bbox_inches="tight", pad_inches=0.10)
        plt.close(fig)
    return outputs


def render_final_evidence() -> tuple[Path, Path]:
    """Export the compact Figure 1 used in the final one-page Word proposal.

    Static chart contract: at a 7.3 x 1.65 inch placed footprint, compare four
    observed task-disagreement proportions (horizontal bars, zero baseline) and
    five selected disclosure stages (categorical connected points, zero-based
    feasible-width axis).  The reader sees the task denominator on each row.
    D0 and D1 remain separate; percentages after D1 count restored task links.
    The supplied source loader reconstructs A from criterion predictions and B
    from saved endpoint differences across ten orders. No solver is rerun.
    One blue root, open D1 marker, dark text and neutral guides preserve a
    grayscale distinction. No decorative header or in-image prose is used.
    A separate document caption must explain that ranges are not confidence
    intervals and task-link restoration does not measure expert review budgets.
    """
    data = load_f27_figure_data()
    base = ROOT / "artifacts/figures/fellowship_figure1_final"
    outputs = (base.with_suffix(".png"), base.with_suffix(".svg"))
    blue, ink, gray, grid = "#2156A5", "#172033", "#526077", "#E2E6EC"
    labels = {
        "DR Gemini 3.1 Pro": "DR / Gemini 3.1 Pro (284)",
        "DR Qwen-plus": "DR / Qwen-plus (284)",
        "AC Qwen-plus": "AC / Qwen-plus (210)",
        "AC DeepSeek v4-pro": "AC / DeepSeek v4-pro (210)",
    }
    with plt.rc_context({"font.family": "DejaVu Sans", "font.size": 9,
                         "axes.labelsize": 9, "axes.edgecolor": "#9AA4B1",
                         "xtick.color": gray, "ytick.color": ink,
                         "svg.fonttype": "none"}):
        fig = plt.figure(figsize=(7.3, 1.65))
        left = fig.add_axes([0.266, 0.255, 0.211, 0.535])
        right = fig.add_axes([0.589, 0.255, 0.389, 0.535])
        for ax in (left, right):
            ax.spines[["top", "right"]].set_visible(False)
            ax.set_axisbelow(True)
            ax.tick_params(length=2.5, width=0.7, labelsize=8.8, pad=3)
        rows = data["disagreement"]
        bars = left.barh(range(4), [row["pct"] for row in rows], height=0.54,
                         facecolor=blue, edgecolor=blue, linewidth=0.65)
        left.set_yticks(range(4), [labels[row["run"]] for row in rows], fontsize=9.0)
        left.tick_params(axis="y", length=0)
        left.invert_yaxis()
        left.set_xlim(0, 25)
        left.set_xticks([0, 10, 20])
        left.set_xlabel("Task disagreement (%)", labelpad=3)
        left.grid(axis="x", color=grid, linewidth=0.6)
        for bar, row in zip(bars, rows, strict=True):
            left.text(row["pct"] + 0.6, bar.get_y() + bar.get_height()/2,
                      f"{row['pct']:.1f}%", va="center", fontsize=9.2,
                      color=ink)

        values = [row["width_pp"] for row in data["stages"]]
        x = list(range(len(values)))
        right.plot(x, values, color=blue, linewidth=1.4, marker="o",
                   markersize=4.2, clip_on=False)
        right.plot([1], [values[1]], marker="o", markerfacecolor="white",
                   markeredgecolor=blue, markeredgewidth=1.2, markersize=4.6,
                   zorder=4, clip_on=False)
        right.set_xlim(-0.26, 4.27)
        right.set_ylim(0, 15.3)
        right.set_yticks([0, 6, 12])
        right.set_xticks(x, ["D0", "D1", "50%", "75%", "100%"])
        right.set_ylabel("Range width (pp)", labelpad=4)
        right.set_xlabel("Disclosure stage / task links restored", labelpad=3)
        right.grid(axis="y", color=grid, linewidth=0.6)
        for xi, value in zip(x, values, strict=True):
            right.annotate(f"{value:.2f}", (xi, value), xytext=(0, 5),
                           textcoords="offset points", ha="center", fontsize=9.2,
                           color=ink)
        fig.text(0.010, 0.960, "A  Task verdict disagreement", fontsize=10,
                 fontweight="bold", color=ink, va="top")
        fig.text(0.535, 0.960, "B  Reference pass-rate range", fontsize=10,
                 fontweight="bold", color=ink, va="top")
        base.parent.mkdir(parents=True, exist_ok=True)
        # Fixed canvas size makes the typography auditable at its Word footprint.
        for path in outputs:
            fig.savefig(path, dpi=400, facecolor="white", pad_inches=0)
        plt.close(fig)
    return outputs


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--f27", action="store_true", help="Export task-disagreement and F27 evidence panels")
    parser.add_argument("--final", action="store_true", help="Export compact final one-page Figure 1")
    args = parser.parse_args()
    if args.final:
        print("\n".join(str(path) for path in render_final_evidence()))
    elif args.f27:
        print("\n".join(str(path) for path in render_f27_evidence()))
    else:
        print(render())
