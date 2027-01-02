"""Rebuild every chart and data table in the progress report from saved local runs.

    python make_figures.py            # run from any folder

Reads the standard training and validation splits, the catalog, and the saved
runs. It never opens the two sealed test files.
"""

import hashlib
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, NullLocator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "figures"
SPLITS = ROOT / "data/processed/kuairand-pure-v1"
CATALOG = ROOT / "data/raw/kuairand-pure/video_features_basic_pure.csv"
POPULARITY = ROOT / "runs/popularity-pure-v1"
RANKING = ROOT / "runs/ranking-pure-v3"
BUNDLE = ROOT / "runs/demo-v2/bundle.json"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 8.5,
    "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": "#c8c8c8", "axes.linewidth": .7,
    "xtick.color": MUTED, "ytick.color": MUTED, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.axisbelow": True, "legend.frameon": False, "pdf.fonttype": 42, "lines.linewidth": 1.8,
})
DURATION_EDGES = [0, 7_000, 18_000, 30_000, 60_000, 120_000, np.inf]
DURATION_LABELS = ["≤7 s", "7–18 s", "18–30 s", "30–60 s", "60–120 s", ">120 s"]
COUNT_EDGES, COUNT_LABELS = [-1, 0, 5, 20, 100, np.inf], ["0", "1–5", "6–20", "21–100", "101+"]


def grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=.7)


def save(fig, name):
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight", pad_inches=.03)
    plt.close(fig)


def label_bars(ax, bars, fmt="{:.1f}"):
    for bar in bars:
        ax.annotate(fmt.format(bar.get_height()), (bar.get_x() + bar.get_width() / 2, bar.get_height()),
                    xytext=(0, 2.5), textcoords="offset points", ha="center", fontsize=7.5, color=INK)


def reference(ax, value, text):
    ax.axhline(value, color=MUTED, linewidth=1.1, linestyle=(0, (6, 4)))
    if text:
        ax.annotate(text, (1, value), xycoords=("axes fraction", "data"), xytext=(0, 3),
                    textcoords="offset points", ha="right", fontsize=7.5, color=MUTED)


def bootstrap_recall(frame, seed=20261220, replicates=2000):
    """Percentile interval for query-weighted recall, resampling whole users."""
    per_user = frame.groupby("user_id").hit.agg(["sum", "size"]).to_numpy()
    rng = np.random.default_rng(seed)
    draws = []
    for start in range(0, replicates, 50):
        sample = rng.integers(len(per_user), size=(min(50, replicates - start), len(per_user)))
        draws.extend(per_user[sample, 0].sum(axis=1) / per_user[sample, 1].sum(axis=1))
    return 100 * np.quantile(draws, [.025, .975])


