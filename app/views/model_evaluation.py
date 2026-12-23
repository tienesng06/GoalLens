"""Model Evaluation: how good the xG model is, from its registry entry.

Test metrics are never computed here from the marts: those hold the training shots too.
"""

import altair as alt
import pandas as pd
import streamlit as st

from components.common import (
    BENCHMARK_XG,
    in_scope,
    loaded_seasons,
    read,
    season_names,
    show_table,
    xg_label,
    xg_note,
)
from components.theme import colours
from goallens.db import repository

st.title("Model Evaluation")
palette = colours()
models = read(repository.models)
if models.empty:
    st.info("Chưa có mô hình nào. Chạy `make train` để huấn luyện; số liệu đang dùng xG StatsBomb.")
    st.stop()

models = models.set_index("model_version")
states = models["is_active"].map({True: "đang dùng", False: "không dùng"})
version = st.selectbox("Mô hình", models.index, format_func=lambda v: f"{v} ({states[v]})")
model = models.loc[version]
metrics = model["metrics"]
test = metrics.get("test")
source = read(repository.xg_source)

if not models["is_active"].any():
    st.info(
        "Chưa có mô hình nào được kích hoạt nên số liệu đang dùng xG StatsBomb. "
        "Kích hoạt: `uv run goallens model activate <version>`, rồi `make score marts`."
    )
xg_note(source, loaded_seasons())

# In display order: jsonb does not keep the order of keys.
NAMES = {
    "baseline": "Baseline (tỉ lệ bàn của tập train)",
    "model": "Mô hình GoalLens",
    "statsbomb": BENCHMARK_XG,
}
LOSSES = {"log_loss": "Log loss", "brier": "Brier"}


def interval(low: float, high: float, digits: int = 4) -> str:
    return f"{low:.{digits}f} đến {high:.{digits}f}"


def reading(low: float, high: float) -> str:
    """What the interval of (model − other) for a loss allows to say."""
    if high < 0:
        return "Tốt hơn"
    return "Kém hơn" if low > 0 else "Chưa thấy khác biệt"


def reliability_chart(name: str, colour: str, top: float) -> alt.LayerChart:
    """Observed goal rate against mean prediction, with the baseline's single point."""
    bins = pd.DataFrame(test["reliability"][name])
    baseline = pd.DataFrame(test["reliability"]["baseline"])
    axis = alt.Scale(domain=[0, top], nice=False)
    perfect = (
        alt.Chart(pd.DataFrame({"x": [0, top], "y": [0, top]}))
        .mark_line(color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4])
        .encode(
            alt.X(
                "x:Q",
                title="xG trung bình của nhóm",
                scale=axis,
                axis=alt.Axis(format=".1f", tickMinStep=0.1),
            ),
            alt.Y("y:Q", title="Tỉ lệ thành bàn thật", scale=axis, axis=alt.Axis(format=".0%")),
        )
    )
    tooltip = [
        alt.Tooltip("shots:Q", title="Cú sút"),
        alt.Tooltip("goals:Q", title="Bàn"),
        alt.Tooltip("predicted:Q", title="xG trung bình", format=".3f"),
        alt.Tooltip("observed:Q", title="Tỉ lệ thật", format=".3f"),
        alt.Tooltip("low:Q", title="CI 95% từ", format=".3f"),
        alt.Tooltip("high:Q", title="đến", format=".3f"),
    ]
    layers = perfect
    for data, ink, shape in ((baseline, palette.ink, "diamond"), (bins, colour, "circle")):
        base = alt.Chart(data).encode(alt.X("predicted:Q", scale=axis), tooltip=tooltip)
        layers += base.mark_rule(color=ink, strokeWidth=1.5).encode(
            alt.Y("low:Q", scale=axis), alt.Y2("high:Q")
        )
        layers += base.mark_point(
            color=ink,
            fill=ink,
            shape=shape,
            size=80,
            opacity=1,
            stroke=palette.surface,
            strokeWidth=1.5,
        ).encode(alt.Y("observed:Q", scale=axis))
    return layers.properties(height=340)


