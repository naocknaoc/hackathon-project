import os
import json
import sqlite3
import hashlib
import secrets
import joblib
import pg8000.native
import httpx
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from google import genai
from google.genai import types



load_dotenv()


client = genai.Client()


ml_artifacts = joblib.load("ml_models.pkl")
vectorizer = ml_artifacts["vectorizer"]
price_model = ml_artifacts["price_model"]
cluster_model = ml_artifacts["cluster_model"]

CLUSTER_LABELS = {
    0: "ガジェット・精密機器系",
    1: "書籍・エンタメ系",
    2: "ファッション・雑貨系",
    3: "家電・ライフスタイル系",
}

app = FastAPI(title="Mini FleaMarket API with Cloud SQL, Auth, ML & Gemini")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Cloud SQL 接続設定（環境変数が設定されていれば PostgreSQL を使用）
INSTANCE_CONNECTION_NAME = os.getenv("INSTANCE_CONNECTION_NAME")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "")
DB_NAME = os.getenv("DB_NAME", "fleamarket")
USE_CLOUD_SQL = bool(INSTANCE_CONNECTION_NAME)
SQLITE_DB_FILE = "items.db"


def get_pg_conn():
    """Cloud Run 上の Unix ソケット経由で Cloud SQL (PostgreSQL) に接続"""
    unix_socket = f"/cloudsql/{INSTANCE_CONNECTION_NAME}/.s.PGSQL.5432"
    return pg8000.native.Connection(
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        unix_sock=unix_socket,
    )



def hash_password(password: str, salt: Optional[str] = None) -> str:
    if salt is None:
        salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000
    ).hex()
    return f"{salt}${hashed}"


def verify_password(plain_password: str, stored_password: str) -> bool:
    try:
        salt, _ = stored_password.split("$")
        return hash_password(plain_password, salt) == stored_password
    except ValueError:
        return False


def predict_cluster(title: str, description: str) -> dict:
    text = f"{title} {description or ''}"
    vec = vectorizer.transform([text])
    cluster_id = int(cluster_model.predict(vec)[0])
    return {
        "cluster_id": cluster_id,
        "cluster_label": CLUSTER_LABELS.get(cluster_id, f"グループ {cluster_id}"),
    }


def init_db():
    demo_pw = hash_password("password123")
    sample_items = [
        (
            "レトロなフィルムカメラ",
            12800,
            "動作確認済み。レンズにカビや曇りはなく、すぐ撮影に使えます。",
            "https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=500",
            False,
            "カメラ好き太郎",
        ),
        (
            "ワイヤレスノイズキャンセリングヘッドホン",
            18500,
            "昨年購入して数回使用したのみの美品です。充電ケーブル付属。",
            "https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=500",
            False,
            "ガジェット花子",
        ),
        (
            "プログラミング入門書セット",
            3200,
            "PythonとWeb開発の基礎が学べる3冊セット。書き込みなし。",
            "https://images.unsplash.com/photo-1532012197267-da84d127e765?w=500",
            True,
            "エンジニア健太",
        ),
    ]

    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        conn.run("""
            CREATE TABLE IF NOT EXISTS users (
                id SERIAL PRIMARY KEY,
                username TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)
        conn.run("""
            CREATE TABLE IF NOT EXISTS items (
                id SERIAL PRIMARY KEY,
                title TEXT NOT NULL,
                price INTEGER NOT NULL,
                description TEXT,
                image_url TEXT,
                is_sold BOOLEAN NOT NULL DEFAULT FALSE,
                seller_name TEXT DEFAULT 'ゲスト出品者'
            )
        """)
        user_count = conn.run("SELECT COUNT(*) FROM users")[0][0]
        if user_count == 0:
            conn.run(
                "INSERT INTO users (username, email, password_hash) VALUES (:u, :e, :p)",
                u="デモユーザー",
                e="test@example.com",
                p=demo_pw,
            )
        item_count = conn.run("SELECT COUNT(*) FROM items")[0][0]
        if item_count == 0:
            for t, pr, d, img, sold, s_name in sample_items:
                conn.run(
                    "INSERT INTO items (title, price, description, image_url, is_sold, seller_name) VALUES (:t, :pr, :d, :img, :sold, :s_name)",
                    t=t, pr=pr, d=d, img=img, sold=sold, s_name=s_name,
                )
        conn.close()
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                price INTEGER NOT NULL,
                description TEXT,
                image_url TEXT,
                is_sold BOOLEAN NOT NULL DEFAULT 0,
                seller_name TEXT DEFAULT 'ゲスト出品者'
            )
        """)
        cursor.execute("PRAGMA table_info(items)")
        columns = [col[1] for col in cursor.fetchall()]
        if "seller_name" not in columns:
            cursor.execute("ALTER TABLE items ADD COLUMN seller_name TEXT DEFAULT 'ゲスト出品者'")

        cursor.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            cursor.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                ("デモユーザー", "test@example.com", demo_pw),
            )
        cursor.execute("SELECT COUNT(*) FROM items")
        if cursor.fetchone()[0] == 0:
            cursor.executemany(
                "INSERT INTO items (title, price, description, image_url, is_sold, seller_name) VALUES (?, ?, ?, ?, ?, ?)",
                [(t, pr, d, img, int(sold), s_name) for t, pr, d, img, sold, s_name in sample_items],
            )
        conn.commit()
        conn.close()


