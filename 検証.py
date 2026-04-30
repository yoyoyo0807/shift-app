import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.metrics import mean_absolute_error, r2_score

# ==========================================
# 1. 渋谷区を模した疑似空間データ(1km四方)の生成
# ==========================================
np.random.seed(42)
data = []
# 10x10のメッシュ (1区画100m四方)
for x in range(10):
    for y in range(10):
        # 中心座標(5, 5)を「渋谷駅」と仮定し、距離を計算
        dist_to_station = np.sqrt((x - 5)**2 + (y - 5)**2)
        
        # 10年前のデータ（ランダムに生成しつつ、駅近ほど容積率が高い傾向）
        age_10yr = np.random.randint(5, 50) # 築年数(5〜50年)
        far_10yr = 200 + (10 - dist_to_station) * 30 + np.random.randint(-50, 50) # 10年前の容積率
        
        # シミュレーション上の「現実の現在（正解データ）」の生成
        # ロジック: 築35年以上 ＆ 駅からの距離が近いと「再開発」が起き、容積率が爆増する
        current_far = far_10yr
        if age_10yr >= 35 and dist_to_station <= 4.0:
            current_far = 600 + np.random.randint(0, 300) # タワマン・大型ビル化
        else:
            current_far += np.random.randint(0, 50) # 通常の微増
            
        data.append({
            'x_coord': x,
            'y_coord': y,
            'dist_to_station': round(dist_to_station, 2),
            'age_10yr': age_10yr,
            'far_10yr': round(far_10yr, 1),
            'current_far': round(current_far, 1) # 予測ターゲット
        })

df = pd.DataFrame(data)

# 周辺環境(コンテキスト)の特徴量を追加：隣接メッシュの10年前の平均容積率
def get_neighbor_avg_far(row, df):
    neighbors = df[
        (df['x_coord'] >= row['x_coord'] - 1) & (df['x_coord'] <= row['x_coord'] + 1) &
        (df['y_coord'] >= row['y_coord'] - 1) & (df['y_coord'] <= row['y_coord'] + 1) &
        ~((df['x_coord'] == row['x_coord']) & (df['y_coord'] == row['y_coord']))
    ]
    return neighbors['far_10yr'].mean()

df['neighbor_avg_far_10yr'] = df.apply(lambda row: get_neighbor_avg_far(row, df), axis=1)

# ==========================================
# 2. 空間ホールドアウト（特定メッシュを隠して予測）
# ==========================================
# ターゲット区画: 渋谷駅近くの「再開発が起きたはずのメッシュ(x:4, y:5)」を隠す
target_x, target_y = 4, 5
target_mesh = df[(df['x_coord'] == target_x) & (df['y_coord'] == target_y)]

# 学習データ: ターゲット区画「以外」の99個のメッシュ
train_data = df[~((df['x_coord'] == target_x) & (df['y_coord'] == target_y))]

# 特徴量(X)とターゲット(y)
features = ['dist_to_station', 'age_10yr', 'far_10yr', 'neighbor_avg_far_10yr']
X_train = train_data[features]
y_train = train_data['current_far']
X_test = target_mesh[features]
y_true = target_mesh['current_far'].values[0]

# ==========================================
# 3. XGBoostモデルの学習と予測
# ==========================================
print("--- AI都市予測バックテスト ---")
print(f"学習データ数: {len(X_train)}メッシュ")

# モデルの定義と学習
model = xgb.XGBRegressor(objective='reg:squarederror', n_estimators=100, max_depth=3, learning_rate=0.1)
model.fit(X_train, y_train)

# マスクされたメッシュの現在（10年後）の容積率を予測
y_pred = model.predict(X_test)[0]

# ==========================================
# 4. 結果の出力
# ==========================================
print("\n【マスクされたターゲット区画 (x:4, y:5) の評価】")
print(f"・10年前の状況: 築 {target_mesh['age_10yr'].values[0]} 年, 容積率 {target_mesh['far_10yr'].values[0]}%")
print(f"・駅からの距離: {target_mesh['dist_to_station'].values[0]} メッシュ")
print("-" * 30)
print(f"🤖 AIの予測値 (現在の容積率) : {y_pred:.1f}%")
print(f"🏢 現実の正解 (現在の容積率) : {y_true:.1f}%")
print("-" * 30)

# 予測誤差の計算
error = abs(y_pred - y_true)
accuracy_rough = max(0, 100 - (error / y_true * 100))
print(f"👉 予測誤差: {error:.1f}pt")
print(f"👉 精度(Accuracy): 約 {accuracy_rough:.1f}%")

# 特徴量重要度（AIが何を重視して予測したか）
print("\n【AIの判断基準 (特徴量重要度)】")
importance = model.feature_importances_
for col, score in zip(features, importance):
    print(f"・{col}: {score*100:.1f}%")