import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.cluster import KMeans

# 学習用サンプルデータ（4カテゴリ × 複数アイテム）
TRAINING_DATA = [
    # 0: ガジェット・精密機器系
    ("レトロなフィルムカメラ 動作確認済み レンズ美品", 12800),
    ("ワイヤレスノイズキャンセリングヘッドホン Bluetooth 充電ケーブル付属", 18500),
    ("ノートパソコン Core i7 メモリ16GB SSD512GB PC", 55000),
    ("スマートフォン iPhone SIMフリー 128GB 本体", 42000),
    ("ミラーレス一眼カメラ 望遠レンズセット デジタルカメラ", 38000),
    ("メカニカルキーボード ワイヤレス 赤軸 ゲーミング", 9800),
    # 1: 書籍・エンタメ系
    ("プログラミング入門書セット Python Web開発 技術書", 3200),
    ("ビジネス書 マーケティング 経済学 単行本 まとめ売り", 2400),
    ("漫画 全巻セット コミック 人気作品 美品", 4500),
    ("Switch ゲームソフト アクションRPG パッケージ版", 4800),
    ("英語資格 参考書 問題集 単語帳 試験対策", 1800),
    ("小説 ミステリー 文庫本 5冊セット", 1500),
    # 2: ファッション・雑貨系
    ("メンズ 冬用 ウールコート ジャケット アウター Mサイズ", 7500),
    ("スニーカー ランニングシューズ 27cm 未使用に近い", 6800),
    ("レザー トートバッグ ショルダーバッグ 通勤 ブラック", 8900),
    ("腕時計 アナログ クォーツ ステンレス ベルト", 11000),
    ("パーカー スウェット トレーナー 古着 オーバーサイズ", 3600),
    ("リュックサック バックパック 防水 大容量", 5200),
    # 3: 家電・ライフスタイル系
    ("電気ケトル 温度調節機能付き コーヒー ドリップ", 4200),
    ("加湿器 空気清浄機 静音 寝室 リビング", 8500),
    ("コーヒーメーカー 全自動 ミル付き ステンレス", 12000),
    ("卓上 LED デスクライト 調光 調色 学習机", 2900),
    ("ハンディ掃除機 コードレス クリーナー 軽量", 9500),
    ("ドライヤー 大風量 マイナスイオン 速乾", 5400),
]

def main():
    texts = [item[0] for item in TRAINING_DATA]
    prices = [item[1] for item in TRAINING_DATA]

    # 文字N-gram（1〜2文字）を使うことで日本語の未学習ワードにも安定して特徴抽出できる
    vectorizer = TfidfVectorizer(analyzer="char", ngram_range=(1, 2))
    X = vectorizer.fit_transform(texts)

    # 教師あり学習: Ridge回帰による価格予測モデル
    price_model = Ridge(alpha=1.0)
    price_model.fit(X, prices)

    # 教師なし学習: K-Means による4クラスタ分類モデル
    cluster_model = KMeans(n_clusters=4, random_state=42, n_init=10)
    cluster_model.fit(X)

    ml_artifacts = {
        "vectorizer": vectorizer,
        "price_model": price_model,
        "cluster_model": cluster_model,
    }

    joblib.dump(ml_artifacts, "ml_models.pkl")
    print("Successfully generated ml_models.pkl!")

if __name__ == "__main__":
    main()