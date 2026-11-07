"use client";

import { useState } from "react";

// ① 商品データの「型（設計図）」を定義
interface Item {
  id: number;
  title: string;
  price: number;
  status: "active" | "sold";
}

export default function Home() {
  // ② 商品一覧を管理する State（初期データとして2件入れておく）
  const [items, setItems] = useState<Item[]>([
    { id: 1, title: "定番スニーカー (27cm)", price: 4500, status: "active" },
    { id: 2, title: "プログラミング入門書", price: 1800, status: "sold" },
  ]);

  // ③ 簡易出品（ボタンを押したらリストに1件追加する関数）
  const handleAddItem = () => {
    const newItem: Item = {
      id: items.length + 1,
      title: `テスト出品アイテム ${items.length + 1}`,
      price: Math.floor(Math.random() * 5000) + 1000,
      status: "active",
    };
    // スプレッド構文 (...) で既存の配列の末尾に新しい商品を追加してStateを更新
    setItems([...items, newItem]);
  };

  return (
    <div className="min-h-screen bg-gray-50 text-gray-800">
      {/* --- ヘッダー領域 --- */}
      <header className="bg-white border-b border-gray-200 sticky top-0 z-10">
        <div className="max-w-5xl mx-auto px-4 h-16 flex items-center justify-between">
          <h1 className="text-xl font-bold tracking-tight text-blue-600">
            Mini FleaMarket
          </h1>
          <button
            onClick={handleAddItem}
            className="bg-blue-600 hover:bg-blue-700 text-white text-sm font-semibold px-4 py-2 rounded-lg transition"
          >
            ＋ テスト出品する
          </button>
        </div>
      </header>

      {/* --- メインコンテンツ（商品一覧グリッド） --- */}
      <main className="max-w-5xl mx-auto px-4 py-8">
        <h2 className="text-lg font-bold mb-6">出品中の商品一覧</h2>

        {/* 画面幅に応じて列数が変わるグリッドレイアウト */}
        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-4">
          {items.map((item) => (
            <div
              key={item.id}
              className="bg-white rounded-xl border border-gray-200 overflow-hidden shadow-sm hover:shadow-md transition flex flex-col"
            >
              {/* ダミーの画像表示枠 */}
              <div className="w-full h-36 bg-gray-200 flex items-center justify-center text-gray-400 text-xs">
                No Image
              </div>

              {/* カード下部のテキスト情報 */}
              <div className="p-3 flex-1 flex flex-col justify-between">
                <div>
                  <h3 className="font-semibold text-sm line-clamp-1">{item.title}</h3>
                  <p className="text-base font-bold text-gray-900 mt-1">
                    ¥{item.price.toLocaleString()}
                  </p>
                </div>
                <div className="mt-3">
                  <span
                    className={`inline-block text-xs px-2 py-0.5 rounded font-medium ${
                      item.status === "active"
                        ? "bg-green-100 text-green-700"
                        : "bg-gray-100 text-gray-500"
                    }`}
                  >
                    {item.status === "active" ? "出品中" : "売り切れ"}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}