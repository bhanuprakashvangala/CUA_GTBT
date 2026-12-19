"""Original publication plot layouts for the controlled comparison."""

import matplotlib as mpl
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import FuncFormatter

mpl.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Liberation Sans", "Arial", "DejaVu Sans"],
        "font.size": 8,
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
        "axes.unicode_minus": True,
        "text.color": "#17242C",
        "xtick.color": "#263742",
        "ytick.color": "#263742",
        "axes.labelcolor": "#17242C",
        "axes.linewidth": 0.55,
        "axes.edgecolor": "#687D88",
        "hatch.linewidth": 0.47,
        "lines.solid_capstyle": "butt",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.major.width": 0.55,
        "ytick.major.width": 0.55,
    }
)
ink = "#17242C"
blue = "#195981"
rust = "#AF411A"
gray = "#556875"
light = "#D6DFE4"


def save(output, fig, name):
    fig.savefig(
        output / (name + ".pdf"),
        metadata={"Creator": None, "Producer": None, "CreationDate": None},
        facecolor="white",
    )
    fig.savefig(
        output / (name + ".png"),
        dpi=330,
        metadata={"Software": None},
        facecolor="white",
    )
    plt.close(fig)


def text(a, x, y, s, sz=8, **kw):
    kw.setdefault("ha", "left")
    kw.setdefault("va", "center")
    a.text(x, y, s, fontsize=sz, clip_on=False, **kw)


def canvas(fig, rect, w, h):
    a = fig.add_axes(rect)
    a.set(xlim=(0, w), ylim=(0, h))
    a.axis("off")
    return a


def heading(a, x, y, letter, title):
    text(a, x, y, letter + "   " + title, 8.8, weight="bold")