@app.on_event("startup")
def on_startup():
    init_db()



class UserSignup(BaseModel):
    username: str
    email: str
    password: str


class UserLogin(BaseModel):
    email: str
    password: str


class AuthResponse(BaseModel):
    id: int
    username: str
    email: str
    token: str


class ItemCreate(BaseModel):
    title: str
    price: int
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    seller_name: Optional[str] = "匿名ユーザー"


class ItemResponse(BaseModel):
    id: int
    title: str
    price: int
    description: Optional[str] = ""
    image_url: Optional[str] = ""
    is_sold: bool
    seller_name: str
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


# --- 認証エンドポイント ---
@app.post("/auth/signup", response_model=AuthResponse)
def signup(user: UserSignup):
    if not user.username.strip() or not user.email.strip() or len(user.password) < 4:
        raise HTTPException(
            status_code=400, detail="ユーザー名、メール、4文字以上のパスワードを入力してください"
        )

    pw_hash = hash_password(user.password)

    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        existing = conn.run("SELECT id FROM users WHERE email = :e", e=user.email)
        if existing:
            conn.close()
            raise HTTPException(status_code=400, detail="このメールアドレスは既に登録されています")
        rows = conn.run(
            "INSERT INTO users (username, email, password_hash) VALUES (:u, :e, :p) RETURNING id",
            u=user.username, e=user.email, p=pw_hash,
        )
        user_id = rows[0][0]
        conn.close()
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id FROM users WHERE email = ?", (user.email,))
        if cursor.fetchone() is not None:
            conn.close()
            raise HTTPException(status_code=400, detail="このメールアドレスは既に登録されています")
        cursor.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
            (user.username, user.email, pw_hash),
        )
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

    return {
        "id": user_id,
        "username": user.username,
        "email": user.email,
        "token": secrets.token_hex(24),
    }


@app.post("/auth/login", response_model=AuthResponse)
def login(credentials: UserLogin):
    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        rows = conn.run(
            "SELECT id, username, email, password_hash FROM users WHERE email = :e",
            e=credentials.email,
        )
        conn.close()
        if not rows or not verify_password(credentials.password, rows[0][3]):
            raise HTTPException(status_code=401, detail="メールアドレスまたはパスワードが間違っています")
        user_id, username, email = rows[0][0], rows[0][1], rows[0][2]
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (credentials.email,))
        row = cursor.fetchone()
        conn.close()
        if row is None or not verify_password(credentials.password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="メールアドレスまたはパスワードが間違っています")
        user_id, username, email = row["id"], row["username"], row["email"]

    return {
        "id": user_id,
        "username": username,
        "email": email,
        "token": secrets.token_hex(24),
    }


# --- 商品・ML・AIエンドポイント ---
@app.get("/")
def read_root():
    return {
        "message": "Mini FleaMarket API is running!",
        "database": "Cloud SQL (PostgreSQL)" if USE_CLOUD_SQL else "SQLite (Local)",
    }


@app.get("/items", response_model=List[ItemResponse])
def get_items():
    results = []
    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        rows = conn.run(
            "SELECT id, title, price, description, image_url, is_sold, seller_name FROM items ORDER BY id DESC"
        )
        conn.close()
        for r in rows:
            cluster_info = predict_cluster(r[1], r[3])
            results.append({
                "id": r[0],
                "title": r[1],
                "price": r[2],
                "description": r[3],
                "image_url": r[4],
                "is_sold": bool(r[5]),
                "seller_name": r[6] or "匿名ユーザー",
                "cluster_id": cluster_info["cluster_id"],
                "cluster_label": cluster_info["cluster_label"],
            })
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM items ORDER BY id DESC")
        rows = cursor.fetchall()
        conn.close()
        for row in rows:
            cluster_info = predict_cluster(row["title"], row["description"])
            results.append({
                "id": row["id"],
                "title": row["title"],
                "price": row["price"],
                "description": row["description"],
                "image_url": row["image_url"],
                "is_sold": bool(row["is_sold"]),
                "seller_name": row["seller_name"] or "匿名ユーザー",
                "cluster_id": cluster_info["cluster_id"],
                "cluster_label": cluster_info["cluster_label"],
            })
    return results