def roc_chart() -> alt.LayerChart:
    names = [NAMES["model"], NAMES["statsbomb"]]
    curves = pd.concat(
        pd.DataFrame(test["roc"][name], columns=["fpr", "tpr"]).assign(name=NAMES[name], order=i)
        for i, name in enumerate(("model", "statsbomb"))
    )
    curves["step"] = range(len(curves))
    chance = alt.Chart(pd.DataFrame({"fpr": [0, 1], "tpr": [0, 1]}))
    return (
        chance.mark_line(color=palette.grey, strokeWidth=1.5, strokeDash=[6, 4]).encode(
            alt.X("fpr:Q", title="Tỉ lệ báo nhầm (không vào mà xếp cao)"),
            alt.Y("tpr:Q", title="Tỉ lệ bắt đúng bàn thắng"),
        )
        + alt.Chart(curves)
        .mark_line(strokeWidth=2)
        .encode(
            alt.X("fpr:Q"),
            alt.Y("tpr:Q"),
            order="step:Q",
            color=alt.Color(
                "name:N",
                title=None,
                scale=alt.Scale(domain=names, range=[palette.blue, palette.orange]),
                legend=alt.Legend(orient="top", labelLimit=300),
            ),
            tooltip=[
                alt.Tooltip("name:N", title="Dự đoán"),
                alt.Tooltip("fpr:Q", title="Báo nhầm", format=".2f"),
                alt.Tooltip("tpr:Q", title="Bắt đúng", format=".2f"),
            ],
        )
    ).properties(height=380)


def show_test() -> None:
    part = test["partition"]
    st.subheader("Kết quả trên tập test")
    st.caption(
        f"{part['shots']:,} cú sút không phải penalty, {part['goals']} bàn, {part['matches']} trận "
        f"từ {part['first']} đến {part['last']}. Mô hình không học từ các trận này."
    )
    rows = [
        {
            "name": NAMES[name],
            "roc_auc": m["roc_auc"],
            "mean_xg": m["mean_xg"],
        }
        | {loss: m[loss] for loss in LOSSES}
        | {f"{loss}_ci": interval(*m[f"{loss}_interval"]) for loss in LOSSES}
        for name in NAMES
        for m in [test["metrics"][name]]
    ]
    show_table(
        pd.DataFrame(rows),
        {
            "name": "Dự đoán",
            "log_loss": "Log loss",
            "log_loss_ci": "Log loss, CI 95%",
            "brier": "Brier",
            "brier_ci": "Brier, CI 95%",
            "roc_auc": "ROC-AUC",
            "mean_xg": "xG trung bình",
        },
        decimals=4,
    )
    differences = [
        {
            "other": NAMES[other],
            "loss": LOSSES[loss],
            "difference": f"{d['difference']:+.4f}",
            "ci": interval(*d["interval"]),
            "reading": reading(*d["interval"]),
        }
        for other, by_loss in test["model_minus"].items()
        for loss in LOSSES
        for d in [by_loss[loss]]
    ]
    st.markdown("**Mô hình GoalLens so với từng dự đoán khác**")
    show_table(
        pd.DataFrame(differences),
        {
            "other": "So với",
            "loss": "Metric",
            "difference": "Mô hình trừ dự đoán kia",
            "ci": "CI 95%",
            "reading": "Mô hình GoalLens",
        },
    )
    st.caption(
        "Log loss và Brier: thấp hơn là tốt hơn. ROC-AUC: cao hơn là tốt hơn, 0,5 là đoán bừa. "
        "Khoảng tin cậy lấy mẫu lại theo trận, vì các cú sút trong một trận không độc lập. "
        "StatsBomb chỉ là mốc tham chiếu: không rõ mô hình của họ có học từ các trận này không, và "
        "họ có thể dùng thông tin mà mô hình này không có, như vị trí thủ môn và hậu vệ."
    )

    st.subheader("Xác suất có đúng không (reliability)")
    points = [b for bins in test["reliability"].values() for b in bins]
    top = min(1.0, 0.05 + max(max(b["high"], b["predicted"]) for b in points))
    panels = (("model", palette.blue), ("statsbomb", palette.orange))
    for column, (name, colour) in zip(st.columns(2), panels, strict=True):
        with column:
            st.markdown(f"**{NAMES[name]}**")
            st.altair_chart(reliability_chart(name, colour, top), width="stretch")
    st.caption(
        "Mỗi chấm tròn là một phần mười số cú sút, xếp theo xG; vạch dọc là CI 95%. Nét đứt: xG "
        "bằng đúng tỉ lệ thật. Chấm nằm trên nét đứt: mô hình đoán thấp hơn thực tế. Hình thoi: "
        "baseline, chỉ có một giá trị nên chỉ có một điểm."
    )
    with st.expander("Bảng số liệu của biểu đồ reliability"):
        bins = pd.DataFrame(
            {"name": NAMES[name]} | b for name in NAMES for b in test["reliability"][name]
        )
        bins["ci"] = [interval(b.low, b.high, 3) for b in bins.itertuples()]
        columns = {
            "name": "Dự đoán",
            "shots": "Cú sút",
            "goals": "Bàn",
            "predicted": "xG trung bình",
            "observed": "Tỉ lệ thật",
            "ci": "CI 95%",
        }
        show_table(bins, columns, decimals=3)

    st.subheader("Xếp hạng cú sút (ROC)")
    st.altair_chart(roc_chart(), width="stretch")
    st.caption(
        "Đường càng lên góc trên bên trái, cú sút thành bàn càng được xếp cao hơn cú không vào. "
        "Nét đứt: baseline, cho mọi cú sút cùng một xG nên không xếp hạng được (AUC 0,5)."
    )

    st.subheader("Mô hình sai ở đâu")
    groups = pd.DataFrame(test["groups"])
    dimensions = {
        "distance": "Khoảng cách tới khung thành",
        "angle": "Góc sút (radian)",
        "body_part": "Bộ phận cơ thể",
        "shot_type": "Loại cú sút",
    }
    groups["dimension"] = groups["dimension"].map(dimensions)
    groups["group"] = groups["group"].str.replace(" to ", " đến ")
    groups["note"] = groups["small"].map({True: "Mẫu nhỏ", False: ""})
    show_table(
        groups,
        {
            "dimension": "Chia theo",
            "group": "Nhóm",
            "shots": "Cú sút",
            "goals": "Bàn thật",
            "xg": "xG mô hình",
            "statsbomb_xg": BENCHMARK_XG,
            "log_loss": "Log loss",
            "note": "Ghi chú",
        },
    )
    st.caption(
        "So cột bàn thật với xG mô hình. Khoảng cách tính theo đơn vị sân StatsBomb (sân dài 120, "
        "rộng 80). Nhóm có ít cú sút lệch vài bàn là bình thường."
    )


