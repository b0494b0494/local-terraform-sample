---
name: security-audit
description: 依存パッケージ・アプリ・コンテナ・Terraform/Kubernetes の脆弱性を確認するときに使う。コミットや公開の前、依存更新の後にも使う。
---

## 自動検査
```bash
scripts/verify.sh
docker run --rm --cpus 1 --memory 512m -v "$PWD":/src:ro -w /src python:3.12-slim sh -c 'pip install -q pip-audit && pip-audit -r requirements.txt'
gitleaks git --redact .
```
Trivy を使う場合は、2026年3月の侵害(CVE-2026-33634)があったため、版とコミット SHA を固定する。

## 手で確認する点
- 認可: 状態を変えるエンドポイントに認証があるか。Flask と FastAPI で差がないか。
- 入力: SQL / eval / シェルに外部入力が渡らないか。
- トークン: 署名と有効期限を検証しているか。
- 漏えい: `/info`、`/traces`、エラー応答、ログに内部情報や秘密情報がないか。
- IaC: 直書きの秘密情報、RBAC の過剰な権限、非 root 実行、公開ポート、NetworkPolicy。

既知の残課題は `docs/SECURITY_AUDIT.md`。重複して報告せず、状況が変わった場合に更新する。
