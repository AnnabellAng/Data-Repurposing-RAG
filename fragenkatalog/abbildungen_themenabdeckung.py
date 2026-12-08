"""Abbildungen zur Themenabdeckung von Quelle B fuer den Fragenkatalog (kumulativ und je Thema).
Beruecksichtigt nur Themen mit im_fragenkatalog_nutzbar == "ja".

Aufruf: python abbildungen_themenabdeckung.py [themen_uebersicht_A_B.csv] [--scale linear] [--outdir ordner]
(Standard: Eingabe und Ausgabe in ergebnisse/)"""

import argparse
import os
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker

def load_and_prepare(csv_path: str) -> pd.DataFrame:
    df = pd.read_csv(csv_path)

    mask = df["im_fragenkatalog_nutzbar"].str.strip().str.lower() == "ja"
    df = df.loc[mask].copy()

    # stabile Sortierung, damit die Raenge reproduzierbar sind
    df = df.sort_values(
        "anzahl_b_dokumente_zugewiesen", ascending=False, kind="stable"
    ).reset_index(drop=True)
    df["rang"] = df.index + 1
    total = df["anzahl_b_dokumente_zugewiesen"].sum()
    df["anteil_pct"] = df["anzahl_b_dokumente_zugewiesen"] / total * 100
    df["kumuliert_pct"] = df["anteil_pct"].cumsum()
    return df


def rank_for_threshold(df: pd.DataFrame, threshold: float) -> int:
    hit = df.loc[df["kumuliert_pct"] >= threshold].iloc[0]
    return int(hit["rang"])


# --- academic, print-friendly style: thin lines, minimal chrome, single hue ---
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.size": 9,
        "axes.edgecolor": "#c3c2b7",
        "axes.linewidth": 0.8,
        "axes.grid": True,
        "grid.color": "#e1e0d9",
        "grid.linewidth": 0.6,
        "xtick.color": "#52514e",
        "ytick.color": "#52514e",
        "axes.labelcolor": "#0b0b0b",
        "text.color": "#0b0b0b",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
    }
)
BLUE = "#2a78d6"
ORANGE = "#eb6834"
MUTED = "#898781"


def plot_cumulative(df: pd.DataFrame, outpath: str) -> None:
    fig, ax = plt.subplots(figsize=(6.3, 3.0), dpi=300)
    ax.plot(df["rang"], df["kumuliert_pct"], color=ORANGE, linewidth=1.6)

    for threshold in (50, 80):
        r = rank_for_threshold(df, threshold)
        ax.axhline(threshold, color=MUTED, linewidth=0.7)
        ax.axvline(r, color=MUTED, linewidth=0.7)
        ax.annotate(
            f"{threshold} % ab Rang {r}",
            xy=(df["rang"].max(), threshold),
            xytext=(-4, 4),
            textcoords="offset points",
            ha="right",
            va="bottom",
            fontsize=8,
            color="#52514e",
        )

    ax.set_xlim(1, df["rang"].max())
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(mticker.PercentFormatter(decimals=0))
    ax.set_xlabel("Themen, absteigend sortiert nach Anteil (Rang 1 = größtes Thema)")
    total = int(df["anzahl_b_dokumente_zugewiesen"].sum())
    ax.set_ylabel(f"% der {3111} zugewiesenen B-Dokumente".replace(",", "."))
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(outpath)
    plt.close(fig)


def plot_theme_bars(df: pd.DataFrame, outpath: str, scale: str) -> None:
    fig, ax = plt.subplots(figsize=(6.3, 3.4), dpi=300)
    ax.bar(df["rang"], df["anzahl_b_dokumente_zugewiesen"], width=1.0, color=BLUE, linewidth=0)

    if scale == "symlog":
        ax.set_yscale("symlog", linthresh=1, base=10)
        ax.set_ylabel("zugewiesene B-Dokumente (symlog-Skala)")
    else:
        ax.set_ylabel("zugewiesene B-Dokumente")

    zero_count = int((df["anzahl_b_dokumente_zugewiesen"] == 0).sum())
    ax.annotate(
        f"{zero_count} Themen mit 0 zugewiesenen B-Dokumenten",
        xy=(0.98, 0.90),
        xycoords="axes fraction",
        ha="right",
        fontsize=8,
        color="#52514e",
    )

    ax.set_xlim(1, df["rang"].max())
    ax.set_xlabel("Themen, absteigend sortiert (Rang 1 = größtes Thema, wie oben)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(outpath)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    ergebnisse = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ergebnisse")
    parser.add_argument("csv_path", nargs="?", default=os.path.join(ergebnisse, "themen_uebersicht_A_B.csv"),
                        help="Pfad zu themen_uebersicht_A_B.csv")
    parser.add_argument(
        "--scale",
        choices=["symlog", "linear"],
        default="symlog",
        help="Skala fuer Abbildung 2 (Standard: symlog, da 1/3 der Themen 0 "
        "zugewiesene B-Dokumente hat und auf linear kaum sichtbar waere)",
    )
    parser.add_argument("--outdir", default=ergebnisse, help="Zielordner fuer die PNGs")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    df = load_and_prepare(args.csv_path)
    print(f"{len(df)} erlaubte Themen nach Filter, Summe zugewiesen = "
          f"{int(df['anzahl_b_dokumente_zugewiesen'].sum())}")
    for threshold in (50, 80):
        print(f"  {threshold}% Abdeckung ab Rang {rank_for_threshold(df, threshold)}")

    cum_path = os.path.join(args.outdir, "abbildung_fragenkatalog_kumulativ.png")
    bars_path = os.path.join(args.outdir, "abbildung_fragenkatalog_themen.png")

    plot_cumulative(df, cum_path)
    plot_theme_bars(df, bars_path, args.scale)

    print(f"gespeichert: {cum_path}")
    print(f"gespeichert: {bars_path}")


if __name__ == "__main__":
    main()