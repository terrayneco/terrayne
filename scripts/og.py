"""Weekly share images for the Class MA tracker (needs matplotlib; skipped quietly if it isn't installed).

assets/og-class-ma.png      1200x630 social preview: the four highest and four lowest boroughs.
assets/class-ma-chart.png   square chart of every borough with 20+ decisions, for posts and press.
"""
import os

BG, FG, MUTE, UP, DOWN = "#060d1a", "#ffffff", "#8c9ab3", "#4c9bff", "#e8a33d"


def _bars(plt, cm, w, h, rows, fs):
    avg = cm["london"]["approval_rate"] * 100
    names = [r["borough"] for r in rows]
    vals = [r["approval_rate"] * 100 for r in rows]
    fig, ax = plt.subplots(figsize=(w / 110, h / 110), dpi=110)
    fig.patch.set_facecolor(BG); ax.set_facecolor(BG)
    ax.axvline(avg, color=MUTE, ls="--", lw=1.2, zorder=1)
    bars = ax.barh(names, vals, color=[UP if v >= avg else DOWN for v in vals], height=0.62, zorder=2)
    for b, v, r in zip(bars, vals, rows):
        y = b.get_y() + b.get_height() / 2
        ax.text(v + 1.2, y, f"{v:.0f}%", va="center", color=FG, fontsize=15 * fs, fontweight="bold", zorder=3,
                bbox=dict(facecolor=BG, edgecolor="none", pad=1.5))
        ax.text(118, y, str(r["decided_24m"]), va="center", ha="right", color=MUTE, fontsize=12.5 * fs)
    ax.text(118, len(rows) - 0.45, "decided", ha="right", va="bottom", color=MUTE, fontsize=11.5 * fs)
    ax.text(avg, len(rows) - 0.45, f"London {avg:.0f}%", color=MUTE, fontsize=12 * fs, va="bottom", ha="center", zorder=3,
            bbox=dict(facecolor=BG, edgecolor="none", pad=1.5))
    ax.set_xlim(0, 119); ax.set_ylim(-0.6, len(rows) + 0.25)
    ax.tick_params(colors=FG, labelsize=14 * fs, length=0); ax.set_xticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    return fig


def classma_images(cm, root="."):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return False
    rows = sorted([r for r in cm.get("boroughs", []) if (r.get("decided_24m") or 0) >= 20 and r.get("approval_rate") is not None],
                  key=lambda r: r["approval_rate"])
    if len(rows) < 8:
        return False
    os.makedirs(os.path.join(root, "assets"), exist_ok=True)
    fig = _bars(plt, cm, 1188, 1188, rows, 1.0)
    fig.text(0.04, 0.955, "Office-to-home (Class MA) approval rate by London borough", color=FG, fontsize=21, fontweight="bold")
    fig.text(0.04, 0.918, "Share of decided applications approved, last 24 months. Boroughs with 20+ decisions.", color=MUTE, fontsize=13.5)
    fig.text(0.04, 0.03, f"Source: GLA Planning London Datahub, analysed by Terrayne ({cm.get('generated', '')}) · terrayne.co/class-ma", color=MUTE, fontsize=12)
    plt.subplots_adjust(left=0.27, right=0.97, top=0.88, bottom=0.08)
    fig.savefig(os.path.join(root, "assets/class-ma-chart.png"), facecolor=BG); plt.close(fig)
    fig = _bars(plt, cm, 1200, 630, rows[:4] + rows[-4:], 0.95)
    fig.text(0.035, 0.9, "Where office-to-home gets approved in London", color=FG, fontsize=22, fontweight="bold")
    fig.text(0.035, 0.835, "Class MA approval rate, last 24 months: the four highest and lowest boroughs", color=MUTE, fontsize=13)
    fig.text(0.035, 0.04, "Every borough, updated weekly: terrayne.co/class-ma", color=UP, fontsize=13, fontweight="bold")
    plt.subplots_adjust(left=0.24, right=0.97, top=0.78, bottom=0.12)
    fig.savefig(os.path.join(root, "assets/og-class-ma.png"), facecolor=BG); plt.close(fig)
    return True
