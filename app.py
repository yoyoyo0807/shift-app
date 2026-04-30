import streamlit as st
import pandas as pd
import calendar
from datetime import date
import pulp
import os
import random
import glob
import re
import uuid

st.set_page_config(page_title="シフト調整アプリ", layout="wide")

# ==========================================
# 見た目調整
# ==========================================
st.markdown(
    """
    <style>
    div[data-testid="stHorizontalBlock"] {
        gap: 0.35rem;
    }

    div[data-testid="stTextInput"] input {
        padding-left: 0.4rem;
        padding-right: 0.4rem;
    }

    div[data-testid="stSelectbox"] {
        min-width: 0px;
    }

    button[kind="primary"] {
        font-weight: 700;
    }

    div[data-testid="stButton"] button {
        min-height: 2.6rem;
        padding-left: 0.2rem;
        padding-right: 0.2rem;
    }

    input[disabled] {
        -webkit-text-fill-color: #30323d;
        opacity: 1;
        text-align: center;
    }

    .day-stepper-value {
        min-height: 2.6rem;
        height: 2.6rem;
        border-radius: 0.5rem;
        background-color: #f0f2f6;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 600;
        color: #30323d;
    }

    .day-stepper-value-disabled {
        color: #a0a4ad;
    }

    .staff-scroll-note {
        font-size: 0.85rem;
        color: #777;
        margin-bottom: 0.4rem;
    }

    /* スタッフ条件設定エリアとシフト希望入力エリアの横スクロール強要 */
    .st-key-staff_scroll_area,
    .st-key-data_editor_scroll_area {
        width: 100%;
        overflow-x: auto;
        overflow-y: hidden;
        padding-bottom: 0.9rem;
    }
    
    /* 中のコンテンツが画面幅に合わせて縮まないように固定幅の最低値を指定 */
    .st-key-staff_scroll_area > div {
        min-width: 1050px !important;
    }
    .st-key-data_editor_scroll_area > div {
        min-width: 900px !important; /* データエディタ（チェックボックス）の潰れ防止 */
    }

    /* 各行が縦積み・折り返しにならないように強制 */
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"] {
        flex-direction: row !important;
        flex-wrap: nowrap !important;
    }

    /* スマホ画面でStreamlitが強制的に縦並び・幅100%にする仕様をブロックし、元の比率を維持する（メインの9列） */
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(1) { flex: 0 0 135px !important; width: 135px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(2) { flex: 0 0 148px !important; width: 148px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(3) { flex: 0 0 191px !important; width: 191px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(4) { flex: 0 0 129px !important; width: 129px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(5) { flex: 0 0 129px !important; width: 129px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(6) { flex: 0 0 80px !important; width: 80px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(7) { flex: 0 0 80px !important; width: 80px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(8) { flex: 0 0 92px !important; width: 92px !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:has(> div:nth-child(9)) > div[data-testid="column"]:nth-child(9) { flex: 0 0 67px !important; width: 67px !important; }

    /* ネストされたday_stepper（＋/ーボタンの3列）の比率を維持 */
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(4))) > div[data-testid="column"]:nth-child(1) { flex: 0 0 52% !important; width: 52% !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(4))) > div[data-testid="column"]:nth-child(2) { flex: 0 0 24% !important; width: 24% !important; }
    .st-key-staff_scroll_area div[data-testid="stHorizontalBlock"]:not(:has(> div:nth-child(4))) > div[data-testid="column"]:nth-child(3) { flex: 0 0 24% !important; width: 24% !important; }
    </style>
    """,
    unsafe_allow_html=True
)

# ==========================================
# データ保存用フォルダ
# ==========================================
SAVE_DIR = "shift_data"
os.makedirs(SAVE_DIR, exist_ok=True)


def get_file_path(name, y=None, m=None):
    if y and m:
        return os.path.join(SAVE_DIR, f"{name}_{y}_{m}.csv")
    return os.path.join(SAVE_DIR, f"{name}.csv")


def new_staff_id():
    return "staff_" + uuid.uuid4().hex[:10]


def display_shift_name(shift):
    if shift == "LUNCH":
        return "ランチ"
    if shift == "DINNER":
        return "ディナー"
    return shift


def get_latest_staff_df(current_y, current_m):
    files = glob.glob(os.path.join(SAVE_DIR, "staff_*_*.csv"))
    parsed = []

    for f in files:
        m_match = re.search(r"staff_(\d+)_(\d+)\.csv", f)
        if m_match:
            y, mo = int(m_match.group(1)), int(m_match.group(2))
            if y < current_y or (y == current_y and mo < current_m):
                parsed.append((y, mo, f))

    if parsed:
        parsed.sort(key=lambda x: (x[0], x[1]), reverse=True)
        return pd.read_csv(parsed[0][2])

    old_path = os.path.join(SAVE_DIR, "staff.csv")
    if os.path.exists(old_path):
        return pd.read_csv(old_path)

    return None


# ==========================================
# カレンダー・定休日設定
# ==========================================
st.sidebar.header("📅 カレンダー設定")

today = date.today()
year = st.sidebar.number_input("年", value=today.year, step=1)
month = st.sidebar.number_input("月", value=today.month, min_value=1, max_value=12, step=1)

weekdays = ["月", "火", "水", "木", "金", "土", "日"]
closed_days = st.sidebar.multiselect("定休日（曜日）", weekdays, default=["火"])

_, num_days = calendar.monthrange(year, month)

date_columns = []
regular_holiday_flags = []

for d in range(1, num_days + 1):
    wd_idx = calendar.weekday(year, month, d)
    wd_str = weekdays[wd_idx]
    col_name = f"{d}({wd_str})"
    date_columns.append(col_name)
    regular_holiday_flags.append(wd_str in closed_days)

temp_closed_days = st.sidebar.multiselect("臨時定休日（特定の日）", date_columns, default=[])

is_holiday_list = [
    is_reg or (col in temp_closed_days)
    for is_reg, col in zip(regular_holiday_flags, date_columns)
]

holiday_cols = [
    col for is_hol, col in zip(is_holiday_list, date_columns)
    if is_hol
]

open_day_cols = [col for col in date_columns if col not in holiday_cols]

st.title(f"シフト調整・入力システム（{year}年{month}月）")

st.sidebar.divider()

if st.sidebar.button(
    "🔄 休日設定を必要人数に反映",
    help="手動で入力した必要人数をリセットし、休日設定を反映します"
):
    new_req = pd.DataFrame({"区分": ["LUNCH", "DINNER"]})
    for i, col in enumerate(date_columns):
        is_hol = is_holiday_list[i]
        new_req[col] = [
            0 if is_hol else 3,  # LUNCH初期値
            0 if is_hol else 4   # DINNER初期値
        ]

    st.session_state.req_df = new_req
    new_req.to_csv(get_file_path("req", year, month), index=False)
    st.rerun()


# ==========================================
# ユーティリティ
# ==========================================
PRIORITY_OPTIONS = ["どちらでも", "昼優先", "夜優先", "昼だけ入れる", "夜だけ入れる"]


def make_safe_names(current_names):
    return [
        str(name).strip() if pd.notna(name) and str(name).strip() != "" else f"未入力_{i}"
        for i, name in enumerate(current_names)
    ]


def make_empty_availability_df(staff_names):
    data = {"名前": staff_names}
    for col in date_columns:
        data[col] = False
    return pd.DataFrame(data)


def can_work_lunch(priority):
    return priority in ["どちらでも", "昼優先", "夜優先", "昼だけ入れる"]


def can_work_dinner(priority):
    return priority in ["どちらでも", "昼優先", "夜優先", "夜だけ入れる"]


