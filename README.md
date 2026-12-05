# Step by Step

GitHub Pages で公開する個人サイトです。静的ファイルは Python 3 の標準ライブラリで生成します。 [公開サイト](https://two-pack.github.io/)

## リポジトリ構成

```text
.
├── AGENTS.md              # 作業ルール
├── site.json              # サイト設定
├── content/
│   ├── posts/             # 記事のメタデータと HTML 本文
│   └── pages/             # 固定ページ
├── static/
│   ├── assets/            # CSS・画像
│   └── profile/           # プロフィールと素材（/profile/）
├── templates/             # 共通レイアウトとページ別テンプレート
├── scripts/
│   ├── build.py           # サイト生成
│   └── check.py           # サイト検証
├── public/                # GitHub Pages に配信する生成済みファイル
└── .github/
    └── workflows/
        ├── site.yml       # CI と GitHub Pages への配信
        ├── verify-lockfile.yml  # actions.lock の検証
        └── actions.lock   # Actions の依存を固定するロックファイル
```

記事の `meta.json` では、省略できる項目として `description`（検索結果などの説明文。省略すると本文の冒頭）と `language`（省略すると `site.json` の値）を指定できます。

## ローカルで生成・確認する

```sh
python3 scripts/build.py
python3 scripts/check.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
```

表示は `http://127.0.0.1:8000/` で確認できます。

## CI と公開

CI は `staging` への変更を含め、サイトの生成結果と内部リンクを検証します。GitHub Actions が `main` の `public/` を GitHub Pages に配信します。

ワークフローで使う Actions は `.github/workflows/actions.lock` で固定しています。Actions を追加・変更したら `gh actions-lock` でロックファイルを更新します（拡張機能は `gh extension install github/gh-actions-lock`）。
