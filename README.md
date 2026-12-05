# Step by Step

[Step by Step](https://two-pack.github.io/) は GitHub Pages で公開する個人サイトです。記事とテンプレートから Python 3 の標準ライブラリで静的ファイルを生成し、`public/` を公開します。

## 記事を書く

記事は `content/posts/YYYY-MM-DD-slug/` に置きます。`meta.json` に `title`、`date`（`YYYY-MM-DD`）、`path` を記入し、`body.html` を AI と一緒に編集します。新規記事の公開パスは `/YYYY/MM/DD/slug.html` とし、公開済み記事のパスは維持します。

- **直接投稿**では `body.html` に本文を書きます。見出し、コードブロック、画像の代替テキストを確認してください。
- **外部記事の紹介**では `meta.json` の `source_url` に元記事の HTTP(S) URL を記入し、`body.html` に短い紹介を書きます。ページには元記事へのリンクが表示されます。既存のリダイレクト記事を編集するときは、リダイレクト設定、転送先、手動で開けるリンクを維持します。

## リポジトリ構成

| パス | 役割 |
| --- | --- |
| `site.json` | サイト名、公開オリジン、既定言語 |
| `content/posts/` | 記事のメタデータと HTML 本文 |
| `content/pages/` | About などの固定ページ |
| `static/` | CSS、画像、プロフィールなどの静的ファイル |
| `templates/` | 共通レイアウトとページ別テンプレート |
| `scripts/build.py` | 静的ファイルの生成 |
| `scripts/check.py` | 生成結果とサイト内参照の検証 |
| `public/` | コミット済みの公開ファイル |

`static/` の階層は `public/` にそのまま反映されます。記事画像は `static/assets/` に置き、`/assets/…` で参照します。プロフィールの HTML・CSS・画像は `static/profile/` にあり、[プロフィール](https://two-pack.github.io/profile/) と `/profile/assets/` 配下の既存 URL で公開します。

共通レイアウトとページ別の HTML 断片は `string.Template.substitute` で組み立てます。生成スクリプトはタイトルなどのテキストと属性値をエスケープし、記事の HTML 本文を所定の位置に差し込みます。記事一覧と Atom フィードは記事メタデータから生成します。未定義のテンプレート変数、公開パスの重複、静的素材との衝突、公開ディレクトリ外への出力は生成エラーになります。

## ローカルで生成・確認する

リポジトリのルートで実行します。

```sh
python3 scripts/build.py
python3 scripts/check.py
python3 -m http.server 8000 --bind 127.0.0.1 --directory public
```

ブラウザで `http://127.0.0.1:8000/` を開き、変更したページと記事一覧を確認します。ソースと再生成した `public/` は同じ PR に含めます。

## CI と公開

1. 作業ブランチから `staging` に PR を開きます。CI は空の一時ディレクトリに再生成し、ファイル一覧と内容がコミット済みの `public/` と一致することを確認します。
2. CI はメタデータ、公開パス、必須ページ、`/feed.xml`、サイト内リンク、画像、CSS、リダイレクト先を検証します。`/profile/` の HTML と素材も対象です。外部リンクは形式を検証し、外部サービスへの接続は不要です。
3. 必須チェックが通った変更を `staging` に取り込みます。公開するときは同じリポジトリの `staging` から `main` に PR を開きます。`main` では PR の送信元と CI の成功が必須です。
4. GitHub Actions が `main` の `public/` を GitHub Pages のサイトルートに配信します。