def allowed_shifts_from_priority(priority):
    if priority == "昼だけ入れる":
        return ["LUNCH"]
    if priority == "夜だけ入れる":
        return ["DINNER"]
    return ["LUNCH", "DINNER"]


def normalize_priority(value, lunch_ok=None, dinner_ok=None):
    if pd.notna(value) and str(value) in PRIORITY_OPTIONS:
        return str(value)

    if lunch_ok == "可" and dinner_ok == "不可":
        return "昼だけ入れる"
    if lunch_ok == "不可" and dinner_ok == "可":
        return "夜だけ入れる"

    return "どちらでも"


def calc_monthly_target_from_weekly(weekly_days):
    open_days_count = len([col for col in date_columns if col not in holiday_cols])
    open_days_per_week = 7 - len(closed_days)
    open_days_per_week = max(open_days_per_week, 1)

    target = int(round(float(weekly_days) * open_days_count / open_days_per_week))
    return min(target, open_days_count)


def safe_day_value(value):
    try:
        value = int(value)
    except Exception:
        value = 0
    return max(0, min(7, value))


def change_day_val(key, delta, min_val, max_val):
    """
    コールバックで状態を更新し、2重rerunによるラグを防止する
    """
    current = safe_day_value(st.session_state.get(key, 0))
    st.session_state[key] = max(min_val, min(max_val, current + delta))


def day_stepper(key, default_value, disabled=False, min_value=0, max_value=7):
    """
    希望昼・希望夜用のコンパクトな入力UI。
    表示： 3  −  +
    """
    if key not in st.session_state:
        st.session_state[key] = safe_day_value(default_value)

    if disabled:
        st.session_state[key] = 0

    current = safe_day_value(st.session_state.get(key, 0))

    value_col, minus_col, plus_col = st.columns([0.52, 0.24, 0.24])

    with value_col:
        disabled_class = " day-stepper-value-disabled" if disabled else ""
        st.markdown(
            f"<div class='day-stepper-value{disabled_class}'>{current}</div>",
            unsafe_allow_html=True,
        )

    with minus_col:
        st.button(
            "−",
            key=f"{key}_minus",
            disabled=disabled or current <= min_value,
            use_container_width=True,
            on_click=change_day_val,
            kwargs={"key": key, "delta": -1, "min_val": min_value, "max_val": max_value}
        )

    with plus_col:
        st.button(
            "+",
            key=f"{key}_plus",
            disabled=disabled or current >= max_value,
            use_container_width=True,
            on_click=change_day_val,
            kwargs={"key": key, "delta": 1, "min_val": min_value, "max_val": max_value}
        )

    return safe_day_value(st.session_state.get(key, 0))


def normalize_staff_df(df):
    df = df.copy()

    if "希望日数(週)" in df.columns:
        if "希望日数(昼)" not in df.columns:
            df["希望日数(昼)"] = df["希望日数(週)"]
        if "希望日数(夜)" not in df.columns:
            df["希望日数(夜)"] = df["希望日数(週)"]

    if "昼希望日数(週)" in df.columns and "希望日数(昼)" not in df.columns:
        df["希望日数(昼)"] = df["昼希望日数(週)"]

    if "夜希望日数(週)" in df.columns and "希望日数(夜)" not in df.columns:
        df["希望日数(夜)"] = df["夜希望日数(週)"]

    if "デシャップ可" in df.columns:
        if "昼デシャップ可" not in df.columns:
            df["昼デシャップ可"] = df["デシャップ可"]
        if "夜デシャップ可" not in df.columns:
            df["夜デシャップ可"] = df["デシャップ可"]

    if "昼勤務可" in df.columns and "昼可" not in df.columns:
        df["昼可"] = df["昼勤務可"].apply(lambda x: "可" if bool(x) else "不可")

    if "夜勤務可" in df.columns and "夜可" not in df.columns:
        df["夜可"] = df["夜勤務可"].apply(lambda x: "可" if bool(x) else "不可")

    required_columns = {
        "スタッフID": "",
        "名前": "",
        "雇用区分": "アルバイト",
        "勤務優先": "どちらでも",
        "希望日数(昼)": 0,
        "希望日数(夜)": 0,
        "昼夜連続希望": False,
        "昼デシャップ可": False,
        "夜デシャップ可": False,
    }

    for col, default_value in required_columns.items():
        if col not in df.columns:
            df[col] = default_value

    if "昼可" in df.columns or "夜可" in df.columns:
        lunch_series = df["昼可"] if "昼可" in df.columns else pd.Series(["可"] * len(df))
        dinner_series = df["夜可"] if "夜可" in df.columns else pd.Series(["可"] * len(df))

        df["勤務優先"] = [
            normalize_priority(p, l, d)
            for p, l, d in zip(df["勤務優先"], lunch_series, dinner_series)
        ]
    else:
        df["勤務優先"] = df["勤務優先"].apply(lambda x: normalize_priority(x))

    df = df[
        [
            "スタッフID",
            "名前",
            "雇用区分",
            "勤務優先",
            "希望日数(昼)",
            "希望日数(夜)",
            "昼夜連続希望",
            "昼デシャップ可",
            "夜デシャップ可",
        ]
    ]

    df = df[df["名前"].notna()]
    df = df[df["名前"].astype(str).str.strip() != ""]
    df["名前"] = df["名前"].astype(str).str.strip()

    fixed_ids = []
    used_ids = set()

    for sid in df["スタッフID"].tolist():
        sid = str(sid).strip() if pd.notna(sid) else ""
        if sid == "" or sid in used_ids:
            sid = new_staff_id()
        fixed_ids.append(sid)
        used_ids.add(sid)

    df["スタッフID"] = fixed_ids

    df["雇用区分"] = df["雇用区分"].fillna("アルバイト")
    df["雇用区分"] = df["雇用区分"].apply(
        lambda x: x if x in ["社員", "アルバイト"] else "アルバイト"
    )

    df["勤務優先"] = df["勤務優先"].fillna("どちらでも")
    df["勤務優先"] = df["勤務優先"].apply(
        lambda x: x if x in PRIORITY_OPTIONS else "どちらでも"
    )

    for col in ["希望日数(昼)", "希望日数(夜)"]:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)
        df[col] = df[col].clip(0, 7)

    for col in ["昼夜連続希望", "昼デシャップ可", "夜デシャップ可"]:
        df[col] = df[col].fillna(False).astype(bool)

    df.loc[df["勤務優先"] == "昼だけ入れる", "希望日数(夜)"] = 0
    df.loc[df["勤務優先"] == "夜だけ入れる", "希望日数(昼)"] = 0

    df.loc[df["勤務優先"] == "夜だけ入れる", "昼デシャップ可"] = False
    df.loc[df["勤務優先"] == "昼だけ入れる", "夜デシャップ可"] = False

    return df.reset_index(drop=True)


def sort_staff_df_for_display(df):
    df = normalize_staff_df(df)
    df["_sort_order"] = df["雇用区分"].apply(lambda x: 0 if x == "社員" else 1)
    df = df.sort_values(["_sort_order", "名前"]).drop(columns=["_sort_order"])
    return df.reset_index(drop=True)


def enforce_availability_by_priority(avail_lunch_df, avail_dinner_df, staff_df):
    staff_df = sort_staff_df_for_display(staff_df)
    priority_map = dict(zip(staff_df["名前"], staff_df["勤務優先"]))

    lunch_df = avail_lunch_df.copy()
    dinner_df = avail_dinner_df.copy()

    for df in [lunch_df, dinner_df]:
        if "名前" in df.columns:
            df["名前"] = df["名前"].astype(str)

    for name, priority in priority_map.items():
        if not can_work_lunch(priority) and "名前" in lunch_df.columns:
            mask = lunch_df["名前"].astype(str) == str(name)
            for col in date_columns:
                if col in lunch_df.columns:
                    lunch_df.loc[mask, col] = False

        if not can_work_dinner(priority) and "名前" in dinner_df.columns:
            mask = dinner_df["名前"].astype(str) == str(name)
            for col in date_columns:
                if col in dinner_df.columns:
                    dinner_df.loc[mask, col] = False

    return lunch_df, dinner_df


