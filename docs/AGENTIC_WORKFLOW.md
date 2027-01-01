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
  → app-engineer → iac-engineer
  → verify + guard(取りまとめ役が実行)
  → security-reviewer
  → 失敗は差し戻し(2回まで。同じ失敗が2回で停止)
  → docs-writer → 再検証 → [人が承認] → openspec archive
```

停止条件の全文は `.claude/commands/team-change.md`。回数や時間の上限は指示であり、機械では強制していない。

## スキル(`.agents/skills/`、`.claude/skills/` はリンク)

- `spec-driven-change`: 仕様を先に直す手順
- `security-audit`: 脆弱性の確認手順
- `terraform-verify`: apply せずに検証する
- `blue-green-release`: 承認付きの切り替え
- `openspec-*`: OpenSpec が生成(`openspec update` で更新)

## ガードレール

| 仕組み | 内容 |
|---|---|
| `.claude/settings.json` の権限 | 秘密ファイルの読み取り禁止。クラスタ変更・push・ハーネスの編集は確認 |
| PreToolUse hook(`.claude/hooks/guard.py`) | コマンドとパスを調べて拒否または確認。入力を読めないときは拒否 |
| Stop hook(`.claude/hooks/stop.py`) | 変更がある場合に `verify.sh fast` を実行し、失敗なら1回だけ差し戻す |
| `scripts/guard.py` | テストの削除・スキップ・緩和、失敗の無視、保護ファイルの変更を検出 |

どれも文字列の照合が中心で、回避できる(変数展開、別のスクリプト経由など)。guard は `assert True` への書き換えのような中身の弱体化は検出できないので、差分は人が見る。実クラスタを守るには、エージェントに kubeconfig や本物の認証情報を渡さないこと。

## 検証

```bash
scripts/verify.sh                 # すべて
scripts/verify.sh fast            # 構文と仕様だけ(Docker 不要)
scripts/verify.sh terraform       # 個別: python / terraform / spec / secrets
VERIFY_CPUS=1 VERIFY_MEMORY=512m scripts/verify.sh python
```

- 終了コードは 0=合格、1=失敗、2=未実施あり・引数の誤り。結果は `.agent-runs/verify.json`。
- コンテナには Git が無視するファイルを渡さない。テストはネットワークなしで動く。
- OpenSpec と gitleaks はホストのものを使い、なければ SKIPPED になる。

## 評価

定義やスキルを変えたら [evals/](../evals/README.md) を実行する。
