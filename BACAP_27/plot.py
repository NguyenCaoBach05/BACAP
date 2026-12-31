"""plot.py: vẽ lịch cập bến. Trục ngang là giờ, trục dọc là vị trí trên cầu cảng (m)."""
import matplotlib.pyplot as plt

from data import UNIT_M


def plot_schedule(ins, schedule, title, path=None, show=True):
    fig, ax = plt.subplots(figsize=(10, 5.5))
    colors = plt.get_cmap("Pastel1").colors
    end = max(v["e"] for v in schedule)
    for n, v in enumerate(schedule):
        y0, height = v["b"] * UNIT_M, ins.LOA[v["vessel"]]
        ax.broken_barh([(v["s"], v["e"] - v["s"])], (y0, height),
                       facecolor=colors[n % len(colors)], edgecolor="0.3")
        c = v["cranes"]
        crane = f"QC {c[0]}" if len(c) == 1 else f"QC {c[0]}-{c[-1]}"
        ax.text((v["s"] + v["e"]) / 2, y0 + height / 2, f"{v['vessel']}\n{crane}",
                ha="center", va="center", fontsize=10)
        y_eta = y0 + height * 0.15                        # vẽ thấp hơn để không đè lên tên tàu
        ax.plot(v["a"], y_eta, marker=">", color="0.3", markersize=7)
        if v["a"] < v["s"]:
            ax.plot([v["a"], v["s"]], [y_eta] * 2, ls=":", color="0.3")
    ax.set(xlim=(-0.3, end + 0.5), ylim=(0, ins.L * UNIT_M),
           xlabel="Time (h)", ylabel="Quay position (m)", title=title)
    ax.set_xticks(range(0, end + 1, max(1, end // 20)))
    ax.grid(alpha=0.3)
    ax.plot([], [], marker=">", color="0.3", ls=":", label="Arrival (ETA) and waiting")
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.12), frameon=False)
    fig.tight_layout()
    if path:
        fig.savefig(path, dpi=150)
    if show:
        plt.show()
    plt.close(fig)
