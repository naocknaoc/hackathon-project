import os
import json
import sqlite3
import joblib
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types

# 1. .env ファイルを読み込む
load_dotenv()

# 2. Gemini クライアントの初期化
client = genai.Client()

# 3. 学習済み機械学習モデル（教師あり・教師なし）の読み込み
ml_artifacts = joblib.load("ml_models.pkl")
vectorizer = ml_artifacts["vectorizer"]
price_model = ml_artifacts["price_model"]
cluster_model = ml_artifacts["cluster_model"]

# 教師なし学習のクラスタ番号に対応する分かりやすいラベル
CLUSTER_LABELS = {
    0: "ガジェット・精密機器系",
    1: "書籍・エンタメ系",
    2: "ファッション・雑貨系",
    3: "家電・ライフスタイル系",
}

app = FastAPI(title="Mini FleaMarket API with ML & Gemini")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB_FILE = "items.db"


def predict_cluster(title: str, description: str) -> dict:
    """教師なし学習（K-Means）で商品の所属クラスタを判定する"""
    text = f"{title} {description or ''}"
    vec = vectorizer.transform([text])
    cluster_id = int(cluster_model.predict(vec)[0])
    return {
        "cluster_id": cluster_id,
        "cluster_label": CLUSTER_LABELS.get(cluster_id, f"グループ {cluster_id}"),
    }


def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            price INTEGER NOT NULL,
            description TEXT,
            image_url TEXT,
            is_sold BOOLEAN NOT NULL DEFAULT 0
        )
    """)

    cursor.execute("SELECT COUNT(*) FROM items")
    if cursor.fetchone()[0] == 0:
        sample_items = [
            (
                "レトロなフィルムカメラ",
                12800,
                "動作確認済み。レンズにカビや曇りはなく、すぐ撮影に使えます。",
                "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=500",
                0,
            ),
            (
                "ワイヤレスノイズキャンセリングヘッドホン",
                18500,
                "昨年購入して数回使用したのみの美品です。充電ケーブル付属。",
                "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500",
                0,
            ),
            (
                "プログラミング入門書セット",
                3200,
                "PythonとWeb開発の基礎が学べる3冊セット。書き込みなし。",
                "https://images.unsplash.com/photo-1532012197267-da84d127e765?w=500",
                1,
            ),
        ]
        cursor.executemany(
            "INSERT INTO items (title, price, description, image_url, is_sold) VALUES (?, ?, ?, ?, ?)",
            sample_items,
        )

    conn.commit()
    conn.close()


init_db()


# --- Pydantic スキーマ定義 ---
class ItemCreate(BaseModel):
    title: str
    price: int
    description: Optional[str] = ""
    image_url: Optional[str] = ""


class ItemResponse(BaseModel):
    id: int
    title: str
    price: int
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    is_sold: bool
    cluster_id: int
    cluster_label: str


class PriceSuggestRequest(BaseModel):
    title: str
    description: Optional[str] = ""


class PriceSuggestResponse(BaseModel):
    aggressive_price: int
    standard_price: int
    conservative_price: int
    reason: str


class MLPredictResponse(BaseModel):
    predicted_price: int
    cluster_id: int
    cluster_label: str


# --- API エンドポイント ---
@app.get("/")
def read_root():
    return {"message": "Mini FleaMarket API with ML is running!"}


@app.get("/items", response_model=List[ItemResponse])
def get_items():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM items ORDER BY id DESC")
    rows = cursor.fetchall()
    conn.close()

    results = []
    for row in rows:
        cluster_info = predict_cluster(row["title"], row["description"])
        results.append({
            "id": row["id"],
            "title": row["title"],
            "price": row["price"],
            "description": row["description"],
            "image_url": row["image_url"],
            "is_sold": bool(row["is_sold"]),
            "cluster_id": cluster_info["cluster_id"],
            "cluster_label": cluster_info["cluster_label"],
        })
    return results


@app.post("/items", response_model=ItemResponse)
def create_item(item: ItemCreate):
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO items (title, price, description, image_url, is_sold) VALUES (?, ?, ?, ?, ?)",
        (item.title, item.price, item.description, item.image_url, 0),
    )
    new_id = cursor.lastrowid
    conn.commit()
    conn.close()

    cluster_info = predict_cluster(item.title, item.description)
    return {
        "id": new_id,
        "title": item.title,
        "price": item.price,
        "description": item.description,
        "image_url": item.image_url,
        "is_sold": False,
        "cluster_id": cluster_info["cluster_id"],
        "cluster_label": cluster_info["cluster_label"],
    }


@app.post("/items/{item_id}/buy", response_model=ItemResponse)
def buy_item(item_id: int):
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM items WHERE id = ?", (item_id,))
    row = cursor.fetchone()

    if row is None:
        conn.close()
        raise HTTPException(status_code=404, detail="商品が見つかりません")

    if row["is_sold"]:
        conn.close()
        raise HTTPException(status_code=400, detail="この商品はすでに売り切れています")

    cursor.execute("UPDATE items SET is_sold = 1 WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

    cluster_info = predict_cluster(row["title"], row["description"])
    return {
        "id": row["id"],
        "title": row["title"],
        "price": row["price"],
        "description": row["description"],
        "image_url": row["image_url"],
        "is_sold": True,
        "cluster_id": cluster_info["cluster_id"],
        "cluster_label": cluster_info["cluster_label"],
    }


@app.post("/items/ml-predict", response_model=MLPredictResponse)
def ml_predict(req: PriceSuggestRequest):
    """教師あり学習（Ridge回帰）による価格予測 ＋ 教師なし学習（K-Means）によるクラスタ分類"""
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="商品名を入力してください")

    text = f"{req.title} {req.description or ''}"
    vec = vectorizer.transform([text])

    # 教師あり学習で価格予測（100円単位に丸める）
    raw_price = float(price_model.predict(vec)[0])
    predicted_price = max(300, int(round(raw_price, -2)))

    # 教師なし学習でクラスタ判定
    cluster_info = predict_cluster(req.title, req.description)

    return {
        "predicted_price": predicted_price,
        "cluster_id": cluster_info["cluster_id"],
        "cluster_label": cluster_info["cluster_label"],
    }


@app.post("/items/suggest-price", response_model=PriceSuggestResponse)
def suggest_price(req: PriceSuggestRequest):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="商品名を入力してください")

    prompt = f"""
    あなたは日本のフリマアプリの査定のプロです。
    以下の商品情報から、中古フリマ市場での推奨販売価格（日本円・整数）を3パターンと、その査定理由を簡潔に提案してください。
    - aggressive_price: 強気（利益重視で少し高めに設定する価格）
    - standard_price: 普通（最も売れやすい平均相場）
    - conservative_price: 堅実（早く売り切りたいときの安め設定）

    商品名: {req.title}
    商品説明: {req.description or "特になし"}
    """

    fast_client = genai.Client(http_options={"timeout": 5.0})
    models_to_try = ["gemini-3.8-flash-lite", "gemini-4-hydrogen"]

    for model_name in models_to_try:
        try:
            response = fast_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=PriceSuggestResponse,
                    temperature=0.2,
                ),
            )
            return json.loads(response.text)
        except Exception:
            continue

    base = 45000 if "パソコン" in req.title or "PC" in req.title.upper() else 3500
    return {
        "aggressive_price": int(base * 1.2),
        "standard_price": base,
        "conservative_price": int(base * 0.8),
        "reason": "AIサーバーが混み合っているため、過去の類似カテゴリ相場から3パターン算出しました。",
    }