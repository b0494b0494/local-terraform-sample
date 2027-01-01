# AGENTS.md — このリポジトリで作業するエージェント向けの指示

Terraform + Kubernetes をローカルで練習するためのサンプル。Flask(`app.py`)、FastAPI(`app_asgi.py`)、LLM デモ(`llm_app.py`)の3アプリと、`terraform/`、`modules/`、`helm/` がある。

## 進め方(仕様駆動)

1. 挙動・セキュリティ・インフラ構成を変える前に、`openspec/specs/` を読む。
2. 変更は `openspec/changes/<name>/` に proposal / design / tasks / 差分仕様として書く(`/openspec-propose`)。誤字修正など挙動が変わらないものは不要。
3. 実装する(`/openspec-apply-change`)。
4. `scripts/verify.sh` を通す(終了コード 0 が合格、2 は未完)。同じ失敗が2回続くか、修正が2回を超えたら、止まって報告する。テストを弱めて通さない。
5. 完了したら `/openspec-archive-change` で仕様に反映する。

役割分担とコマンドは `docs/AGENTIC_WORKFLOW.md`。

## 守ること

- 秘密情報(パスワード、トークン、鍵、`.env`、`*.tfstate`、`*.tfvars`、kubeconfig)を読まない・書かない・出力しない。値は環境変数か `random_password` から渡す。
- `terraform apply` / `destroy`、`kubectl delete`、`git push`、`scripts/blue-green-*.sh` は、ユーザーの明示的な承認なしに実行しない。
- Flask と FastAPI の両方に同じ認可ルールを適用する。
- クライアントから受け取った SQL・コードを実行しない(`eval` 禁止)。
- エラー応答に例外の内容を含めない。詳細はログに出す。
- 検証は Docker コンテナで行い、CPU とメモリに上限を付ける。他プロジェクトのコンテナに触れない。

## よく使うコマンド

```bash
scripts/verify.sh            # テスト・仕様・Terraform・秘密情報の検査(結果は .agent-runs/verify.json)
scripts/verify.sh fast       # 構文と仕様だけ(Docker 不要)
docker compose up -d --build # ローカル起動(ログインには DEMO_ADMIN_PASSWORD が必要)
```

## 注意点

- `app/` パッケージが `app.py` を隠すため、WSGI は `wsgi:app` を使う。
- `migration.py` は初期化コンテナでも実行される。失敗時は非ゼロで終了する必要がある。
