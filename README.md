# DDMRP Strategy Simulator

DDMRP（Demand Driven Material Requirements Planning）戦略をシミュレートするWebアプリケーションです。

## 機能

- **📋 SKU俯瞰リスト**: 全社在庫マネジメントの俯瞰的な確認
- **🔍 詳細シミュレーター**: 個別SKUの詳細な在庫シミュレーション
- リアルタイムでの在庫レベル分析
- 欠品リスクと機会損失の計算
- CCC（Cash Conversion Cycle）分析

## ローカル実行方法

1. 必要なライブラリをインストール：
```bash
pip install -r requirements.txt
```

2. アプリケーションを起動：
```bash
streamlit run app.py
```

3. ブラウザで `http://localhost:8501` にアクセス

## デプロイ方法

### Streamlit Cloud（推奨）
1. GitHubリポジトリにコードをプッシュ
2. [share.streamlit.io](https://share.streamlit.io) にアクセス
3. GitHubリポジトリを選択してデプロイ

### Docker
```bash
# イメージをビルド
docker build -t ddmrp-simulator .

# コンテナを実行
docker run -p 8501:8501 ddmrp-simulator
```