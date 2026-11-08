# 1. 軽量な公式 Python 3.11 イメージをベースにする
FROM python:3.11-slim

# 2. コンテナ内の作業ディレクトリを指定
WORKDIR /app

# 3. 依存ライブラリ一覧をコピーしてインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 4. バックエンドのソースコードをすべてコピー
COPY . .

# 5. Cloud Run の環境変数 PORT（未指定時は8000）で Uvicorn を起動
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}