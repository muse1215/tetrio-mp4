# tetrio-mp4

TETR.IO のリプレイファイル（`.ttr` / `.ttrm`）を、TETR.IO 本体やブラウザを開かずに
動画ファイルに変換するコンソールプログラムです。ネット接続も不要です。

ダウンロードと使い方は公開ページへ:
https://muse1215.github.io/tetrio-mp4/

- OS ごとに1ファイル（プログラム＋導入／削除が一体化）
  - Mac（Apple Silicon）: `tetrio-mp4-mac.command`
  - Windows（64bit）: `tetrio-mp4-windows.cmd`
  - Linux（64bit）: `tetrio-mp4-linux.sh`
- ファイルは [Releases](https://github.com/muse1215/tetrio-mp4/releases) から配布しています
- 詳しい使い方は [使用書.md](使用書.md)

## ブラウザで変換する（インストール不要）

https://muse1215.github.io/tetrio-mp4/convert.html で、tetr.io を開かずに
このサイトのページだけで変換できます。素材もこのサイトから読み込み、
リプレイは外部に送られません（Chrome / Edge 向け、BGM・TR 取得なし）。

## GitHub Actions で変換する（任意・リポジトリ所有者用）

Actions タブの `convert` ワークフローを手動実行（workflow_dispatch）すると、
リプレイの URL を指定して GitHub 側で MP4 に変換し、成果物（artifact）として
ダウンロードできます。実行できるのはリポジトリへの書き込み権限がある人だけです。

注意: 公開リポジトリでは Actions のログと成果物は誰でも見られます。
公開したくないリプレイには使わないでください。