def make_req_df_from_session():
    rows = []

    for shift in ["LUNCH", "DINNER"]:
        row = {"区分": shift}
        for col in date_columns:
            if col in st.session_state.req_df.columns:
                val = st.session_state.req_df.loc[
                    st.session_state.req_df["区分"] == shift, col
                ].values
                row[col] = int(val[0]) if len(val) > 0 and pd.notna(val[0]) else 0
            else:
                row[col] = 0
        rows.append(row)

    return pd.DataFrame(rows)


def generate_random_availability_matching_desires(staff_df):
    staff_df = sort_staff_df_for_display(staff_df)
    staff_names = make_safe_names(staff_df["名前"].tolist())

    lunch_df = pd.DataFrame({"名前": staff_names})
    dinner_df = pd.DataFrame({"名前": staff_names})

    open_cols = [col for col in date_columns if col not in holiday_cols]

    for col in date_columns:
        lunch_df[col] = False
        dinner_df[col] = False

    for _, row in staff_df.iterrows():
        name = str(row["名前"]).strip()
        priority = row["勤務優先"]
        continuous_ok = bool(row.get("昼夜連続希望", False))

        can_lunch = can_work_lunch(priority)
        can_dinner = can_work_dinner(priority)

        lunch_target = calc_monthly_target_from_weekly(row.get("希望日数(昼)", 0))
        dinner_target = calc_monthly_target_from_weekly(row.get("希望日数(夜)", 0))

        if not can_lunch:
            lunch_target = 0

        if not can_dinner:
            dinner_target = 0

        lunch_target = min(lunch_target, len(open_cols))
        dinner_target = min(dinner_target, len(open_cols))

        shuffled_days = open_cols.copy()
        random.shuffle(shuffled_days)

        if continuous_ok:
            lunch_selected = random.sample(open_cols, lunch_target) if lunch_target > 0 else []
            dinner_selected = random.sample(open_cols, dinner_target) if dinner_target > 0 else []
        else:
            remaining_days = shuffled_days.copy()

            if dinner_target > lunch_target:
                dinner_selected = remaining_days[:dinner_target]
                remaining_days = remaining_days[dinner_target:]
                lunch_selected = remaining_days[:lunch_target]
            else:
                lunch_selected = remaining_days[:lunch_target]
                remaining_days = remaining_days[lunch_target:]
                dinner_selected = remaining_days[:dinner_target]

        lunch_mask = lunch_df["名前"].astype(str) == name
        dinner_mask = dinner_df["名前"].astype(str) == name

        for col in lunch_selected:
            lunch_df.loc[lunch_mask, col] = True

        for col in dinner_selected:
            dinner_df.loc[dinner_mask, col] = True

    return lunch_df, dinner_df


# ==========================================
# データ読み込み・初期化
# ==========================================
current_ym = f"{year}-{month}"

if "saved_ym" not in st.session_state or st.session_state.saved_ym != current_ym:
    st.session_state.show_carryover_msg = False

    staff_file = get_file_path("staff", year, month)

    if os.path.exists(staff_file):
        st.session_state.staff_df = pd.read_csv(staff_file)
    else:
        prev_df = get_latest_staff_df(year, month)

        if prev_df is not None:
            if "ID" in prev_df.columns:
                prev_df = prev_df.drop(columns=["ID"])

            st.session_state.staff_df = prev_df
            st.session_state.show_carryover_msg = True
        else:
            st.session_state.staff_df = pd.DataFrame({
                "スタッフID": [new_staff_id(), new_staff_id(), new_staff_id()],
                "名前": ["近藤", "石森", "秋吉"],
                "雇用区分": ["社員", "アルバイト", "アルバイト"],
                "勤務優先": ["昼だけ入れる", "昼だけ入れる", "どちらでも"],
                "希望日数(昼)": [4, 3, 2],
                "希望日数(夜)": [0, 0, 2],
                "昼夜連続希望": [True, True, False],
                "昼デシャップ可": [True, True, True],
                "夜デシャップ可": [False, False, False],
            })

    st.session_state.staff_df = sort_staff_df_for_display(st.session_state.staff_df)

    staff_names = make_safe_names(st.session_state.staff_df["名前"].tolist())

    st.session_state.avail_lunch_df = make_empty_availability_df(staff_names)
    st.session_state.avail_dinner_df = make_empty_availability_df(staff_names)

    req_file = get_file_path("req", year, month)

    if os.path.exists(req_file):
        st.session_state.req_df = pd.read_csv(req_file)

        if "区分" not in st.session_state.req_df.columns:
            st.session_state.req_df = pd.DataFrame({"区分": ["LUNCH", "DINNER"]})

        for col in date_columns:
            if col not in st.session_state.req_df.columns:
                is_hol = col in holiday_cols
                st.session_state.req_df[col] = [
                    0 if is_hol else 3,
                    0 if is_hol else 4
                ]

        st.session_state.req_df = st.session_state.req_df[["区分"] + date_columns]
    else:
        st.session_state.req_df = pd.DataFrame({"区分": ["LUNCH", "DINNER"]})
        for i, col in enumerate(date_columns):
            is_hol = is_holiday_list[i]
            st.session_state.req_df[col] = [
                0 if is_hol else 3,
                0 if is_hol else 4
            ]

    st.session_state.saved_ym = current_ym
    st.rerun()


# ==========================================
# 定休日を強制反映
# ==========================================
for col in holiday_cols:
    if "req_df" in st.session_state and col in st.session_state.req_df.columns:
        st.session_state.req_df[col] = 0

    if "avail_lunch_df" in st.session_state and col in st.session_state.avail_lunch_df.columns:
        st.session_state.avail_lunch_df[col] = False

    if "avail_dinner_df" in st.session_state and col in st.session_state.avail_dinner_df.columns:
        st.session_state.avail_dinner_df[col] = False


# ==========================================
# 名前同期
# ==========================================
def sync_staff_names(current_names):
    safe_names = make_safe_names(current_names)

    for target in ["avail_lunch_df", "avail_dinner_df"]:
        current_df = st.session_state.get(
            target,
            make_empty_availability_df(safe_names)
        ).copy()

        if "名前" not in current_df.columns:
            current_df["名前"] = safe_names

        current_df["名前"] = current_df["名前"].astype(str)

        new_df = pd.DataFrame({"名前": safe_names})
        for col in date_columns:
            new_df[col] = False

        merged = pd.merge(
            new_df,
            current_df,
            on="名前",
            how="left",
            suffixes=("_new", "_old")
        )

        final_cols = {"名前": merged["名前"]}

        for col in date_columns:
            old_col = f"{col}_old"
            new_col = f"{col}_new"

            if old_col in merged.columns:
                val = merged[old_col]
            elif col in merged.columns:
                val = merged[col]
            elif new_col in merged.columns:
                val = merged[new_col]
            else:
                val = False

            final_cols[col] = val.fillna(False).astype(bool)

        st.session_state[target] = pd.DataFrame(final_cols)

    st.session_state.avail_lunch_df, st.session_state.avail_dinner_df = enforce_availability_by_priority(
        st.session_state.avail_lunch_df,
        st.session_state.avail_dinner_df,
        st.session_state.staff_df
    )


# ==========================================
# UI 1. スタッフ条件
# ==========================================
st.header("1. アルバイトごとの条件設定")

