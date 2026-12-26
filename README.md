# Wolfenstein: The New Order 国際版 日本語化ツール

Steamの国際版に、手持ちの日本語版の音声と字幕を入れるWindows用ツールです。映像・マップ・モデルは国際版のまま変えません。

![ツールの画面](images/before.png)

## 必要なもの

- Steam国際版と、日本語版のゲームフォルダの両方（正規に購入したもの）
- Windows 10 / 11（64bit）。Pythonのインストールは不要です
- ツールを置くドライブに約2GB（作業中だけ）、ゲームのドライブに約1GBの空き

**ゲームの音声・字幕・画像は入っていません。日本語版が無いと使えません。**

## 使い方

1. [Releases](https://github.com/rugiasu/wolfenstein-tno-japanese-tool/releases) から `TNO_JP_Tool_v1.3.zip` をダウンロードし、「すべて展開」する（緑の「Code」ボタンのZIPではありません）
2. ゲームを終了して `Start.cmd` を開く
3. 「適用するゲームフォルダ」（国際版）と「日本語版のゲームフォルダ」を選ぶ
4. 「日本語音声 + 日本語字幕」か「英語音声 + 日本語字幕」を選び、「実行」を押す
5. 「終わりました」と出たら、Steamから起動する。ゲーム内の言語は英語のままにする

署名が無いため、Windowsの警告が出ることがあります。

## 知っておいてほしいこと

- 日本語音声はハードディスクで約6分、英語音声は約10秒です。使うメモリは約70MBです
- 一時ファイルは `Start.cmd` と同じ場所だけに作り、終わるとすべて消します
- 元に戻すときは、Steamの「ゲームファイルの整合性を確認」を使います
- Steamの更新や整合性の確認をすると、日本語化は消えます。もう一度実行してください
- 英語音声 + 日本語字幕は、データの照合だけで、ゲーム内では未確認です

詳しい説明と困ったときの対処は [README.txt](README.txt) にあります。不具合は [Issues](https://github.com/rugiasu/wolfenstein-tno-japanese-tool/issues) へお願いします。

## 注意

非公式のツールです。開発元・販売元とは関係がありません。自己責任で使い、ゲームの利用規約も確かめてください。日本語にしたゲームのファイルは配布しないでください。

## ファイル形式の理解に参考にした公開資料

- [rehan-remade/universal-modder](https://github.com/rehan-remade/universal-modder)
- [Nazar-Okruzhko/ID-Tech-5](https://github.com/Nazar-Okruzhko/ID-Tech-5)

コードは使っていません。

## ライセンス

[MIT License](LICENSE) © 2026 rugiasu

対象は、rugiasu が作ったコードと説明書だけです。ReleasesのZIPに同梱しているPythonやTcl/Tkなどは、それぞれのライセンスに従います（[THIRD_PARTY.txt](THIRD_PARTY.txt)）。ゲームのデータ、ゲーム名、商標は対象外で、それぞれの権利者のものです。

## ZIPの作り方

python.org の Windows版 Python 3.13（64bit、tcl/tkあり）で、次を実行すると `dist` にZIPができます。

```
python build.py
```