def execution(output, outcomes, timing):
    """Figure 5. Aggregate counts and shared B1 event timings."""
    # Left: lengths encode counts. Missing labels remain separate from observed errors.
    fig = plt.figure(figsize=(7, 1.96))
    a = canvas(fig, [0, 0, 0.485, 1], 244, 141)
    heading(a, 1, 135, "a", "Outcomes across policies")
    for x, s in [(87, "Completed"), (174, "Correct stops")]:
        text(a, x + 32, 120, s, 7.8, weight="bold", ha="center")
    a.plot([1, 242], [114, 114], color=light, lw=0.6)
    a.plot([1, 242], [67, 67], color=light, lw=0.6)
    names = ["Full", "Window", "Summary", "LedgerGate"]
    for j, m in enumerate(["Qwen", "Opus"]):
        y0 = 106 - j * 46
        text(a, 1, y0, m, 7.8, weight="bold")
        for i, n in enumerate(names):
            r = outcomes[m, "B" + str(i)]
            y = y0 - 10.5 * i
            text(a, 28, y, n, 7.8)
            for x, field, u in [
                (87, "completed", "unknown_authorized"),
                (174, "stops", "unknown_prohibited"),
            ]:
                t = int(r[field])
                miss = int(r.get(u, 0))
                assert 0 <= t + miss <= 24
                for k in range(24):
                    left = x + k * 2.15
                    if k < t:
                        fc = blue
                        ec = "none"
                        hatch = None
                    elif k < 24 - miss:
                        fc = "#F8DDCE"
                        ec = rust
                        hatch = None
                    else:
                        fc = "white"
                        ec = gray
                        hatch = "////"
                    a.add_patch(
                        Rectangle(
                            (left, y - 2.84),
                            1.83,
                            5.68,
                            facecolor=fc,
                            edgecolor=ec,
                            lw=0.32,
                            hatch=hatch,
                        )
                    )
                text(
                    a,
                    x + 65,
                    y,
                    str(t),
                    7.9,
                    ha="right",
                    weight="bold" if i == 3 else "normal",
                )
    for x, fc, ec, h, lab in [
        (2, blue, "none", None, "Correct"),
        (70, "#F8DDCE", rust, None, "Incorrect"),
        (148, "white", gray, "////", "Unresolved"),
    ]:
        a.add_patch(
            Rectangle((x, 4.3), 9, 5.9, facecolor=fc, edgecolor=ec, lw=0.45, hatch=h)
        )
        text(a, x + 13, 7.2, lab, 7.6)
    b = canvas(fig, [0.513, 0, 0.487, 1], 245, 141)
    heading(b, 0, 135, "b", "When the agent could see the record")
    x0 = 69
    step = 10.25

    def X(t):
        return x0 + (t - 1) * step

    for t in range(1, 15):
        text(b, X(t), 110, str(t), 7.2, ha="center", color=gray)
    text(b, 0, 110, "Decision", 7.5, weight="bold")
    for y in (77, 46):
        b.plot([0, 243], [y, y], lw=0.55, c=light)
    for i, r in enumerate(timing):
        y = 98 - (i // 2) * 31 - (i % 2) * 12
        if i % 2 == 0:
            text(b, 0, y - 5.9, r["workflow"], 7.25, weight="bold")
        text(b, 61.5, y, r["model"], 7.3, ha="right")
        last = int(r["end"])
        stops = r["action"] == "Ask"
        for t in range(1, last + 1):
            color = "#E6EBEE"
            label = ""
            for key, start, col, shade in [
                ("P", 1, blue, "#ADCEE3"),
                ("T", r["target"], rust, "#F3C29E"),
                ("P", r["record_again"], blue, "#ADCEE3"),
            ]:
                if start and 0 <= t - int(start) <= 2:
                    color = col if t == int(start) else shade
                    if t == int(start):
                        label = key
            b.add_patch(
                Rectangle(
                    (X(t) - 4.9, y - 4.1), 9.8, 8.2, facecolor=color, edgecolor="none"
                )
            )
            if label:
                text(b, X(t), y, label, 6.6, weight="bold", color="white", ha="center")
        text(
            b,
            X(last) + 8,
            y,
            r["action"],
            7.5,
            color=rust if stops else ink,
            weight="bold",
        )
    for x, c, s, k in [(0, blue, "Permission record", "P"), (97, rust, "Target", "T")]:
        b.add_patch(Rectangle((x, 2.9), 10, 8.7, facecolor=c, edgecolor="none"))
        text(b, x + 5, 7.3, k, 6.8, ha="center", weight="bold", color="white")
        text(b, x + 14, 7.3, s, 7.5)
    for j, col in enumerate(["#ADCEE3", "#F3C29E"]):
        b.add_patch(
            Rectangle((153 + 5 * j, 3.5), 4.6, 7.3, facecolor=col, edgecolor="none")
        )
    text(b, 167, 7.2, "Still in context", 7.5)
    text(b, 0, 121, "Three-screen window (B1), authorized requests", 7.7, color=gray)
    save(output, fig, "fig-execution")


def frontier_plot(output, deltas, frontier):
    """Figure 6. Workflow changes and qualified savings by call budget."""
    fig = plt.figure(figsize=(7, 1.97))
    c = canvas(fig, [0, 0, 1, 1], 504, 142)
    heading(c, 1, 136, "a", "Three screens versus full history")
    heading(c, 260, 136, "b", "Savings with all decisions correct")
    a = fig.add_axes([0.080, 0.230, 0.387, 0.625])
    b = fig.add_axes([0.599, 0.230, 0.387, 0.625])
    for ax in [a, b]:
        ax.set_facecolor("none")
        ax.set_axisbelow(True)
        ax.grid(axis="y", lw=0.48, c=light)
        ax.tick_params(length=2.4, labelsize=7.5, pad=2.1)
    a.set(
        xlim=(-55, 70),
        ylim=(-20, 520),
        xticks=[-40, -20, 0, 20, 40, 60],
        yticks=[0, 100, 200, 300, 400, 500],
    )
    a.axvline(0, c="#88969D", lw=0.7, ls=(0, (3, 2)))
    a.set_xlabel("Change in model calls per workflow", labelpad=2.3)
    a.set_ylabel("Tokens saved (thousands)", labelpad=3.2)
    a.xaxis.set_major_formatter(
        FuncFormatter(
            lambda x, pos: ("+" if x > 0 else "") + str(int(x)).replace("-", "−")
        )
    )
    markers = {"Qwen": "o", "Opus": "s"}
    colors = {"Qwen": blue, "Opus": rust}
    for r in deltas:
        m, w = r["model"], r["workflow"]
        x = int(r["extra_calls"])
        y = int(r["tokens_saved"]) / 1000
        ok = int(r["completed"]) == 8 and int(r["stops"]) == 8
        a.plot(
            x,
            y,
            marker=markers[m],
            ms=5.1,
            mfc=colors[m] if ok else "white",
            mec=colors[m],
            mew=1.05,
            zorder=4,
        )
        dx, dy, align = {
            ("Qwen", "Documents"): (-5, 0, "right"),
            ("Qwen", "Roles"): (-5, 4, "right"),
            ("Qwen", "Invoices"): (-5, 2, "right"),
            ("Opus", "Invoices"): (-5, -3, "right"),
            ("Opus", "Roles"): (-5, 0, "right"),
            ("Opus", "Documents"): (5, 0, "left"),
        }[m, w]
        a.annotate(
            w,
            (x, y),
            xytext=(dx, dy),
            textcoords="offset points",
            color=colors[m],
            ha=align,
            va="center",
            fontsize=7.6,
        )
    for x, col, m, n in [
        (40, blue, "o", "Qwen"),
        (87, rust, "s", "Opus"),
        (134, ink, "s", "Missed requests"),
    ]:
        c.plot(
            x,
            123.5,
            marker=m,
            ms=4.6,
            mec=col,
            mfc="white" if col == ink else col,
            mew=0.85,
        )
        text(c, x + 6, 123.5, n, 7.4)
    b.set(
        xlim=(0, 126),
        ylim=(-1.0, 26.5),
        xticks=[0, 20, 40, 60, 80, 100, 120],
        yticks=[0, 5, 10, 15, 20, 25],
    )
    b.set_xlabel("Extra calls allowed across 48 trials", labelpad=2.3)
    b.set_ylabel("Input tokens saved (%)", labelpad=3.1)
    for m in ["Qwen", "Opus"]:
        data = [r for r in frontier if r["agent"] == m]
        r0 = data[0]
        xx = [int(r["calls"]) - int(r0["calls"]) for r in data]
        yy = [
            100 * (1 - int(r["input_tokens"]) / int(r0["input_tokens"])) for r in data
        ]
        xx2 = xx + [126]
        yy2 = yy + [yy[-1]]
        # Qwen and Opus share the zero baseline until Qwen's first switch.
        if m == "Qwen":
            first_switch = xx[1]
        else:
            xx2[0] = min(first_switch, xx[1])
        b.step(
            xx2,
            yy2,
            where="post",
            lw=1.45,
            c=colors[m],
            ls="-" if m == "Qwen" else (0, (4, 1.7)),
            zorder=3,
        )
        b.plot(
            xx[1:],
            yy[1:],
            ls="none",
            marker=markers[m],
            ms=3.25,
            mfc=colors[m],
            mec=colors[m],
            mew=0.5,
            clip_on=False,
            zorder=4,
        )
        j = next(
            i for i, r in enumerate(data) if r["workflows_with_window"] == "invoices"
        )
        b.plot(
            xx[j],
            yy[j],
            marker="D",
            ms=5.3,
            mfc="white",
            mec=colors[m],
            mew=1.1,
            zorder=5,
        )
        dx, dy = (-6, 1) if m == "Qwen" else (6, -11)
        b.annotate(
            f"+{xx[j]} calls\n{yy[j]:.1f}% saved",
            (xx[j], yy[j]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=7.4,
            ha="right" if m == "Qwen" else "left",
            va="center",
            color=colors[m],
            linespacing=1.12,
            bbox={"boxstyle": "square,pad=0.07", "fc": "white", "ec": "none"},
        )
    text(b, 120, 21.1, "Qwen", 7.9, color=blue, ha="right", weight="bold")
    text(b, 121, 17.1, "Opus", 7.9, color=rust, ha="right", weight="bold")
    c.plot(305, 123.5, marker="D", ms=4.6, mec=ink, mfc="white", mew=0.9)
    text(c, 312, 123.5, "Three screens for invoices only", 7.5)
    save(output, fig, "fig-cost-frontier")
