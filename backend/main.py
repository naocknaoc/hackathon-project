from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import List, Optional

app = FastAPI(
    title="Mini FleaMarket API",
    description="ハッカソン用フリマアプリのバックエンドAPI",
    version="1.0.0"
)

# CORS設定（フロントエンドからのクロスオリジン通信を許可）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 本番運用時はVercelドメイン等に絞り込み可能
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# 1. Pydantic スキーマ定義
# ---------------------------------------------------------------------------

class ItemCreate(BaseModel):
    """商品出品時にクライアントから受け取るデータ"""
    title: str = Field(..., min_length=1, max_length=100, description="商品名")
    price: int = Field(..., gt=0, description="価格（1円以上）")
    description: Optional[str] = Field(None, max_length=1000, description="商品説明")
    image_url: Optional[str] = Field(
        "https://via.placeholder.com/300", 
        description="商品画像のURL"
    )

class ItemResponse(ItemCreate):
    """クライアントへ返却する完全な商品データ（ItemCreateを継承）"""
    id: int
    is_sold: bool = False


# ---------------------------------------------------------------------------
# 2. 疑似データベース（インメモリDB）
# ---------------------------------------------------------------------------
# 本格的なDB接続前にエンドポイント疎通を検証するための初期データ
fake_items_db: List[dict] = [
    {
        "id": 1,
        "title": "スニーカー (27cm)",
        "price": 4500,
        "description": "ほぼ新品の状態です。箱付きで発送します。",
        "image_url": "https://via.placeholder.com/300",
        "is_sold": False,
    },
    {
        "id": 2,
        "title": "プログラミング技術書",
        "price": 1800,
        "description": "書き込みなし。基礎から学べる良書です。",
        "image_url": "https://via.placeholder.com/300",
        "is_sold": False,
    }
]


# ---------------------------------------------------------------------------
# 3. エンドポイント実装
# ---------------------------------------------------------------------------

@app.get("/")
def read_root():
    """ヘルスチェック用エンドポイント"""
    return {"message": "Hello World from Backend"}


@app.get("/items", response_model=List[ItemResponse])
def get_items():
    """登録されている商品一覧を取得する"""
    return fake_items_db


@app.post("/items", response_model=ItemResponse, status_code=201)
def create_item(item: ItemCreate):
    """新しい商品を出品・登録する"""
    # 簡易ID採番：既存最大ID + 1（データ空時は 1）
    new_id = max([i["id"] for i in fake_items_db], default=0) + 1
    
    # Pydanticモデルを辞書化し、システム管理項目を付与
    new_item = item.model_dump()
    new_item["id"] = new_id
    new_item["is_sold"] = False
    
    fake_items_db.append(new_item)
    return new_item