if st.session_state.get("show_carryover_msg", False):
    st.info(
        "💡 月が切り替わったため、前回のスタッフリストと条件設定を引き継ぎました。"
        "変更・退職・入社がある場合は修正してください。"
        "今月のシフト希望は空の状態にリセットされています。"
    )

st.markdown(
    "社員・アルバイトの区分、勤務の優先、昼夜別の希望日数（週ごと）、D可否を設定します。"
    " **D = デシャップ** です。"
)

st.info(
    "💡 **希望日数について**：ここには**「1週間あたり」**の希望日数を入力してください。"
    "入力された数値と当月の営業日数に合わせて「月間の目標出勤回数」が自動計算されます。"
)

st.markdown(
    "<div class='staff-scroll-note'>画面が狭い場合は、ブラウザを横に広げるか横スクロールして確認してください。</div>",
    unsafe_allow_html=True
)

staff_df = sort_staff_df_for_display(st.session_state.staff_df)

if "add_form_version" not in st.session_state:
    st.session_state.add_form_version = 0

add_form_version = st.session_state.add_form_version


def delete_staff_by_id(staff_id):
    new_df = st.session_state.staff_df[
        st.session_state.staff_df["スタッフID"] != staff_id
    ].copy()

    st.session_state.staff_df = sort_staff_df_for_display(new_df)
    sync_staff_names(st.session_state.staff_df["名前"].tolist())
    st.session_state.staff_df.to_csv(get_file_path("staff", year, month), index=False)
    st.rerun()


updated_rows = []

col_widths = [1.1, 1.2, 1.55, 1.05, 1.05, 0.65, 0.65, 0.75, 0.55]

with st.container(key="staff_scroll_area"):
    header_cols = st.columns(col_widths)

    header_cols[0].markdown("**名前**")
    header_cols[1].markdown("**区分**")
    header_cols[2].markdown("**優先**")
    header_cols[3].markdown("**週希望(昼)**")
    header_cols[4].markdown("**週希望(夜)**")
    header_cols[5].markdown("**昼D**")
    header_cols[6].markdown("**夜D**")
    header_cols[7].markdown("**連続**")
    header_cols[8].markdown("**削除**")

    for _, row in staff_df.iterrows():
        sid = row["スタッフID"]
        c1, c2, c3, c4, c5, c6, c7, c8, c9 = st.columns(col_widths)

        with c1:
            name = st.text_input(
                "名前",
                value=str(row.get("名前", "")),
                key=f"staff_name_{sid}",
                label_visibility="collapsed",
                max_chars=8,
            )

        with c2:
            employment_type = st.selectbox(
                "区分",
                options=["社員", "アルバイト"],
                index=0 if row.get("雇用区分", "アルバイト") == "社員" else 1,
                key=f"staff_type_{sid}",
                label_visibility="collapsed",
            )

        with c3:
            current_priority = row.get("勤務優先", "どちらでも")
            shift_priority = st.selectbox(
                "優先",
                options=PRIORITY_OPTIONS,
                index=PRIORITY_OPTIONS.index(current_priority)
                if current_priority in PRIORITY_OPTIONS
                else 0,
                key=f"staff_priority_{sid}",
                label_visibility="collapsed",
            )

        with c4:
            lunch_default = 0 if shift_priority == "夜だけ入れる" else safe_day_value(row.get("希望日数(昼)", 0))

            desired_lunch_days = day_stepper(
                key=f"staff_lunch_days_{sid}",
                default_value=lunch_default,
                disabled=shift_priority == "夜だけ入れる",
            )

        with c5:
            dinner_default = 0 if shift_priority == "昼だけ入れる" else safe_day_value(row.get("希望日数(夜)", 0))

            desired_dinner_days = day_stepper(
                key=f"staff_dinner_days_{sid}",
                default_value=dinner_default,
                disabled=shift_priority == "昼だけ入れる",
            )

        with c6:
            lunch_deshap = st.checkbox(
                "昼D",
                value=bool(row.get("昼デシャップ可", False)),
                key=f"staff_lunch_deshap_{sid}",
                disabled=shift_priority == "夜だけ入れる",
                label_visibility="collapsed",
            )

        with c7:
            dinner_deshap = st.checkbox(
                "夜D",
                value=bool(row.get("夜デシャップ可", False)),
                key=f"staff_dinner_deshap_{sid}",
                disabled=shift_priority == "昼だけ入れる",
                label_visibility="collapsed",
            )

        with c8:
            continuous = st.checkbox(
                "連続",
                value=bool(row.get("昼夜連続希望", False)),
                key=f"staff_continuous_{sid}",
                label_visibility="collapsed",
            )

        with c9:
            if st.button(
                "❌",
                key=f"delete_staff_{sid}",
                help="このスタッフを削除",
                use_container_width=True,
            ):
                delete_staff_by_id(sid)

        clean_name = str(name).strip()

        if clean_name != "":
            updated_rows.append({
                "スタッフID": sid,
                "名前": clean_name,
                "雇用区分": employment_type,
                "勤務優先": shift_priority,
                "希望日数(昼)": 0 if shift_priority == "夜だけ入れる" else desired_lunch_days,
                "希望日数(夜)": 0 if shift_priority == "昼だけ入れる" else desired_dinner_days,
                "昼夜連続希望": continuous,
                "昼デシャップ可": lunch_deshap if shift_priority != "夜だけ入れる" else False,
                "夜デシャップ可": dinner_deshap if shift_priority != "昼だけ入れる" else False,
            })

    st.markdown("### スタッフ追加")

    add_cols = st.columns(col_widths[:-1])

    with add_cols[0]:
        new_name = st.text_input(
            "追加する名前",
            key=f"new_staff_name_{add_form_version}",
            placeholder="名前",
            label_visibility="collapsed",
            max_chars=8,
        )

    with add_cols[1]:
        new_type = st.selectbox(
            "区分",
            options=["社員", "アルバイト"],
            index=1,
            key=f"new_staff_type_{add_form_version}",
            label_visibility="collapsed",
        )

    with add_cols[2]:
        new_priority = st.selectbox(
            "優先",
            options=PRIORITY_OPTIONS,
            index=0,
            key=f"new_staff_priority_{add_form_version}",
            label_visibility="collapsed",
        )

    with add_cols[3]:
        new_lunch_default = 0 if new_priority == "夜だけ入れる" else 3

        new_lunch_days = day_stepper(
            key=f"new_staff_lunch_days_{add_form_version}",
            default_value=new_lunch_default,
            disabled=new_priority == "夜だけ入れる",
        )

    with add_cols[4]:
        new_dinner_default = 0 if new_priority == "昼だけ入れる" else 0

        new_dinner_days = day_stepper(
            key=f"new_staff_dinner_days_{add_form_version}",
            default_value=new_dinner_default,
            disabled=new_priority == "昼だけ入れる",
        )

    with add_cols[5]:
        new_lunch_deshap = st.checkbox(
            "昼D",
            value=False,
            key=f"new_staff_lunch_deshap_{add_form_version}",
            disabled=new_priority == "夜だけ入れる",
            label_visibility="collapsed",
        )

    with add_cols[6]:
        new_dinner_deshap = st.checkbox(
            "夜D",
            value=False,
            key=f"new_staff_dinner_deshap_{add_form_version}",
            disabled=new_priority == "昼だけ入れる",
            label_visibility="collapsed",
        )

    with add_cols[7]:
        new_continuous = st.checkbox(
            "連続",
            value=False,
            key=f"new_staff_continuous_{add_form_version}",
            label_visibility="collapsed",
        )

st.markdown("<br>", unsafe_allow_html=True)

apply_staff = st.button(
    "✅ スタッフ条件を適用する",
    type="primary",
    use_container_width=True,
)