@app.post("/items", response_model=ItemResponse)
def create_item(item: ItemCreate):
    seller = item.seller_name or "匿名ユーザー"
    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        rows = conn.run(
            "INSERT INTO items (title, price, description, image_url, is_sold, seller_name) VALUES (:t, :pr, :d, :img, FALSE, :s) RETURNING id",
            t=item.title, pr=item.price, d=item.description, img=item.image_url, s=seller,
        )
        new_id = rows[0][0]
        conn.close()
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO items (title, price, description, image_url, is_sold, seller_name) VALUES (?, ?, ?, ?, ?, ?)",
            (item.title, item.price, item.description, item.image_url, 0, seller),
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
        "seller_name": seller,
        "cluster_id": cluster_info["cluster_id"],
        "cluster_label": cluster_info["cluster_label"],
    }


@app.post("/items/{item_id}/buy", response_model=ItemResponse)
def buy_item(item_id: int):
    if USE_CLOUD_SQL:
        conn = get_pg_conn()
        rows = conn.run(
            "SELECT id, title, price, description, image_url, is_sold, seller_name FROM items WHERE id = :id",
            id=item_id,
        )
        if not rows:
            conn.close()
            raise HTTPException(status_code=404, detail="商品が見つかりません")
        r = rows[0]
        if r[5]:
            conn.close()
            raise HTTPException(status_code=400, detail="この商品はすでに売り切れています")
        conn.run("UPDATE items SET is_sold = TRUE WHERE id = :id", id=item_id)
        conn.close()
        cluster_info = predict_cluster(r[1], r[3])
        return {
            "id": r[0],
            "title": r[1],
            "price": r[2],
            "description": r[3],
            "image_url": r[4],
            "is_sold": True,
            "seller_name": r[6] or "匿名ユーザー",
            "cluster_id": cluster_info["cluster_id"],
            "cluster_label": cluster_info["cluster_label"],
        }
    else:
        conn = sqlite3.connect(SQLITE_DB_FILE)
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
            "seller_name": row["seller_name"] or "匿名ユーザー",
            "cluster_id": cluster_info["cluster_id"],
            "cluster_label": cluster_info["cluster_label"],
        }


@app.post("/items/ml-predict", response_model=MLPredictResponse)
def ml_predict(req: PriceSuggestRequest):
    if not req.title.strip():
        raise HTTPException(status_code=400, detail="商品名を入力してください")

    text = f"{req.title} {req.description or ''}"
    vec = vectorizer.transform([text])

    raw_price = float(price_model.predict(vec)[0])
    predicted_price = max(300, int(round(raw_price, -2)))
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
以下の商品情報から、中古フリマ市場での推奨販売価格（日本円・整数）を3パターンと、その査定理由（40文字以内）をJSON形式で提案してください。

- aggressive_price: 強気（利益重視で少し高めに設定する価格）
- standard_price: 普通（最も売れやすい平均相場）
- conservative_price: 堅実（早く売り切りたいときの安め設定）
- reason: 査定理由の短いコメント

商品名: {req.title}
商品説明: {req.description or "特になし"}

出力JSON形式:
{{"aggressive_price": 整数, "standard_price": 整数, "conservative_price": 整数, "reason": "文字列"}}
"""

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    # IPv6のSSLハンドシェイク詰まりを回避するためIPv4強制のhttpxクライアントを使用
    ipv4_transport = httpx.HTTPTransport(local_address="0.0.0.0")
    fast_client = genai.Client(
        api_key=api_key,
        http_options={
            "timeout": 20.0,
            "httpx_client": httpx.Client(transport=ipv4_transport, timeout=20.0),
        },
    )

    models_to_try = ["gemini-3.8-flash", "gemini-4-hydrogen"]

    for model_name in models_to_try:
        try:
            response = fast_client.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.2,
                ),
            )
            data = json.loads(response.text)
            return {
                "aggressive_price": int(data["aggressive_price"]),
                "standard_price": int(data["standard_price"]),
                "conservative_price": int(data["conservative_price"]),
                "reason": str(data["reason"]),
            }
        except Exception as e:
            print(f"Gemini API error ({model_name}): {type(e).__name__}: {e}")
            continue

    # 万が一APIタイムアウト時も、400件学習済みMLモデルの予測価格と自動分類結果を活用する
    text = f"{req.title} {req.description or ''}"
    vec = vectorizer.transform([text])
    base = max(300, int(round(float(price_model.predict(vec)[0]), -2)))
    cluster_info = predict_cluster(req.title, req.description)

    return {
        "aggressive_price": int(round(base * 1.2, -2)),
        "standard_price": base,
        "conservative_price": int(round(base * 0.8, -2)),
        "reason": f"「{cluster_info['cluster_label']}」の類似データ400件の相場（基準¥{base:,}）をもとに3パターンを算出しました。",
    }