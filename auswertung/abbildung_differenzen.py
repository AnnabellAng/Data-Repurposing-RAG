"""Forest-Plot der Differenzen zwischen den Bedingungen mit 95-%-Bootstrap-KI (Kap. 5.4, Abbildung).
Eingabe: ergebnisse/ergebnisse.json. Ausgabe: ergebnisse/abb_vergleich_ki.pdf und .png"""
import json, os, sys
import matplotlib as mpl, matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.ticker import FuncFormatter
from matplotlib.lines import Line2D

ERG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ergebnisse")
d = json.load(open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ERG, "ergebnisse.json"), encoding="utf-8"))
for f in ["/usr/share/texmf/fonts/opentype/public/lm/lmroman10-regular.otf",
          "/usr/share/texmf/fonts/opentype/public/lm/lmroman10-bold.otf"]:
    try: fm.fontManager.addfont(f)
    except Exception: pass
mpl.rcParams.update({"font.family": ["Latin Modern Roman", "serif"], "font.size": 9, "axes.linewidth": 0.6,
                     "xtick.major.width": 0.6, "ytick.major.size": 0, "pdf.fonttype": 42})
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
BLUE = "#2a78d6"

# (Beschriftung, Schlüssel, Rolle) – Reihenfolge von oben nach unten
rows = [("A vs. B · 22 Themen (Hauptvergleich)", "A_vs_B_themen", "main"),
        ("A vs. B · 66 Fragen", "A_vs_B_fragen", "sens"),
        ("A vs. B · 19 Themen ohne Vorwissen-Fragen", "A_vs_B_ohne_vorwissen_themen", "sens"),
        ("A vs. B · 32 Fragen ohne Vorwissen-Fragen", "A_vs_B_ohne_vorwissen_fragen", "sens"),
        None,
        ("A vs. C · 22 Themen", "A_vs_C_themen", "ref"),
        ("B vs. C · 22 Themen", "B_vs_C_themen", "ref")]
ypos, y = [], 0
for r in rows:
    if r is None: y += 0.6; continue
    ypos.append((y, r)); y += 1

comma = FuncFormatter(lambda v, _: "0" if abs(v) < 1e-9 else f"{v:+.1f}".replace(".", ",").replace("-", "−"))
pp = FuncFormatter(lambda v, _: "0" if abs(v) < 1e-9 else f"{v:+.0f}".replace("-", "−"))

fig, axes = plt.subplots(1, 2, figsize=(15.5 / 2.54, 8.6 / 2.54), sharey=True,
                         gridspec_kw={"wspace": 0.12})
# (Metrik, Faktor, Titel, Achsenbeschriftung, Format, x-Bereich, Richtungshinweis links/rechts)
panels = [("korrektheit", 1, "Korrektheit", "Differenz in Punkten (Skala 0–2)", comma, (-0.35, 0.55),
           ("← zweite besser", "erste besser →")),
          ("falschaussage", 100, "Falschaussage", "Differenz in Prozentpunkten", pp, (-62, 8),
           ("← erste mit weniger Falschaussagen", None))]
for ax, (m, k, title, xlab, fmt, xl, hint) in zip(axes, panels):
    ax.axvline(0, color=INK2, lw=0.8, zorder=1)
    for yy, (lab, key, role) in ypos:
        r = d[key][m]; lo, hi = (v * k for v in r["boot_ki95"]); est = r["mittlere_differenz"] * k
        col = BLUE if role != "ref" else MUTED
        ax.plot([lo, hi], [yy, yy], color=col, lw=2, solid_capstyle="round", zorder=2)
        ax.plot(est, yy, "o", ms=6.5 if role == "main" else 5.5, zorder=3,
                mfc=col if role != "sens" else "white", mec=col, mew=1.6)
    ax.set_xlim(*xl); ax.xaxis.set_major_formatter(fmt)
    ax.set_xlabel(xlab, fontsize=8, color=INK2, labelpad=3)
    ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ["top", "right", "left"]: ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(INK2); ax.tick_params(colors=INK2, labelsize=8)
    # Richtungshinweise direkt über der Achse, links/rechts der Nulllinie
    x0 = (0 - xl[0]) / (xl[1] - xl[0])
    if hint[0]: ax.text(x0 - 0.02, 1.0, hint[0], transform=ax.transAxes, ha="right", va="bottom", fontsize=7, color=INK2)
    if hint[1]: ax.text(x0 + 0.02, 1.0, hint[1], transform=ax.transAxes, ha="left", va="bottom", fontsize=7, color=INK2)
    ax.set_title(title, fontsize=9.5, color=INK, loc="left", pad=14, fontweight="bold")
axes[0].set_yticks([yy for yy, _ in ypos]); axes[0].set_yticklabels([r[0] for _, r in ypos], color=INK)
axes[0].invert_yaxis()

# Legende: Bedeutung der Punkte
leg = [Line2D([0], [0], color=BLUE, lw=2, marker="o", ms=6.5, mfc=BLUE, mec=BLUE, mew=1.6,
              label="Hauptvergleich (prüfend)"),
       Line2D([0], [0], color=BLUE, lw=2, marker="o", ms=5.5, mfc="white", mec=BLUE, mew=1.6,
              label="Sensitivitätsanalyse"),
       Line2D([0], [0], color=MUTED, lw=2, marker="o", ms=5.5, mfc=MUTED, mec=MUTED, mew=1.6,
              label="Einordnung gegenüber C")]
xc = (axes[0].get_position().x0 + axes[1].get_position().x1) / 2
fig.legend(handles=leg, loc="lower center", ncol=3, frameon=False, fontsize=7.5,
           bbox_to_anchor=(xc, -0.11), handlelength=2.2, columnspacing=1.6)
fig.text(xc, -0.13, "Punkt = mittlere Differenz (erste minus zweite Bedingung), Linie = 95-%-Konfidenzintervall",
         ha="center", fontsize=7, color=INK2)
fig.savefig(os.path.join(ERG, "abb_vergleich_ki.pdf"), bbox_inches="tight")
fig.savefig(os.path.join(ERG, "abb_vergleich_ki.png"), bbox_inches="tight", dpi=200)