if apply_staff:
    if new_name.strip():
        updated_rows.append({
            "スタッフID": new_staff_id(),
            "名前": new_name.strip(),
            "雇用区分": new_type,
            "勤務優先": new_priority,
            "希望日数(昼)": 0 if new_priority == "夜だけ入れる" else new_lunch_days,
            "希望日数(夜)": 0 if new_priority == "昼だけ入れる" else new_dinner_days,
            "昼夜連続希望": new_continuous,
            "昼デシャップ可": lunch_deshap if new_priority != "夜だけ入れる" else False,
            "夜デシャップ可": dinner_deshap if new_priority != "昼だけ入れる" else False,
        })

    new_staff_df = sort_staff_df_for_display(pd.DataFrame(updated_rows))

    if new_staff_df.empty:
        st.warning("スタッフが1人も登録されていません。")
    elif not new_staff_df["昼デシャップ可"].any():
        st.warning("昼D可能なスタッフが1人もいません。少なくとも1人は「昼D」にしてください。")
    elif not new_staff_df["夜デシャップ可"].any():
        st.warning("夜D可能なスタッフが1人もいません。少なくとも1人は「夜D」にしてください。")
    else:
        st.session_state.staff_df = new_staff_df
        sync_staff_names(st.session_state.staff_df["名前"].tolist())
        st.session_state.avail_lunch_df, st.session_state.avail_dinner_df = enforce_availability_by_priority(
            st.session_state.avail_lunch_df,
            st.session_state.avail_dinner_df,
            st.session_state.staff_df
        )
        st.session_state.staff_df.to_csv(get_file_path("staff", year, month), index=False)

        st.session_state.add_form_version += 1

        st.success("スタッフ条件を適用しました。")
        st.rerun()

st.caption("補足：D = デシャップ、連続 = 昼夜連続勤務を許可。")
st.divider()


# ==========================================
# UI 2. 必要人数設定 (横スクロール対応版)
# ==========================================
st.header("2. 必要人数設定")

st.caption(
    "日付ごとにランチ・ディナーの必要人数を − / + ボタンで変更できます。"
    "横に長い場合は、この表だけ横スクロールできます。"
)

current_req = make_req_df_from_session()

def get_req_value(req_df, shift, col):
    vals = req_df.loc[req_df["区分"] == shift, col].values
    if len(vals) == 0 or pd.isna(vals[0]):
        return 0
    return int(vals[0])

def init_req_state_from_df(req_df):
    for shift in ["LUNCH", "DINNER"]:
        for col in date_columns:
            key = f"req_value_{shift}_{col}_{year}_{month}"
            if key not in st.session_state:
                st.session_state[key] = get_req_value(req_df, shift, col)
            if col in holiday_cols:
                st.session_state[key] = 0

def safe_key_text(text):
    return re.sub(r"[^0-9a-zA-Z_]", "_", str(text))

def req_value_box(value, disabled=False):
    disabled_class = " day-stepper-value-disabled" if disabled else ""
    label = "定休" if disabled else str(value)

    st.markdown(
        f"<div class='req-value-box{disabled_class}'>{label}</div>",
        unsafe_allow_html=True,
    )

def change_req_val(key, delta):
    """
    コールバックで状態を更新し、2重rerunによるラグを防止する
    """
    current = int(st.session_state.get(key, 0))
    st.session_state[key] = max(0, min(20, current + delta))

def req_minus_plus_buttons(shift, col):
    key = f"req_value_{shift}_{col}_{year}_{month}"
    is_holiday = col in holiday_cols

    if key not in st.session_state:
        st.session_state[key] = 0

    # 定休日の場合は、レイアウト崩れを防ぐため「無効化されたボタン」を描画する
    if is_holiday:
        st.session_state[key] = 0
        current = 0
        disabled_minus = True
        disabled_plus = True
    else:
        current = int(st.session_state.get(key, 0))
        disabled_minus = current <= 0
        disabled_plus = current >= 20

    safe_col = safe_key_text(col)
    pair_key = f"req_btn_pair_{shift}_{safe_col}_{year}_{month}"

    with st.container(key=pair_key):
        minus_col, plus_col = st.columns([1, 1], gap="small")

        with minus_col:
            st.button(
                "−",
                key=f"{key}_minus",
                disabled=disabled_minus,
                use_container_width=True,
                on_click=change_req_val,
                args=(key, -1)
            )

        with plus_col:
            st.button(
                "+",
                key=f"{key}_plus",
                disabled=disabled_plus,
                use_container_width=True,
                on_click=change_req_val,
                args=(key, 1)
            )

    return int(st.session_state.get(key, 0))

init_req_state_from_df(current_req)

req_rows = {
    "LUNCH": {"区分": "LUNCH"},
    "DINNER": {"区分": "DINNER"},
}

req_label_width = 105
req_day_width = 116
req_table_width = req_label_width + req_day_width * len(date_columns)

