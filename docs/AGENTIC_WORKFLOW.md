# エージェント構成

指示の正本は [AGENTS.md](../AGENTS.md)。Claude Code は `CLAUDE.md` 経由で、ほかのツールは `AGENTS.md` を直接読む。

## 役割(`.claude/agents/`)

| エージェント | 担当 | コードの変更 |
|---|---|---|
| spec-planner | OpenSpec の change を作る | しない |
| app-engineer | Python アプリとテスト | する |
| iac-engineer | Terraform / Kubernetes / Helm | する |
| security-reviewer | 脆弱性レビュー | しない |
| test-verifier | テストと起動確認 | しない |
| docs-writer | README と docs | 文書のみ |

## 流れ

```
/team-change <要求>
  spec-planner → [人が承認]
  → app-engineer / iac-engineer(ファイルが重ならなければ並列)
  → security-reviewer + test-verifier(並列)
  → 失敗は差し戻し(2回まで)
  → docs-writer → [人が承認] → openspec archive
```

小さな変更はサブエージェントを使わず、1つのセッションで進めてよい。並列にするとトークンと Docker の負荷が増える。

`tools` の制限はファイル編集ツールを外すだけで、Bash からの書き込みは防げない。レビュー担当の「変更しない」は指示による約束なので、差分を確認すること。

## スキル(`.agents/skills/`、`.claude/skills/` はリンク)

- `spec-driven-change`: 仕様を先に直す手順
- `security-audit`: 脆弱性の確認手順
- `terraform-verify`: apply せずに検証する
- `blue-green-release`: 承認付きの切り替え
- `openspec-*`: OpenSpec が生成(`openspec update` で更新)

## ガードレール

`.claude/settings.json` で、秘密情報ファイルの読み取りを禁止し、`apply` / `destroy` / `delete` / `push` などは確認を求める。コマンドの書き方を変えると一致しないことがあるため、これだけに頼らない。

## 検証

```bash
scripts/verify.sh                 # すべて
scripts/verify.sh terraform       # 個別: python / terraform / spec / secrets
VERIFY_CPUS=1 VERIFY_MEMORY=512m scripts/verify.sh python
```

テストと Terraform はコンテナで順番に実行する(既定は 2 CPU / 1GB)。OpenSpec と gitleaks はホストにあれば使い、なければ SKIPPED と表示する。終了コードは 0=合格、1=失敗、2=未実施あり・引数の誤り。
