"use client";

import { useEffect, useState } from "react";

interface Item {
  id: number;
  title: string;
  price: number;
  description?: string;
  image_url?: string;
  is_sold: boolean;
  seller_name: string;
  cluster_id: number;
  cluster_label: string;
}

interface User {
  id: number;
  username: string;
  email: string;
  token: string;
}

export default function Home() {
  const [items, setItems] = useState<Item[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // ユーザー認証用
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState<boolean>(false);
  const [authMode, setAuthMode] = useState<"login" | "signup">("login");
  const [authUsername, setAuthUsername] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");

  // 出品モーダル用
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);
  const [title, setTitle] = useState("");
  const [price, setPrice] = useState("");
  const [description, setDescription] = useState("");
  const [imageUrl, setImageUrl] = useState("");

  // Gemini AI価格提案用（3モード）
  const [isSuggesting, setIsSuggesting] = useState<boolean>(false);
  const [aiReason, setAiReason] = useState<string | null>(null);
  const [suggestedPrices, setSuggestedPrices] = useState<{
    aggressive: number;
    standard: number;
    conservative: number;
  } | null>(null);

  // 機械学習（教師あり価格予測 ＋ 教師なしクラスタ分類）用
  const [isMlPredicting, setIsMlPredicting] = useState<boolean>(false);
  const [mlResult, setMlResult] = useState<{
    predicted_price: number;
    cluster_label: string;
  } | null>(null);

  // 商品詳細＆購入モーダル用
  const [selectedItem, setSelectedItem] = useState<Item | null>(null);

  // 検索・フィルター用
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [onlyAvailable, setOnlyAvailable] = useState<boolean>(false);

  const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

  // 初回読み込み時に保存済みのログイン情報と商品一覧を取得
  useEffect(() => {
    const savedUser = localStorage.getItem("fleamarket_user");
    if (savedUser) {
      try {
        setCurrentUser(JSON.parse(savedUser));
      } catch {
        localStorage.removeItem("fleamarket_user");
      }
    }
    fetchItems();
  }, []);

  const fetchItems = async () => {
    try {
      setLoading(true);
      const res = await fetch(`${apiUrl}/items`);
      if (!res.ok) throw new Error(`APIエラー: ${res.status}`);
      const data: Item[] = await res.json();
      setItems(data);
    } catch (err: any) {
      setError(err.message || "データの取得に失敗しました");
    } finally {
      setLoading(false);
    }
  };

  // ログイン・新規登録の送信処理
  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const endpoint = authMode === "login" ? "/auth/login" : "/auth/signup";
    const payload =
      authMode === "login"
        ? { email: authEmail, password: authPassword }
        : { username: authUsername, email: authEmail, password: authPassword };

    try {
      const res = await fetch(`${apiUrl}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || "認証に失敗しました");
      }

      const userData: User = await res.json();
      setCurrentUser(userData);
      localStorage.setItem("fleamarket_user", JSON.stringify(userData));
      setIsAuthModalOpen(false);
      setAuthUsername("");
      setAuthEmail("");
      setAuthPassword("");
    } catch (err: any) {
      alert(err.message);
    }
  };

  // ログアウト処理
  const handleLogout = () => {
    setCurrentUser(null);
    localStorage.removeItem("fleamarket_user");
  };

  // 出品ボタンを押したときのガード（未ログインならログイン画面を開く）
  const handleOpenCreateModal = () => {
    if (!currentUser) {
      alert("出品するにはログインまたは新規登録が必要です。");
      setAuthMode("login");
      setIsAuthModalOpen(true);
      return;
    }
    setIsModalOpen(true);
  };

  const filteredItems = items.filter((item) => {
    if (onlyAvailable && item.is_sold) return false;
    if (searchQuery.trim() !== "") {
      const keyword = searchQuery.toLowerCase();
      const matchTitle = item.title.toLowerCase().includes(keyword);
      const matchDesc = (item.description || "").toLowerCase().includes(keyword);
      const matchCluster = (item.cluster_label || "").toLowerCase().includes(keyword);
      if (!matchTitle && !matchDesc && !matchCluster) return false;
    }
    return true;
  });

  const closeCreateModal = () => {
    setIsModalOpen(false);
    setTitle("");
    setPrice("");
    setDescription("");
    setImageUrl("");
    setAiReason(null);
    setSuggestedPrices(null);
    setMlResult(null);
  };

  const handleMlPredict = async () => {
    if (!title.trim()) {
      alert("先に商品名を入力してください！");
      return;
    }

    try {
      setIsMlPredicting(true);
      setMlResult(null);

      const res = await fetch(`${apiUrl}/items/ml-predict`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, description }),
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "機械学習による予測に失敗しました");
      }

      const data = await res.json();
      setMlResult({
        predicted_price: data.predicted_price,
        cluster_label: data.cluster_label,
      });
      setPrice(String(data.predicted_price));
    } catch (err: any) {
      alert(err.message);
    } finally {
      setIsMlPredicting(false);
    }
  };

  const handleSuggestPrice = async () => {
    if (!title.trim()) {
      alert("先に商品名を入力してください！");
      return;
    }

    try {
      setIsSuggesting(true);
      setAiReason(null);
      setSuggestedPrices(null);

      const res = await fetch(`${apiUrl}/items/suggest-price`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title, description }),
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "AIの価格提案に失敗しました");
      }

      const data = await res.json();
      setSuggestedPrices({
        aggressive: data.aggressive_price,
        standard: data.standard_price,
        conservative: data.conservative_price,
      });
      setPrice(String(data.standard_price));
      setAiReason(data.reason);
    } catch (err: any) {
      alert(err.message);
    } finally {
      setIsSuggesting(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch(`${apiUrl}/items`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          price: Number(price),
          description,
          image_url: imageUrl || "https://via.placeholder.com/300",
          seller_name: currentUser ? currentUser.username : "匿名ユーザー",
        }),
      });
      if (!res.ok) throw new Error("出品に失敗しました");

      closeCreateModal();
      fetchItems();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const handleBuy = async (itemId: number) => {
    if (!currentUser) {
      alert("商品を購入するにはログインが必要です。");
      setSelectedItem(null);
      setAuthMode("login");
      setIsAuthModalOpen(true);
      return;
    }

    try {
      const res = await fetch(`${apiUrl}/items/${itemId}/buy`, {
        method: "POST",
      });

      if (!res.ok) {
        const errorData = await res.json();
        throw new Error(errorData.detail || "購入に失敗しました");
      }

      alert(`${currentUser.username} さん、ご購入ありがとうございます！`);
      setSelectedItem(null);
      fetchItems();
    } catch (err: any) {
      alert(err.message);
    }
  };

  const relatedItems = selectedItem
    ? items.filter(
        (item) =>
          item.id !== selectedItem.id &&
          item.cluster_id === selectedItem.cluster_id
      )
    : [];

  return (
    <main className="min-h-screen bg-gray-50 p-6">
      <header className="max-w-4xl mx-auto mb-6 flex flex-wrap gap-3 justify-between items-center">
        <h1 className="text-2xl font-bold text-gray-800">Mini FleaMarket</h1>

        <div className="flex items-center gap-3">
          {currentUser ? (
            <>
              <span className="text-sm font-medium text-gray-700 bg-white px-3 py-1.5 rounded-lg border border-gray-200">
                👤 {currentUser.username} さん
              </span>
              <button
                onClick={handleLogout}
                className="text-xs text-gray-500 hover:text-gray-800 underline"
              >
                ログアウト
              </button>
            </>
          ) : (
            <button
              onClick={() => {
                setAuthMode("login");
                setIsAuthModalOpen(true);
              }}
              className="bg-white text-gray-700 border border-gray-300 px-3.5 py-2 rounded-lg text-sm font-medium hover:bg-gray-100 transition"
            >
              ログイン / 新規登録
            </button>
          )}

          <button
            onClick={handleOpenCreateModal}
            className="bg-blue-600 text-white px-4 py-2 rounded-lg text-sm font-medium hover:bg-blue-700 transition"
          >
            出品する
          </button>
        </div>
      </header>

      <div className="max-w-4xl mx-auto">
        {/* 検索バー＆販売中フィルターUI */}
        <div className="bg-white p-4 rounded-xl shadow-sm border border-gray-100 mb-6 flex flex-col sm:flex-row gap-4 justify-between items-center">
          <div className="relative w-full sm:w-80">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="キーワード・カテゴリで検索（例: カメラ, ガジェット）"
              className="w-full border border-gray-300 rounded-lg pl-3 pr-8 py-2 text-sm text-black focus:outline-none focus:border-blue-500"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600 text-xs"
              >
                ✕
              </button>
            )}
          </div>

          <label className="flex items-center space-x-2 text-sm text-gray-700 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={onlyAvailable}
              onChange={(e) => setOnlyAvailable(e.target.checked)}
              className="w-4 h-4 text-blue-600 rounded border-gray-300 focus:ring-blue-500"
            />
            <span className="font-medium">販売中のみ表示</span>
          </label>
        </div>

        {loading && <p className="text-gray-500">商品を読み込み中...</p>}
        {error && <p className="text-red-500">{error}</p>}

        {!loading && !error && filteredItems.length === 0 && (
          <p className="text-gray-500 text-center py-10">
            {items.length === 0
              ? "出品されている商品がまだありません。"
              : "条件に一致する商品が見つかりませんでした。"}
          </p>
        )}

        {/* 商品一覧グリッド */}
        <div className="grid grid-cols-2 md:grid-cols-3 gap-6">
          {filteredItems.map((item) => (
            <div
              key={item.id}
              onClick={() => setSelectedItem(item)}
              className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden flex flex-col cursor-pointer hover:shadow-md transition"
            >
              <img
                src={item.image_url || "https://via.placeholder.com/300"}
                alt={item.title}
                className="w-full h-44 object-cover bg-gray-100"
              />
              <div className="p-4 flex-1 flex flex-col justify-between">
                <div>
                  <span className="inline-block text-[10px] bg-emerald-50 text-emerald-700 border border-emerald-200 px-2 py-0.5 rounded-full font-medium mb-1.5">
                    🏷️ {item.cluster_label}
                  </span>
                  <h2 className="font-semibold text-gray-800 line-clamp-1">{item.title}</h2>
                  <p className="text-xs text-gray-500 mt-1 line-clamp-2">{item.description}</p>
                </div>
                <div className="mt-4">
                  <div className="flex justify-between items-center">
                    <span className="text-lg font-bold text-gray-900">¥{item.price.toLocaleString()}</span>
                    {item.is_sold && (
                      <span className="text-xs bg-red-100 text-red-600 px-2 py-0.5 rounded font-semibold">SOLD</span>
                    )}
                  </div>
                  <p className="text-[11px] text-gray-400 mt-1">出品者: {item.seller_name}</p>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ユーザーログイン / 新規登録モーダル */}
      {isAuthModalOpen && (
        <div className="fixed inset-0 bg-black/50 flex justify-center items-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-sm w-full p-6 shadow-xl">
            <div className="flex border-b border-gray-200 mb-4">
              <button
                type="button"
                onClick={() => setAuthMode("login")}
                className={`flex-1 pb-2 text-sm font-bold border-b-2 transition ${
                  authMode === "login"
                    ? "border-blue-600 text-blue-600"
                    : "border-transparent text-gray-400"
                }`}
              >
                ログイン
              </button>
              <button
                type="button"
                onClick={() => setAuthMode("signup")}
                className={`flex-1 pb-2 text-sm font-bold border-b-2 transition ${
                  authMode === "signup"
                    ? "border-blue-600 text-blue-600"
                    : "border-transparent text-gray-400"
                }`}
              >
                新規登録
              </button>
            </div>

            <form onSubmit={handleAuthSubmit} className="space-y-3">
              {authMode === "signup" && (
                <div>
                  <label className="block text-xs font-semibold text-gray-600 mb-1">ユーザー名</label>
                  <input
                    type="text"
                    required
                    value={authUsername}
                    onChange={(e) => setAuthUsername(e.target.value)}
                    className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                    placeholder="例: 山田太郎"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">メールアドレス</label>
                <input
                  type="email"
                  required
                  value={authEmail}
                  onChange={(e) => setAuthEmail(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="test@example.com"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">パスワード（4文字以上）</label>
                <input
                  type="password"
                  required
                  minLength={4}
                  value={authPassword}
                  onChange={(e) => setAuthPassword(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="password123"
                />
              </div>

              {authMode === "login" && (
                <p className="text-[11px] text-gray-500 bg-gray-50 p-2 rounded">
                  💡 デモ用アカウント: <br />
                  メール: <code>test@example.com</code> / PW: <code>password123</code>
                </p>
              )}

              <div className="flex justify-end space-x-2 pt-3">
                <button
                  type="button"
                  onClick={() => setIsAuthModalOpen(false)}
                  className="px-4 py-2 text-sm text-gray-600 hover:bg-gray-100 rounded-lg"
                >
                  閉じる
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-sm bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700"
                >
                  {authMode === "login" ? "ログインする" : "登録する"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 出品モーダル */}
      {isModalOpen && (
        <div className="fixed inset-0 bg-black/50 flex justify-center items-center p-4 z-50 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-md w-full p-6 shadow-xl my-8">
            <h2 className="text-xl font-bold mb-1 text-gray-800">商品を出品する</h2>
            <p className="text-xs text-gray-500 mb-4">出品者: {currentUser?.username}</p>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">商品名</label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="例: 薄型ノートPC"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">商品説明</label>
                <textarea
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="商品の状態や特徴を記入..."
                />
              </div>

              <div>
                <div className="flex flex-wrap justify-between items-center gap-1 mb-1.5">
                  <label className="block text-xs font-semibold text-gray-600">価格（円）</label>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={handleMlPredict}
                      disabled={isMlPredicting}
                      className="text-xs bg-emerald-100 text-emerald-800 px-2.5 py-1 rounded-md font-semibold hover:bg-emerald-200 transition disabled:opacity-50"
                    >
                      {isMlPredicting ? "予測中..." : "📊 ML相場予測"}
                    </button>
                    <button
                      type="button"
                      onClick={handleSuggestPrice}
                      disabled={isSuggesting}
                      className="text-xs bg-purple-100 text-purple-700 px-2.5 py-1 rounded-md font-semibold hover:bg-purple-200 transition disabled:opacity-50"
                    >
                      {isSuggesting ? "査定中..." : "✨ AI3モード査定"}
                    </button>
                  </div>
                </div>
                <input
                  type="number"
                  required
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="例: 50000"
                />

                {mlResult && (
                  <div className="mt-2 bg-emerald-50 border border-emerald-200 p-2.5 rounded-lg text-xs text-emerald-900 space-y-1">
                    <p className="font-bold">
                      📊 教師あり学習（Ridge回帰）予測価格: ¥{mlResult.predicted_price.toLocaleString()}
                    </p>
                    <p>
                      🏷️ 教師なし学習（K-Means）自動分類: <span className="font-semibold">{mlResult.cluster_label}</span>
                    </p>
                  </div>
                )}

                {suggestedPrices && (
                  <div className="mt-2 bg-purple-50 p-2.5 rounded-lg space-y-2">
                    <div className="grid grid-cols-3 gap-1.5">
                      <button
                        type="button"
                        onClick={() => setPrice(String(suggestedPrices.aggressive))}
                        className="bg-white border border-purple-200 hover:bg-purple-100 text-purple-800 rounded p-1.5 text-center transition"
                      >
                        <div className="text-[10px] font-bold">🔥 強気</div>
                        <div className="text-xs font-bold">¥{suggestedPrices.aggressive.toLocaleString()}</div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setPrice(String(suggestedPrices.standard))}
                        className="bg-white border border-purple-200 hover:bg-purple-100 text-purple-800 rounded p-1.5 text-center transition"
                      >
                        <div className="text-[10px] font-bold">⚖️ 普通</div>
                        <div className="text-xs font-bold">¥{suggestedPrices.standard.toLocaleString()}</div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setPrice(String(suggestedPrices.conservative))}
                        className="bg-white border border-purple-200 hover:bg-purple-100 text-purple-800 rounded p-1.5 text-center transition"
                      >
                        <div className="text-[10px] font-bold">🛡️ 堅実</div>
                        <div className="text-xs font-bold">¥{suggestedPrices.conservative.toLocaleString()}</div>
                      </button>
                    </div>
                    {aiReason && (
                      <p className="text-xs text-purple-700">💡 AI査定: {aiReason}</p>
                    )}
                  </div>
                )}
              </div>

              <div>
                <label className="block text-xs font-semibold text-gray-600 mb-1">画像URL（任意）</label>
                <input
                  type="url"
                  value={imageUrl}
                  onChange={(e) => setImageUrl(e.target.value)}
                  className="w-full border border-gray-300 rounded-lg p-2 text-sm text-black"
                  placeholder="https://images.unsplash.com/..."
                />
              </div>

              <div className="flex justify-end space-x-2 pt-2">
                <button
                  type="button"
                  onClick={closeCreateModal}
                  className="px-4 py-2 text-sm text-gray-600 hover:bg-gray-100 rounded-lg"
                >
                  キャンセル
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 text-sm bg-blue-600 text-white font-medium rounded-lg hover:bg-blue-700"
                >
                  出品する
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* 商品詳細＆購入モーダル */}
      {selectedItem && (
        <div className="fixed inset-0 bg-black/50 flex justify-center items-center p-4 z-50 overflow-y-auto">
          <div className="bg-white rounded-2xl max-w-md w-full overflow-hidden shadow-xl my-8">
            <img
              src={selectedItem.image_url || "https://via.placeholder.com/400"}
              alt={selectedItem.title}
              className="w-full h-52 object-cover bg-gray-100"
            />
            <div className="p-6">
              <div className="flex justify-between items-center mb-2">
                <span className="inline-block text-xs bg-emerald-50 text-emerald-700 border border-emerald-200 px-2.5 py-0.5 rounded-full font-medium">
                  🏷️ クラスタ分類: {selectedItem.cluster_label}
                </span>
                <span className="text-xs text-gray-500">出品者: {selectedItem.seller_name}</span>
              </div>

              <div className="flex justify-between items-start gap-2">
                <h2 className="text-xl font-bold text-gray-800">{selectedItem.title}</h2>
                {selectedItem.is_sold && (
                  <span className="text-xs bg-red-100 text-red-600 px-2.5 py-1 rounded font-bold shrink-0">
                    SOLD OUT
                  </span>
                )}
              </div>

              <p className="text-2xl font-bold text-gray-900 mt-2">
                ¥{selectedItem.price.toLocaleString()}
              </p>

              <div className="mt-4 bg-gray-50 p-3 rounded-lg">
                <p className="text-xs font-semibold text-gray-500 mb-1">商品の説明</p>
                <p className="text-sm text-gray-700 whitespace-pre-wrap">
                  {selectedItem.description || "説明文はありません。"}
                </p>
              </div>

              <div className="mt-4 border-t border-gray-100 pt-3">
                <p className="text-xs font-bold text-gray-600 mb-2">
                  🔍 同じクラスタの関連商品（教師なし学習レコメンド）
                </p>
                {relatedItems.length === 0 ? (
                  <p className="text-xs text-gray-400">同じクラスタの他商品はまだありません。</p>
                ) : (
                  <div className="space-y-2 max-h-32 overflow-y-auto">
                    {relatedItems.map((rel) => (
                      <div
                        key={rel.id}
                        onClick={() => setSelectedItem(rel)}
                        className="flex items-center justify-between bg-gray-50 hover:bg-gray-100 p-2 rounded-lg cursor-pointer transition"
                      >
                        <span className="text-xs font-medium text-gray-800 line-clamp-1">
                          {rel.title}
                        </span>
                        <span className="text-xs font-bold text-gray-900 shrink-0 ml-2">
                          ¥{rel.price.toLocaleString()}
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex justify-end space-x-2 mt-6">
                <button
                  type="button"
                  onClick={() => setSelectedItem(null)}
                  className="px-4 py-2 text-sm text-gray-600 hover:bg-gray-100 rounded-lg"
                >
                  閉じる
                </button>

                {selectedItem.is_sold ? (
                  <button
                    disabled
                    className="px-5 py-2 text-sm bg-gray-300 text-gray-500 font-semibold rounded-lg cursor-not-allowed"
                  >
                    売り切れました
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => handleBuy(selectedItem.id)}
                    className="px-5 py-2 text-sm bg-red-600 text-white font-semibold rounded-lg hover:bg-red-700 transition"
                  >
                    購入する
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </main>
  );
}