st.markdown(
    f"""
    <style>
    /* 必要人数設定だけ横スクロール */
    .st-key-req_scroll_area {{
        width: 100%;
        overflow-x: auto;
        overflow-y: hidden;
        padding-bottom: 0.9rem;
    }}

    /* スクロールエリア直下の要素幅を確実に確保 */
    .st-key-req_scroll_area > div {{
        width: max-content !important;
        min-width: {req_table_width}px !important;
    }}

    /* 大枠の行 (stHorizontalBlock) を横並び固定し、縮まないようにする */
    .st-key-req_scroll_area div[data-testid="stHorizontalBlock"] {{
        flex-wrap: nowrap !important;
        width: max-content !important;
        min-width: {req_table_width}px !important;
        gap: 0.35rem !important;
    }}

    /* 大枠のカラム (日付ごとの列) の幅固定 */
    .st-key-req_scroll_area div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {{
        flex: 0 0 {req_day_width}px !important;
        width: {req_day_width}px !important;
        min-width: {req_day_width}px !important;
        max-width: {req_day_width}px !important;
    }}

    /* 1番左のラベル列の幅固定 */
    .st-key-req_scroll_area div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:first-child {{
        flex: 0 0 {req_label_width}px !important;
        width: {req_label_width}px !important;
        min-width: {req_label_width}px !important;
        max-width: {req_label_width}px !important;
    }}

    /* --- ボタンペア (内側のカラム) の固定を解除して上書き --- */
    .st-key-req_scroll_area [class*="st-key-req_btn_pair_"] div[data-testid="stHorizontalBlock"] {{
        width: 100% !important;
        min-width: 0 !important;
        gap: 0.2rem !important;
        flex-wrap: nowrap !important;
    }}
    .st-key-req_scroll_area [class*="st-key-req_btn_pair_"] div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {{
        flex: 1 1 0 !important;
        width: auto !important;
        min-width: 0 !important;
        max-width: none !important;
    }}

    .req-date-label {{
        height: 2.4rem;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        color: #30323d;
        white-space: nowrap;
    }}

    .req-row-label {{
        height: 2.8rem;
        display: flex;
        align-items: center;
        font-weight: 800;
        color: #30323d;
        white-space: nowrap;
        font-size: 1rem;
    }}

    .req-value-box {{
        height: 2.8rem;
        border-radius: 0.55rem;
        background-color: #f0f2f6;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 800;
        color: #30323d;
        font-size: 1.05rem;
        white-space: nowrap;
    }}

    .st-key-req_scroll_area .day-stepper-value-disabled,
    .st-key-req_scroll_area .req-value-box.day-stepper-value-disabled {{
        color: #a0a4ad;
        background-color: #e8eaef;
    }}

    /* ボタンそのものの見た目 */
    .st-key-req_scroll_area div[data-testid="stButton"] button {{
        height: 2.8rem;
        min-height: 2.8rem;
        padding: 0 !important;
        border-radius: 0.55rem;
        font-weight: 800;
        font-size: 1.05rem;
        line-height: 1;
        display: flex;
        align-items: center;
        justify-content: center;
    }}

    .st-key-req_scroll_area div[data-testid="stButton"] button p {{
        margin: 0 !important;
        line-height: 1 !important;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

with st.container(key="req_scroll_area"):

    # 1行目：日付
    date_row_cols = st.columns([1] * (len(date_columns) + 1))
    with date_row_cols[0]:
        st.markdown("<div class='req-date-label'>日付</div>", unsafe_allow_html=True)
    for idx, col in enumerate(date_columns):
        with date_row_cols[idx + 1]:
            st.markdown(f"<div class='req-date-label'>{col}</div>", unsafe_allow_html=True)

    # 2行目：ランチ必要人数
    lunch_value_cols = st.columns([1] * (len(date_columns) + 1))
    with lunch_value_cols[0]:
        st.markdown("<div class='req-row-label'>☀️ ランチ</div>", unsafe_allow_html=True)
    for idx, col in enumerate(date_columns):
        key = f"req_value_LUNCH_{col}_{year}_{month}"
        is_holiday = col in holiday_cols
        value = 0 if is_holiday else int(st.session_state.get(key, 0))
        with lunch_value_cols[idx + 1]:
            req_value_box(value, disabled=is_holiday)

    # 3行目：ランチ +/- ボタン
    lunch_button_cols = st.columns([1] * (len(date_columns) + 1))
    with lunch_button_cols[0]:
        st.markdown("")
    for idx, col in enumerate(date_columns):
        with lunch_button_cols[idx + 1]:
            value = req_minus_plus_buttons("LUNCH", col)
            req_rows["LUNCH"][col] = value

    # 4行目：ディナー必要人数
    dinner_value_cols = st.columns([1] * (len(date_columns) + 1))
    with dinner_value_cols[0]:
        st.markdown("<div class='req-row-label'>🌙 ディナー</div>", unsafe_allow_html=True)
    for idx, col in enumerate(date_columns):
        key = f"req_value_DINNER_{col}_{year}_{month}"
        is_holiday = col in holiday_cols
        value = 0 if is_holiday else int(st.session_state.get(key, 0))
        with dinner_value_cols[idx + 1]:
            req_value_box(value, disabled=is_holiday)

    # 5行目：ディナー +/- ボタン
    dinner_button_cols = st.columns([1] * (len(date_columns) + 1))
    with dinner_button_cols[0]:
        st.markdown("")
    for idx, col in enumerate(date_columns):
        with dinner_button_cols[idx + 1]:
            value = req_minus_plus_buttons("DINNER", col)
            req_rows["DINNER"][col] = value

# 念のため、全日付を補完
for col in date_columns:
    for shift in ["LUNCH", "DINNER"]:
        key = f"req_value_{shift}_{col}_{year}_{month}"
        req_rows[shift][col] = 0 if col in holiday_cols else int(st.session_state.get(key, 0))

edited_req = pd.DataFrame([req_rows["LUNCH"], req_rows["DINNER"]])
edited_req = edited_req[["区分"] + date_columns]

st.session_state.req_df = edited_req

apply_req = st.button(
    "✅ 必要人数を適用する",
    type="primary",
    use_container_width=True,
)

if apply_req:
    st.session_state.req_df = edited_req
    edited_req.to_csv(get_file_path("req", year, month), index=False)
    st.success("必要人数を適用しました。")
    st.rerun()

st.divider()


# ==========================================
# UI 3. シフト希望入力
# ==========================================
st.header("3. シフト希望入力")

st.caption(
    "初期状態ではシフト希望は空です。"
    "テストしたい場合は、下のボタンを押すと希望昼・希望夜に合わせて定休日以外にランダム生成します。"
)

btn_col1, btn_col2 = st.columns([1, 1])

with btn_col1:
    if st.button(
        "🎲 テスト用：シフト希望をランダム生成",
        help="希望昼・希望夜に合わせて、定休日以外の枠にランダムでチェックを入れます",
        use_container_width=True
    ):
        staff_df = sort_staff_df_for_display(st.session_state.staff_df)

        lunch_df, dinner_df = generate_random_availability_matching_desires(staff_df)

        st.session_state.avail_lunch_df = lunch_df
        st.session_state.avail_dinner_df = dinner_df

        st.rerun()

with btn_col2:
    if st.button(
        "🧹 シフト希望をすべてクリア",
        help="入力されているシフト希望をすべて空、つまりチェックなしに戻します",
        use_container_width=True
    ):
        current_staff_names = make_safe_names(st.session_state.staff_df["名前"].tolist())

        st.session_state.avail_lunch_df = make_empty_availability_df(current_staff_names)
        st.session_state.avail_dinner_df = make_empty_availability_df(current_staff_names)

        st.rerun()

st.session_state.avail_lunch_df, st.session_state.avail_dinner_df = enforce_availability_by_priority(
    st.session_state.avail_lunch_df,
    st.session_state.avail_dinner_df,
    st.session_state.staff_df
)

with st.container(key="data_editor_scroll_area"):
    st.subheader("☀️ LUNCH")

    edited_lunch = st.data_editor(
        st.session_state.avail_lunch_df,
        use_container_width=False,
        hide_index=True,
        disabled=["名前"] + holiday_cols,
        key="lunch_editor"
    )

    st.subheader("🌙 DINNER")

    edited_dinner = st.data_editor(
        st.session_state.avail_dinner_df,
        use_container_width=False,
        hide_index=True,
        disabled=["名前"] + holiday_cols,
        key="dinner_editor"
    )

# data_editorでの手動編集結果を正しくsession_stateに反映させる
edited_lunch, edited_dinner = enforce_availability_by_priority(
    edited_lunch,
    edited_dinner,
    st.session_state.staff_df
)

st.session_state.avail_lunch_df = edited_lunch
st.session_state.avail_dinner_df = edited_dinner


# ==========================================
# オートセーブ
# ==========================================
st.session_state.staff_df.to_csv(get_file_path("staff", year, month), index=False)
edited_req.to_csv(get_file_path("req", year, month), index=False)
edited_lunch.to_csv(get_file_path("lunch", year, month), index=False)
edited_dinner.to_csv(get_file_path("dinner", year, month), index=False)


# ==========================================
# 最適化
# ==========================================
st.divider()
st.markdown("<br>", unsafe_allow_html=True)

col_spacer1, col_btn, col_spacer2 = st.columns([1, 2, 1])

with col_btn:
    submit_btn = st.button(
        "🚀 このデータでシフトを作成する",
        use_container_width=True,
        type="primary"
    )

if submit_btn:
    with st.spinner("最適なシフトを計算中..."):

        staff_df = sort_staff_df_for_display(st.session_state.staff_df)

        edited_lunch, edited_dinner = enforce_availability_by_priority(
            edited_lunch,
            edited_dinner,
            staff_df
        )

        staff_names = make_safe_names(staff_df["名前"].tolist())
        shifts = ["LUNCH", "DINNER"]

        if len(staff_names) == 0:
            st.error("スタッフが登録されていません。先にスタッフを追加してください。")
            st.stop()

        if len(staff_names) != len(set(staff_names)):
            st.error("同じ名前のスタッフがいます。名前は重複しないようにしてください。")
            st.stop()

        if not staff_df["昼デシャップ可"].any():
            st.error("昼D可能なスタッフが1人もいません。少なくとも1人は「昼D」にしてください。")
            st.stop()

        if not staff_df["夜デシャップ可"].any():
            st.error("夜D可能なスタッフが1人もいません。少なくとも1人は「夜D」にしてください。")
            st.stop()

        if not (staff_df["雇用区分"] == "社員").any():
            st.error("社員が1人も登録されていません。LUNCH / DINNER には社員が最低1人必要です。")
            st.stop()

        staff_info = {}

        for _, row in staff_df.iterrows():
            name = str(row["名前"]).strip()
            priority = row["勤務優先"]

            staff_info[name] = {
                "雇用区分": row["雇用区分"],
                "勤務優先": priority,
                "許可シフト": allowed_shifts_from_priority(priority),
                "希望日数(昼)": float(row["希望日数(昼)"]),
                "希望日数(夜)": float(row["希望日数(夜)"]),
                "昼夜連続希望": bool(row["昼夜連続希望"]),
                "昼デシャップ可": bool(row["昼デシャップ可"]),
                "夜デシャップ可": bool(row["夜デシャップ可"]),
            }

        requested_availability = {}
        hard_availability = {}

        for i in staff_names:
            for j in date_columns:
                for k in shifts:
                    if j in holiday_cols:
                        requested_availability[(i, j, k)] = False
                        hard_availability[(i, j, k)] = False
                        continue

                    if k not in staff_info[i]["許可シフト"]:
                        requested_availability[(i, j, k)] = False
                        hard_availability[(i, j, k)] = False
                        continue

                    if k == "LUNCH":
                        avail_row = edited_lunch[edited_lunch["名前"].astype(str) == i]
                    else:
                        avail_row = edited_dinner[edited_dinner["名前"].astype(str) == i]

                    requested = (
                        not avail_row.empty
                        and j in avail_row.columns
                        and bool(avail_row[j].values[0])
                    )

                    requested_availability[(i, j, k)] = requested

                    if staff_info[i]["雇用区分"] == "社員":
                        hard_availability[(i, j, k)] = True
                    else:
                        hard_availability[(i, j, k)] = requested

        prob = pulp.LpProblem("Shift_Scheduling", pulp.LpMinimize)

        x = pulp.LpVariable.dicts("x", (staff_names, date_columns, shifts), cat="Binary")
        z = pulp.LpVariable.dicts("z_deshap", (staff_names, date_columns, shifts), cat="Binary")
        shortage = pulp.LpVariable.dicts("shortage", (date_columns, shifts), lowBound=0, cat="Integer")
        deshap_shortage = pulp.LpVariable.dicts("deshap_shortage", (date_columns, shifts), lowBound=0, cat="Integer")
        employee_shortage = pulp.LpVariable.dicts("employee_shortage", (date_columns, shifts), lowBound=0, cat="Integer")
        employee_unpreferred = pulp.LpVariable.dicts("employee_unpreferred", (staff_names, date_columns, shifts), cat="Binary")
        y = pulp.LpVariable.dicts("y", (staff_names, date_columns), cat="Binary")
        under = pulp.LpVariable.dicts("under", (staff_names, shifts), lowBound=0, cat="Continuous")
        over = pulp.LpVariable.dicts("over", (staff_names, shifts), lowBound=0, cat="Continuous")

        priority_bonus_terms = []

        for i in staff_names:
            for j in date_columns:
                priority = staff_info[i]["勤務優先"]

                if priority == "昼優先":
                    priority_bonus_terms.append(x[i][j]["LUNCH"] * 4)
                elif priority == "夜優先":
                    priority_bonus_terms.append(x[i][j]["DINNER"] * 4)

        prob += (
            pulp.lpSum([
                shortage[j][k] * 1200
                for j in date_columns
                for k in shifts
            ])
            +
            pulp.lpSum([
                deshap_shortage[j][k] * 1000
                for j in date_columns
                for k in shifts
            ])
            +
            pulp.lpSum([
                employee_shortage[j][k] * 1000
                for j in date_columns
                for k in shifts
            ])
            +
            pulp.lpSum([
                employee_unpreferred[i][j][k] * 15
                for i in staff_names
                for j in date_columns
                for k in shifts
                if staff_info[i]["雇用区分"] == "社員"
            ])
            +
            pulp.lpSum([
                under[i][k] * (20 if staff_info[i]["雇用区分"] == "社員" else 3)
                + over[i][k] * (8 if staff_info[i]["雇用区分"] == "社員" else 1)
                for i in staff_names
                for k in shifts
            ])
            -
            pulp.lpSum([
                x[i][j][k] * (2 if staff_info[i]["雇用区分"] == "社員" else 0)
                for i in staff_names
                for j in date_columns
                for k in shifts
            ])
            -
            pulp.lpSum(priority_bonus_terms)
        )

        for j in date_columns:
            req_l = int(edited_req.loc[edited_req["区分"] == "LUNCH", j].values[0])
            req_d = int(edited_req.loc[edited_req["区分"] == "DINNER", j].values[0])

            req_by_shift = {
                "LUNCH": req_l,
                "DINNER": req_d
            }

            for k in shifts:
                req = req_by_shift[k]

                prob += (
                    pulp.lpSum([x[i][j][k] for i in staff_names])
                    + shortage[j][k]
                    == req
                )

                if req > 0:
                    prob += (
                        pulp.lpSum([z[i][j][k] for i in staff_names])
                        + deshap_shortage[j][k]
                        == 1
                    )

                    employee_candidates = [
                        i for i in staff_names
                        if staff_info[i]["雇用区分"] == "社員"
                        and hard_availability[(i, j, k)]
                    ]

                    prob += (
                        pulp.lpSum([x[i][j][k] for i in employee_candidates])
                        + employee_shortage[j][k]
                        >= 1
                    )
                else:
                    prob += pulp.lpSum([z[i][j][k] for i in staff_names]) == 0
                    prob += deshap_shortage[j][k] == 0
                    prob += employee_shortage[j][k] == 0

        for i in staff_names:
            continuous_ok = staff_info[i]["昼夜連続希望"]

            monthly_target_lunch = calc_monthly_target_from_weekly(
                staff_info[i]["希望日数(昼)"]
            )
            monthly_target_dinner = calc_monthly_target_from_weekly(
                staff_info[i]["希望日数(夜)"]
            )

            prob += (
                pulp.lpSum([x[i][j]["LUNCH"] for j in date_columns])
                + under[i]["LUNCH"]
                - over[i]["LUNCH"]
                == monthly_target_lunch
            )

            prob += (
                pulp.lpSum([x[i][j]["DINNER"] for j in date_columns])
                + under[i]["DINNER"]
                - over[i]["DINNER"]
                == monthly_target_dinner
            )

            for j in date_columns:
                prob += x[i][j]["LUNCH"] <= y[i][j]
                prob += x[i][j]["DINNER"] <= y[i][j]
                prob += y[i][j] <= x[i][j]["LUNCH"] + x[i][j]["DINNER"]

                if not continuous_ok:
                    prob += x[i][j]["LUNCH"] + x[i][j]["DINNER"] <= 1

                for k in shifts:
                    if not hard_availability[(i, j, k)]:
                        prob += x[i][j][k] == 0
                        prob += z[i][j][k] == 0

                    if staff_info[i]["雇用区分"] == "社員":
                        if not requested_availability[(i, j, k)]:
                            prob += employee_unpreferred[i][j][k] >= x[i][j][k]
                        else:
                            prob += employee_unpreferred[i][j][k] == 0
                    else:
                        prob += employee_unpreferred[i][j][k] == 0

                prob += z[i][j]["LUNCH"] <= x[i][j]["LUNCH"]
                prob += z[i][j]["DINNER"] <= x[i][j]["DINNER"]

                if not staff_info[i]["昼デシャップ可"]:
                    prob += z[i][j]["LUNCH"] == 0

                if not staff_info[i]["夜デシャップ可"]:
                    prob += z[i][j]["DINNER"] == 0

        status = prob.solve(pulp.PULP_CBC_CMD(msg=False))
        solver_status = pulp.LpStatus[status]

        if solver_status == "Optimal":
            total_shortage = sum(shortage[j][k].value() for j in date_columns for k in shifts)
            total_deshap_shortage = sum(deshap_shortage[j][k].value() for j in date_columns for k in shifts)
            total_employee_shortage = sum(employee_shortage[j][k].value() for j in date_columns for k in shifts)

            violations = []

            for i in staff_names:
                priority = staff_info[i]["勤務優先"]
                allowed_shifts = staff_info[i]["許可シフト"]

                for j in date_columns:
                    for k in shifts:
                        assigned = x[i][j][k].value() or 0
                        d_assigned = z[i][j][k].value() or 0

                        if k not in allowed_shifts and assigned > 0.5:
                            violations.append({
                                "名前": i,
                                "日付": j,
                                "シフト": display_shift_name(k),
                                "違反内容": f"{priority}なのに{display_shift_name(k)}に割り当て"
                            })

                        if k not in allowed_shifts and d_assigned > 0.5:
                            violations.append({
                                "名前": i,
                                "日付": j,
                                "シフト": display_shift_name(k),
                                "違反内容": f"{priority}なのに{display_shift_name(k)}のD担当"
                            })

                        if d_assigned > 0.5 and assigned <= 0.5:
                            violations.append({
                                "名前": i,
                                "日付": j,
                                "シフト": display_shift_name(k),
                                "違反内容": "D担当なのに通常勤務に入っていない"
                            })

            if violations:
                st.error("🚨 制約違反が検出されました。以下を確認してください。")
                st.dataframe(pd.DataFrame(violations), hide_index=True, use_container_width=True)
            elif total_shortage == 0 and total_deshap_shortage == 0 and total_employee_shortage == 0:
                st.success("✨ すべての条件を満たすシフトの作成に成功しました！")
            else:
                st.warning("⚠️ 可能な限りのシフトを作成しましたが、不足している枠があります。")

                error_cols = st.columns(4)
                col_idx = 0

                for j in date_columns:
                    for k in shifts:
                        staff_val = shortage[j][k].value()
                        d_val = deshap_shortage[j][k].value()
                        employee_val = employee_shortage[j][k].value()
                        shift_label = display_shift_name(k)

                        if staff_val and staff_val > 0:
                            error_cols[col_idx % 4].error(
                                f"**{j} {shift_label}**: 人数が{int(staff_val)}人不足"
                            )
                            col_idx += 1

                        if d_val and d_val > 0:
                            error_cols[col_idx % 4].error(
                                f"**{j} {shift_label}**: Dが不足"
                            )
                            col_idx += 1

                        if employee_val and employee_val > 0:
                            employee_candidates = [
                                i for i in staff_names
                                if staff_info[i]["雇用区分"] == "社員"
                                and hard_availability[(i, j, k)]
                            ]

                            if employee_candidates:
                                error_message = f"**{j} {shift_label}**: 社員が不足"
                            else:
                                error_message = f"**{j} {shift_label}**: 勤務可能な社員がいません"

                            error_cols[col_idx % 4].error(error_message)
                            col_idx += 1

            st.subheader("📊 スタッフ別 出勤日数サマリー")

            summary_data = []

            for i in staff_names:
                monthly_target_lunch = calc_monthly_target_from_weekly(staff_info[i]["希望日数(昼)"])
                monthly_target_dinner = calc_monthly_target_from_weekly(staff_info[i]["希望日数(夜)"])

                assigned_days = sum(y[i][j].value() for j in date_columns)
                assigned_lunch = sum(x[i][j]["LUNCH"].value() for j in date_columns)
                assigned_dinner = sum(x[i][j]["DINNER"].value() for j in date_columns)

                lunch_deshap_count = sum(z[i][j]["LUNCH"].value() for j in date_columns)
                dinner_deshap_count = sum(z[i][j]["DINNER"].value() for j in date_columns)

                employee_unpreferred_lunch = sum(
                    employee_unpreferred[i][j]["LUNCH"].value()
                    for j in date_columns
                    if staff_info[i]["雇用区分"] == "社員"
                )
                employee_unpreferred_dinner = sum(
                    employee_unpreferred[i][j]["DINNER"].value()
                    for j in date_columns
                    if staff_info[i]["雇用区分"] == "社員"
                )

                # 希望達成率の計算
                target_total = monthly_target_lunch + monthly_target_dinner
                assigned_total = assigned_lunch + assigned_dinner

                if target_total > 0:
                    rate = int(round((assigned_total / target_total) * 100, 0))
                    rate_str = f"{rate}%"
                else:
                    rate_str = "-" if assigned_total == 0 else "超過"

                summary_data.append({
                    "名前": i,
                    "区分": staff_info[i]["雇用区分"],
                    "優先": staff_info[i]["勤務優先"],
                    "月間希望(昼)": monthly_target_lunch,
                    "月間希望(夜)": monthly_target_dinner,
                    "出勤日数": int(assigned_days),
                    "割当(昼)": int(assigned_lunch),
                    "割当(夜)": int(assigned_dinner),
                    "昼D": int(lunch_deshap_count),
                    "夜D": int(dinner_deshap_count),
                    "社員希望外昼": int(employee_unpreferred_lunch),
                    "社員希望外夜": int(employee_unpreferred_dinner),
                    "希望達成率": rate_str,
                })

            st.dataframe(pd.DataFrame(summary_data), hide_index=True, use_container_width=True)

            req_l_row = {"名前": "【必要人数】"}
            req_d_row = {"名前": "【必要人数】"}

            for j in date_columns:
                lunch_req_value = edited_req.loc[edited_req["区分"] == "LUNCH", j].values[0]
                dinner_req_value = edited_req.loc[edited_req["区分"] == "DINNER", j].values[0]

                req_l_row[j] = f"{int(lunch_req_value)}人"
                req_d_row[j] = f"{int(dinner_req_value)}人"

            lunch_results = [req_l_row]
            dinner_results = [req_d_row]

            for i in staff_names:
                l_row = {"名前": i}
                d_row = {"名前": i}

                for j in date_columns:
                    if z[i][j]["LUNCH"].value() > 0.5:
                        l_row[j] = "🔴"
                    elif x[i][j]["LUNCH"].value() > 0.5:
                        l_row[j] = "◯"
                    else:
                        l_row[j] = ""

                    if z[i][j]["DINNER"].value() > 0.5:
                        d_row[j] = "🔴"
                    elif x[i][j]["DINNER"].value() > 0.5:
                        d_row[j] = "◯"
                    else:
                        d_row[j] = ""

                lunch_results.append(l_row)
                dinner_results.append(d_row)

            res_lunch = pd.DataFrame(lunch_results)
            res_dinner = pd.DataFrame(dinner_results)

            st.subheader("☀️ 完成した LUNCH シフト")
            st.caption("🔴 = D担当（デシャップ）、◯ = 通常勤務")
            st.dataframe(res_lunch, hide_index=True, use_container_width=True)

            st.subheader("🌙 完成した DINNER シフト")
            st.caption("🔴 = D担当（デシャップ）、◯ = 通常勤務")
            st.dataframe(res_dinner, hide_index=True, use_container_width=True)

        else:
            st.error(f"⚠️ シフトが作成できませんでした。ソルバー状態: {solver_status}")

            if solver_status == "Infeasible":
                st.warning(
                    "条件同士が衝突している可能性があります。"
                    "特に、社員必須・D必須・昼夜連続不可・勤務希望の組み合わせを確認してください。"
                )