# セキュリティ監査 (2027-01-01)

対象はコミット `f6fece5`。要件は `openspec/specs/`、変更の経緯は `openspec/changes/archive/`。

## 修正済み

| 重大度 | 内容 |
|---|---|
| Critical | JWT の署名を検証せず、任意の管理者トークンを作れた |
| Critical | `/db/query` が認証なしで任意の SQL を実行した(起動できた場合) |
| High | Redis から読んだ値を `eval` していた |
| High | `/cache/clear` と `/protected` に認証がなかった |
| High | 既定パスワードのデモユーザー、直書きの秘密情報、Grafana `admin/admin` |
| High | アプリの ServiceAccount が Secret を読めた |
| High | 依存パッケージ(PyJWT、Starlette、gunicorn、requests ほか)の既知脆弱性 |
| Medium | 例外内容と DB の接続先を応答に含めていた |
| Medium | compose が DEBUG 有効のまま全インターフェースに公開していた |
| Medium | CI が `trivy-action@master` を参照していた(CVE-2026-33634 の影響を受け得る指定) |
| 不具合 | import エラー、`app:app` の解決失敗、環境名の検証失敗でアプリが起動しなかった |
| 不具合 | `terraform validate` が失敗した。Secret の値は二重に base64 化されていた |

## 残課題

- API キーが平文で DB に保存される。メモリ上のキーはワーカーごとに別。ログインのたびに増える
- ログイン失敗の制限とレート制限はプロセス内のみ(ワーカーやレプリカごとに別)
- `/traces`、`/apm/stats`、`/metrics` は認証なし。`/traces` にはユーザー名が含まれ、`/info` は内部の接続先を返す
- LLM アプリの `/traces` と `/logs` は認証なし(学習用)
- Redis は認証なし。Kubernetes では NetworkPolicy も既定で無効
- Flask の応答キャッシュは実際には保存されない。直す場合、`/info` はクライアント情報を含むためキャッシュしないこと
- Helm chart は `JWT_SECRET` がなく、DB 用 Secret も定義していない
- `terraform/k8s-manifests.yaml` も `JWT_SECRET` がなく、レプリカ間でトークンが通らない
- Prometheus / Grafana などのイメージが `latest`。`.terraform.lock.hcl` を管理していない
- Terraform の state には秘密情報が平文で入る
- `docs/` と `Makefile` などの日本語の一部が `?` に化けている

- ログイン制限は接続元アドレスで数える。NAT や Ingress の背後では全員が同じ接続元になり、1人の失敗で同じ利用者名がロックされる(信頼するプロキシの設定は未実装)
- アプリは平文 HTTP。`app_service_type` を `ClusterIP` 以外にする場合は TLS を前に置く
- `enable_network_policies=true` では LoadBalancer 経由の外部アクセスが遮断される(`kubectl port-forward` か Ingress を使う)
- マージ後のレビューで見つかった不具合のうち Phase 0 は修正済み。残りは `openspec/changes/agent-harness-loop/` を参照

## 未確認

実クラスタへの `plan` / `apply`、Helm の描画、PostgreSQL を使う経路、GitHub Actions の実行。