def show_penalties() -> None:
    st.subheader("Penalty")
    p = metrics["penalties"]
    low, high = p["interval"]
    st.markdown(
        f"Mô hình không chấm penalty. Mỗi quả nhận tỉ lệ thành bàn của giai đoạn train: "
        f"{p['goals']}/{p['shots']} = **{p['goals'] / p['shots']:.3f}** "
        f"(CI 95%: {interval(low, high, 3)}), một mẫu nhỏ."
    )
    # Only the seasons the model learned from: it is not measured on the others.
    seasons = loaded_seasons()
    seasons = seasons[in_scope(seasons, model["training_scope"])]
    if source == version and not seasons.empty:
        used = next(read(repository.penalties, model["training_scope"]).itertuples())
        names = ", ".join(season_names(seasons))
        st.markdown(
            f"Trên {names}, {used.shots} penalty nhận {used.xg:.1f} xG và có "
            f"{used.goals} bàn, nên bàn − xG có penalty lệch {used.goals - used.xg:+.1f} chỉ vì tỉ "
            "lệ này. npxG và bàn không penalty − npxG không bị ảnh hưởng."
        )


def show_training() -> None:
    st.subheader("Mô hình được huấn luyện thế nào")
    partitions = metrics["partitions"] | ({"test": test["partition"]} if test else {})
    names = {
        "train": "Train (học)",
        "validation": "Validation (chọn feature)",
        "test": "Test (chấm cuối cùng)",
    }
    table = pd.DataFrame({"name": names[name]} | p for name, p in partitions.items())
    losses = {name: metrics[name]["model"]["log_loss"] for name in ("train", "validation")}
    if test:
        losses["test"] = test["metrics"]["model"]["log_loss"]
    table["log_loss"] = [f"{losses[name]:.4f}" for name in partitions]
    show_table(
        table,
        {
            "name": "Phần",
            "first": "Trận đầu",
            "last": "Trận cuối",
            "matches": "Trận",
            "shots": "Cú sút",
            "goals": "Bàn",
            "log_loss": "Log loss của mô hình",
        },
    )
    scope = read(repository.coverage)
    keys = scope["competition_id"].astype(str) + ":" + scope["season_id"].astype(str)
    labels = dict(zip(keys, scope["competition_name"] + " " + scope["season_name"], strict=True))
    st.markdown(
        f"- Dữ liệu: {', '.join(labels.get(key, key) for key in model['training_scope'])}. "
        "Chia theo ngày thi đấu, không cắt đôi một trận.\n"
        f"- Feature: {', '.join(f'`{f}`' for f in model['feature_list'])}.\n"
        f"- Huấn luyện lúc {model['trained_at']:%Y-%m-%d %H:%M %Z}, phiên bản `{version}`."
    )
    if test:
        uses = [
            f"{e['at'][:16].replace('T', ' ')} UTC, commit `{e['commit'][:12]}`"
            + (
                f", sau khi tập test đã được dùng cho {', '.join(e['test_already_seen_by'])}"
                if e["test_already_seen_by"]
                else ""
            )
            for e in test["evaluations"]
        ]
        st.markdown(f"- Tập test đã được mở {len(uses)} lần cho mô hình này: {'; '.join(uses)}.")


if test:
    show_test()
else:
    st.warning(
        "Mô hình này chưa được đo trên tập test nên chưa kích hoạt được. "
        f"Chạy `uv run goallens model evaluate {version}`."
    )
show_penalties()
show_training()
st.caption(f"Số liệu ở các trang khác đang dùng: {xg_label(source)}.")
