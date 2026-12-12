# Modal サーバー変換（デプロイ準備済み・未デプロイ）

Modal Starter: $0/月 + 毎月 $30 の計算クレジット（2026-12-12 公式料金で確認）。
CPU $0.047/コア時（1コア=2 vCPU）、メモリ課金あり、転送 1 TiB/月無料。
8 vCPU + 8 GiB で4分変換 ≒ $0.014 → 月約2,000件まで無料枠内（目安）。
GPU は支払い方法登録が必要なため使わない（CPU のみ）。

## オーナー手順（アカウント作成はオーナーのみ）

1. https://modal.com でアカウント作成（GitHub ログイン可）。Starter（無料）で開始。
   支払い方法の登録を求められたら、CPU のみ利用では不要なはずなのでスキップ可否を確認。
2. **支出上限を設定（公開前に必須）**: Modal ダッシュボード → Settings → Billing /
   Usage limits で、月額上限を $30 以下（推奨 $25）に設定し、予算アラートも有効化。
   上限到達で停止し、無料クレジットを超えて請求されないことを確認する。
3. トークン作成: ローカルで `pip install modal` → `modal setup`
   （ブラウザ認証。トークンは `~/.modal.toml` に保存される）。
   Muse にデプロイを任せる場合は、トークン（Token ID / Secret）をチャットに貼らず、
   Muse のセキュア入力（Secure Vault）経由で渡す。トークンは公開リポジトリに置かない。
4. デプロイ: リポジトリ直下で `modal deploy server/modal/app.py`
   表示される URL（`https://<workspace>--tetrio-mp4-convert-fastapi-app.modal.run`）を控える。
5. `server.html` の `API_BASE` にその URL を設定して push（GitHub Pages 反映）。
6. 実リプレイで1件変換し、速度（Mac 約1.0倍と比較）と Modal ダッシュボードの
   使用額を確認してから公開リンクを出す。

## 仕様・制限（app.py）

- `POST /jobs`（.ttrm/.ttr、最大20MB）→ `GET /jobs/{id}` で進捗 →
  `GET /jobs/{id}/download` で MP4（3日間保持・再ダウンロード可）
- 変換は 8 vCPU / 8 GiB、並列 `--jobs 8`、同時最大2件（`MAX_CONCURRENT`）
- タイムアウトは6時間（非同期ジョブでHTTP接続に依存しない。ページを閉じても継続）
- ジョブIDをブラウザの localStorage に保存し、同じPCで開き直すと進捗・完成結果を再表示（進捗ゲージもサーバー側に保存）
- 同一IP: 同時1件、1時間6件まで（`RATE_LIMIT_PER_HOUR`、ベストエフォート）
- CORS は `https://muse1215.github.io` のみ許可
- 変換バイナリは GitHub Release v1 の Linux 単体ファイルをイメージビルド時に導入
  （新リリース時は `RELEASE` URL を更新）

## 注意

- 無料クレジット切れ・支出上限到達時は変換が止まる（フロントはエラー表示）。
  その間はブラウザ版／ダウンロード版へ誘導する文言を server.html に入れてある。
- 速度は未実測。8 vCPU でも Mac（8並列+HWエンコード）と同等〜やや遅い可能性がある。
  速くしたい場合は cpu を 16 に上げる（コスト約2倍、無料枠は月約1,000件）。
