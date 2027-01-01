## Why
アプリが import 時に失敗して起動できず、起動できたとしても JWT の署名が未検証で誰でも管理者になれる。任意 SQL の実行、Redis の値の `eval`、直書きの秘密情報もある。Terraform は `validate` に失敗する。

## What Changes
- 起動を妨げる不具合を直し、gunicorn 用に `wsgi.py` を追加する
- JWT を PyJWT で署名・期限検証する
- **BREAKING** `/db/query` は管理者専用で、名前付きクエリのみ受け付ける
- **BREAKING** `/cache/clear` と `/protected` は認証必須
- **BREAKING** デモユーザーは `DEMO_ADMIN_PASSWORD` / `DEMO_USER_PASSWORD` を設定したときだけ有効
- 依存パッケージを既知脆弱性のない版に更新する
- Terraform の秘密情報を生成値にし、RBAC から Secret の読み取りを外し、非 root で実行する

## Capabilities
### New Capabilities
- `authentication`: トークン検証とデモ資格情報
- `operations-api`: 管理系エンドポイントと情報公開の範囲
- `infrastructure`: Terraform / Kubernetes の安全な既定値

### Modified Capabilities
なし(既存仕様はない)

## Impact
`app*.py`、`app/`、`auth_pkg/`、`routes/`、`terraform/`、`modules/`、`Dockerfile`、`docker-compose.yml`、テスト、CI。
