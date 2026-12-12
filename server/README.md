# サーバー変換（性能差なし）検討・試作

要件: どの環境でも同じ速度、利用者PCより速い、一般公開。
変換実体: Node描画+ffmpeg、数分のCPU、素材約200MB、出力数十〜数百MB。

## 比較（2026-12時点）
| 候補 | 無料枠 | 変換可否 |
|---|---|---|
| Cloudflare Workers | 10万req/日、CPU 10ms/回、128MB | 不可（ffmpeg実行不可、CPU桁違い） |
| Cloudflare Containers | なし（Workers Paid $5/月〜、375 vCPU分等込み、超過 $0.072/vCPU時） | 可。4vCPU standard-4。1変換数分で数セント。R2(10GB無料、egress無料)+Queuesと相性良 |
| Vercel Functions Hobby | 300秒/回、1vCPU/2GB、Active CPU 4時間/月、payload 4.5MB | 実質不可（1vCPUで遅い、出力返却不可、月4時間で枯渇、非商用限定） |
| GAS | 6分/回、UrlFetch 50MB、ffmpegなし | 不可（受付プロキシ用途のみ） |
| GitHub Actions 公開repo | 標準runner(4core)無料・無制限、6時間/job、並列可 | 可。ただしログ/artifactが全公開、汎用計算利用は規約リスク、起動は権限者のみ |
| GitHub Actions 非公開repo | 無料枠2,000分/月(2core)、超過$0.006/分 | 可。ログ非公開。2coreはMac(8並列)より遅い。ラウンド並列で短縮可 |
| Oracle Always Free | ARM 2OCPU/12GB(旧4/24)、200GB | 可だが要アカウント登録(カード)、容量不足・回収リスク、2OCPUはMacより遅い |
| VPS(Hetzner等) | 約€4〜5/月で2vCPU | 均一だがMacより速くはない。8vCPU級は€15〜30/月 |

## 結論
無料で「均一かつMacより速い」は成立しない。無料枠は1〜4vCPU級で、Mac実機(8並列・HWエンコード)以下。
成立させる有料最小構成: Cloudflare Workers Paid $5/月 + Containers(4vCPUを必要時だけ起動、変換1件数セント)
+ R2(入出力、egress無料) + Queues/Turnstile(濫用対策)。利用者PC性能に依存せず、並列コンテナで高速化も可能。

## 試作（このフォルダ）
無料で試せる代替として「受付プロキシ→GitHub Actions」方式を実装済み（未デプロイ）。
- worker.js: Cloudflare Worker。Turnstile検証・IPレート制限・サイズ制限のうえ、
  秘密トークンで repository_dispatch を送る。トークンは利用者に見えない。
- 入力リプレイはR2等に置き、署名URLを渡す想定。出力はartifact。
- 公開repoではログ/artifactが誰でも見えるため、変換専用の非公開repo推奨。
  その場合2core・月2,000分無料枠が上限（1変換約4分なら月約500件）。
デプロイにはCloudflareアカウント（無料）作成と、GitHubトークンのWorker secret登録が必要。