def main():
    OUT.mkdir(exist_ok=True)
    pop_metrics = json.loads((POPULARITY / "metrics.json").read_text(encoding="utf-8"))
    rank_metrics = json.loads((RANKING / "metrics.json").read_text(encoding="utf-8"))
    paths = {"standard_train": SPLITS / "standard_train.csv",
             "standard_validation": SPLITS / "standard_validation.csv", "video_catalog": CATALOG}
    for name, path in paths.items():
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        for metrics in (pop_metrics, rank_metrics):
            if digest != metrics["inputs"][name]["sha256"]:
                raise ValueError(f"{path.name} differs from the file the saved run used.")

    columns = ["impression_id", "user_id", "video_id", "date", "long_view", "is_like", "is_follow",
               "is_comment", "is_forward", "is_profile_enter", "play_time_ms", "duration_ms", "tab"]
    train = pd.read_csv(paths["standard_train"], usecols=columns)
    val = pd.read_csv(paths["standard_validation"], usecols=columns)
    popularity = pd.read_csv(POPULARITY / "popularity.csv")
    hits = pd.read_csv(POPULARITY / "validation_predictions.csv")
    facts = {}

    # 1. Daily volume and long-view rate
    daily = pd.concat([f.groupby("date").long_view.agg(["size", "mean"]) for f in (train, val)])
    daily.index = pd.to_datetime(daily.index.astype(str))
    boundary = pd.Timestamp("2022-04-21 12:00")
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 2.15), layout="constrained")
    for ax, values, title in ((axes[0], daily["size"] / 1000, "Impressions per day (thousands)"),
                              (axes[1], 100 * daily["mean"], "Long-view rate (%)")):
        ax.plot(daily.index, values, color=BLUE, marker="o", markersize=3.6)
        ax.axvline(boundary, color=MUTED, linewidth=1.1, linestyle=(0, (6, 4)))
        ax.set(title=title, ylim=(0, values.max() * 1.18))
        facts[title] = {f"{d:%d %b}": round(float(v), 1) for d, v in values.items()}
        ax.annotate("validation", (boundary, 1), xycoords=("data", "axes fraction"), xytext=(4, -8),
                    textcoords="offset points", fontsize=7.5, color=MUTED)
        ax.set_xticks(daily.index[::5], [f"{d.day} Apr" for d in daily.index[::5]])
        grid(ax)
    save(fig, "daily")

    # 2. Engagement signals, log scale because the rates span three orders of magnitude
    names = {"long_view": "Long view", "is_profile_enter": "Profile entry", "is_like": "Like",
             "is_comment": "Comment", "is_follow": "Follow", "is_forward": "Forward"}
    rates = [100 * train[c].mean() for c in names]
    fig, ax = plt.subplots(figsize=(5.2, 2.0), layout="constrained")
    y = np.arange(len(names))[::-1]
    ax.hlines(y, .05, rates, color=GRID, linewidth=1.2)
    ax.scatter(rates, y, s=42, color=BLUE, zorder=3)
    for value, pos in zip(rates, y):
        ax.annotate(f"{value:.2f}%", (value, pos), xytext=(7, 0), textcoords="offset points",
                    va="center", fontsize=8)
    ax.set(xscale="log", xlim=(.05, 110), yticks=y, yticklabels=names.values(),
           xlabel="Share of training impressions (%, log scale)")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    save(fig, "signals")

    # 3. Concentration of training long views
    share = 100 * popularity.training_long_views.cumsum() / popularity.training_long_views.sum()
    fig, ax = plt.subplots(figsize=(5.2, 2.2), layout="constrained")
    ax.plot(np.arange(1, len(share) + 1), share, color=BLUE)
    facts["concentration"] = {str(n): round(float(share.iloc[n - 1]), 2) for n in (10, 100, 1000)}
    for n in (10, 100, 1000):
        ax.scatter([n], [share.iloc[n - 1]], s=34, color=BLUE, edgecolor="white", linewidth=1.2, zorder=3)
        ax.annotate(f"top {n:,}: {share.iloc[n - 1]:.1f}%", (n, share.iloc[n - 1]), xytext=(-6, 5),
                    textcoords="offset points", ha="right", fontsize=8)
    ax.set(xscale="log", ylim=(0, 105), xlim=(1, len(share)),
           xlabel="Videos ranked by training long views (log scale)", ylabel="Training long views covered (%)")
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    grid(ax)
    save(fig, "concentration")

    # 4. Long view and completion by duration
    rows = val[val.duration_ms.gt(0) & val.play_time_ms.ge(0)]
    bucket = pd.cut(rows.duration_ms, DURATION_EDGES, labels=DURATION_LABELS)
    long_view = 100 * rows.long_view.groupby(bucket, observed=True).mean()
    complete = 100 * rows.play_time_ms.ge(rows.duration_ms).groupby(bucket, observed=True).mean()
    fig, ax = plt.subplots(figsize=(5.6, 2.3), layout="constrained")
    for values, color, text in ((long_view, BLUE, "Long view"), (complete, ORANGE, "Completed")):
        ax.plot(DURATION_LABELS, values, color=color, marker="o", markersize=5, label=text)
        ax.annotate(f"{text} {values.iloc[-1]:.1f}%", (5, values.iloc[-1]), xytext=(8, 0),
                    textcoords="offset points", va="center", fontsize=8)
    ax.set(ylim=(0, 50), xlim=(-.3, 6.4), ylabel="Validation impressions (%)", xlabel="Video duration")
    grid(ax)
    save(fig, "duration")

    # 5. Popularity recall by history and exposure
    targets = val[val.long_view.eq(1)].merge(hits, on="impression_id", validate="one_to_one")
    targets["hit"] = targets.target_rank.notna()
    if (len(targets), int(targets.hit.sum())) != (pop_metrics["positive_queries"], pop_metrics["hits"]):
        raise ValueError("Popularity predictions do not reproduce the saved metrics.")
    overall = 100 * targets.hit.mean()
    facts["overall_recall_ci"] = bootstrap_recall(targets).round(2).tolist()
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 2.5), layout="constrained", sharey=True)
    for ax, key, title in ((axes[0], "user_id", "By the user's training impressions"),
                           (axes[1], "video_id", "By the target video's training impressions")):
        counts = targets[key].map(train.groupby(key).size()).fillna(0)
        group = pd.cut(counts, COUNT_EDGES, labels=COUNT_LABELS)
        table = targets.groupby(group, observed=False).hit.agg(["size", "sum"])
        recall = 100 * table["sum"] / table["size"]
        facts[f"recall_by_{key}"] = {str(k): [int(r["size"]), int(r["sum"])] for k, r in table.iterrows()}
        bars = ax.bar(COUNT_LABELS, recall, width=.55, color=BLUE)
        label_bars(ax, bars)
        ax.set_xticks(range(5), [f"{k}\nn={n:,}" for k, n in zip(COUNT_LABELS, table["size"])], fontsize=7.5)
        ax.set(title=title, ylim=(0, 40))
        reference(ax, overall, None)
        grid(ax)
    axes[0].set_ylabel("Recall@100 (%)")
    axes[1].annotate(f"all queries {overall:.2f}%", (0, overall), xycoords=("axes fraction", "data"),
                     xytext=(4, 3), textcoords="offset points", fontsize=7.5, color=MUTED)
    save(fig, "popularity_slices")

    # 6. Factorization machine training curve
    by_tab = rank_metrics["by_user_tab"]  # Lists of one user on one tab, which choose the epoch.
    history = pd.DataFrame([{**epoch["by_user_tab"], "epoch": epoch["epoch"], "train_log_loss": epoch["train_log_loss"]}
                            for epoch in rank_metrics["epoch_history"]]).set_index("epoch")
    best = rank_metrics["best_epoch"]
    base = by_tab["validation"]["tab_aware_popularity"]
    fig, axes = plt.subplots(1, 3, figsize=(6.5, 2.1), layout="constrained")
    for ax, key, title in zip(axes, ("train_log_loss", "GAUC", "nDCG@5"),
                              ("Training log loss", "Validation GAUC", "Validation nDCG@5")):
        ax.plot(history.index, history[key], color=BLUE)
        ax.scatter([best], [history.loc[best, key]], s=40, color=BLUE, edgecolor="white", linewidth=1.2, zorder=3)
        ax.annotate(f"epoch {best}: {history.loc[best, key]:.4f}", (best, history.loc[best, key]),
                    xytext=(0, 9), textcoords="offset points",
                    ha="center", fontsize=7.5)
        if key in base:
            reference(ax, base[key], f"popularity {base[key]:.4f}")
            low, high = min(base[key], history[key].min()), history[key].max()
            ax.set_ylim(low - .12 * (high - low), high + .22 * (high - low))
        ax.set(title=title, xlabel="Epoch", xticks=[1, 4, 7, 10])
        grid(ax)
    save(fig, "fm_training")

    # 7. FM minus popularity by slice
    slices = by_tab["validation_slices"]
    labels, gauc, ndcg = [], [], []

    def add(label, block):
        fm, pop = block["factorization_machine"], block["tab_aware_popularity"]
        labels.append(f"{label}  (n={fm['rows']:,})")
        gauc.append(fm["GAUC"] - pop["GAUC"])
        ndcg.append(fm["nDCG@5"] - pop["nDCG@5"])

    add("All impressions", by_tab["validation"])
    for tab, block in slices["tab"].items():
        add(f"Tab {tab}", block)
    for key, name in zip(list(slices["duration_ms"])[1:], DURATION_LABELS):
        add(f"Duration {name}", slices["duration_ms"][key])
    add("User not in training", slices["user_history"]["unseen_in_train"])
    add("User in training", slices["user_history"]["seen_in_train"])
    y = np.arange(len(labels))[::-1]
    fig, axes = plt.subplots(1, 2, figsize=(6.5, 3.5), layout="constrained", sharey=True)
    for ax, values, title in ((axes[0], gauc, "GAUC difference"), (axes[1], ndcg, "nDCG@5 difference")):
        values = np.round(values, 4) + 0.0  # the printed precision, so a tie is drawn as a tie
        ax.hlines(y, 0, values, color=GRID, linewidth=1.4)
        ax.axvline(0, color=MUTED, linewidth=.9)
        ax.scatter(values, y, s=30, color=[BLUE if v >= 0 else ORANGE for v in values], zorder=3)
        span = values.max() - min(values.min(), 0)
        for value, pos in zip(values, y):
            ax.annotate(f"{value:+.4f}", (value, pos), xytext=(6 if value >= 0 else -6, 0),
                        textcoords="offset points", va="center", ha="left" if value >= 0 else "right", fontsize=7)
        ax.set(title=title, yticks=y, yticklabels=labels, xlim=(min(values.min(), 0) - .3 * span, values.max() + .32 * span))
        ax.locator_params(axis="x", nbins=4)
        grid(ax, "x")
    save(fig, "fm_slices")

    # 8. Demo catalog topics
    videos = json.loads(BUNDLE.read_text(encoding="utf-8"))["videos"]
    broad = pd.Series([v["topics"][0] if v["topics"] else "none" for v in videos]).value_counts()
    facts["broad_topics"] = int(broad.drop("none").size)
    facts["videos_without_topic"] = int(broad["none"])
    top = broad.drop("none").head(12)
    pretty = {"film-tv": "Film & TV", "short-drama": "Short dramas", "arts": "Arts & crafts",
              "anime": "Anime & comics", "celebrity": "Celebrities", "daily-life": "Daily life"}
    fig, ax = plt.subplots(figsize=(5.6, 2.6), layout="constrained")
    bars = ax.barh([pretty.get(k, k.capitalize()) for k in top.index][::-1], top.to_numpy()[::-1], height=.55, color=BLUE)
    for bar in bars:
        ax.annotate(f"{bar.get_width():,.0f}", (bar.get_width(), bar.get_y() + bar.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points", va="center", fontsize=8)
    ax.set(xlabel="Videos (12 largest broad topics)", xlim=(0, top.max() * 1.1))
    grid(ax, "x")
    save(fig, "topics")

    # 9. How far each proposed retrieval signal reaches
    author = pd.read_csv(CATALOG, usecols=["video_id", "author_id"]).set_index("video_id").author_id
    positives = val[val.long_view.eq(1)]
    viewed = train[train.long_view.eq(1)]
    per_user = viewed.groupby("user_id").size()
    history_count = positives.user_id.map(per_user).fillna(0)
    pairs = lambda frame: set(zip(frame.user_id, frame.video_id.map(author)))
    followed, watched = pairs(train[train.is_follow.eq(1)]), pairs(viewed)
    seen = set(zip(train.user_id, train.video_id))
    keys = list(zip(positives.user_id, positives.video_id.map(author), positives.video_id))
    facts["channels"] = {
        "validation_long_views": len(positives),
        "users_with_long_view": int(per_user.size), "median_long_views_per_user": float(per_user.median()),
        "targets_no_long_view_history": int(history_count.eq(0).sum()),
        "targets_followed_creator": sum((u, a) in followed for u, a, _ in keys),
        "targets_same_creator_unseen_video": sum((u, a) in watched and (u, v) not in seen for u, a, v in keys),
        "creators": int(author.nunique()), "single_video_creators": int((author.value_counts() == 1).sum()),
        "follow_events": int(train.is_follow.sum()),
    }
    bucket = pd.cut(history_count, [-1, 0, 5, 10, 20, 50, np.inf], labels=["0", "1–5", "6–10", "11–20", "21–50", "51+"])
    portion = 100 * bucket.value_counts(sort=False, normalize=True)
    facts["history_share"] = {str(k): round(float(v), 1) for k, v in portion.items()}
    fig, ax = plt.subplots(figsize=(5.2, 2.1), layout="constrained")
    label_bars(ax, ax.bar(portion.index.astype(str), portion, width=.55, color=BLUE), "{:.1f}%")
    ax.set(xlabel="Long views the user had in training", ylabel="Validation long views (%)", ylim=(0, 44))
    grid(ax)
    save(fig, "history")

    (HERE / "facts.json").write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(facts, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
