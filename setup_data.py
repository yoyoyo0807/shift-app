import pandas as pd
import os
import calendar

# 保存先フォルダ
SAVE_DIR = "shift_data"
os.makedirs(SAVE_DIR, exist_ok=True)

year = 2026
month = 5
weekdays = ["月", "火", "水", "木", "金", "土", "日"]

# カラム名の生成 (1(金), 2(土)...)
_, num_days = calendar.monthrange(year, month)
date_columns = [f"{d}({weekdays[calendar.weekday(year, month, d)]})" for d in range(1, num_days + 1)]

# === 1. スタッフ情報 ===
staff_names = [
    "彩乃", "近藤", "富山", "石森", "秋吉", "横田", "小野", 
    "佐藤", "小林", "天野", "谷本", "及川", "湯屋", "箕浦"
]

# 希望日数(週)はシフトの埋まり具合から大まかに推測
weekly_reqs = [4, 4, 2, 2, 2, 3, 1, 2, 2, 3, 2, 5, 5, 2]

staff_df = pd.DataFrame({
    "名前": staff_names,
    "希望日数(週)": weekly_reqs,
    "昼夜連続希望": [True] * len(staff_names) # テストのため全員Trueに設定
})
staff_df.to_csv(os.path.join(SAVE_DIR, "staff.csv"), index=False)

# === 2. シフト希望データ (画像からの文字起こし) ===
# 該当する日にちにTrueを入れるためのリスト
lunch_active = {
    "彩乃": [1,3,4,6,7,8,10,11,13,14,15,16,17,21,22,24,25,27,28,29],
    "近藤": [1,2,3,6,7,8,10,11,13,14,15,16,18,20,21,23,24,28,29,30],
    "富山": [13,16,23,27,31],
    "石森": [2,6,9,23],
    "秋吉": [1,2,11,18,22,25],
    "横田": [4,6,9,17,20,28],
    "小野": [3,4,9,13],
    "佐藤": [2,4,10],
    "小林": [23,30],
    "天野": [2,3,8,11,17,18,24,30,31],
    "谷本": [8,10,11,18],
    "及川": [],
    "湯屋": [2,6,7,8,9,14,15,16,17,18,20,21,22,23,24,28,29,30,31],
    "箕浦": []
}

dinner_active = {
    "彩乃": [],
    "近藤": [2,16],
    "富山": [10,13,18,23,29,31],
    "石森": [3,4,10,16,17,22,24,30],
    "秋吉": [],
    "横田": [1,2,6,11,13,17,22,25,27,31],
    "小野": [9],
    "佐藤": [14,15,22,29],
    "小林": [1,8,10,15,17,24,30,31],
    "天野": [3,6,7,9,11,20,24,25,27,31],
    "谷本": [7,8,13,16,20,21,27,28],
    "及川": [1,2,3,4,6,7,8,9,10,13,14,15,16,17,18,20,21,22,23,24,27,28,29,30,31],
    "湯屋": [1,2,3,4,6,7,8,9,10,11,14,15,16,17,18,20,21,22,23,24,25,28,29,30,31],
    "箕浦": [2,3,4,6,9,11,18,23,25,30]
}

def create_shift_df(active_dict):
    df = pd.DataFrame({"名前": staff_names})
    for i, col in enumerate(date_columns):
        day_num = i + 1
        df[col] = [day_num in active_dict.get(name, []) for name in staff_names]
    return df

lunch_df = create_shift_df(lunch_active)
dinner_df = create_shift_df(dinner_active)

lunch_df.to_csv(os.path.join(SAVE_DIR, f"lunch_{year}_{month}.csv"), index=False)
dinner_df.to_csv(os.path.join(SAVE_DIR, f"dinner_{year}_{month}.csv"), index=False)

# === 3. 必要人数設定 ===
# ひとまずランチ2名、ディナー2名を基本に、火曜日(5, 12, 19, 26)のうち、祝日の5日以外を0にする
req_df = pd.DataFrame({"区分": ["LUNCH", "DINNER"]})
for i, col in enumerate(date_columns):
    day_num = i + 1
    req = 0 if day_num in [12, 19, 26] else 2
    req_df[col] = [req, req]

req_df.to_csv(os.path.join(SAVE_DIR, f"req_{year}_{month}.csv"), index=False)

print(f"✅ {year}年{month}月のテストデータの作成が完了しました！")