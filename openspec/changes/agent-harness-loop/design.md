## Context
3つの読み取り専用エージェント(ハーネス設計、ループ設計、批判的レビュー)の結果を統合した。指摘は静的な読解が中心で、実行して確認したのは下の「確認済み」だけ。

## 全体像
```
        ┌───────────── 外側ループ(人が承認) ─────────────┐
        │  失敗の分類 → 回帰テスト > 検査 > スキル > AGENTS.md │
        └──────────────────────────────────────────────┘
要求 → spec(人が承認) → 実装 → verify + guard ─┬ 合格 → review ─┬ pass → docs → 人
                           ↑                  └ 不合格 ┐      └ block ┐
                           └──── 修正は最大2回 ─────────┴─────────────┘
                                 超過・同一失敗の再発 → 停止して報告
ハーネス: 権限 deny/ask + PreToolUse hook + 隔離コンテナ + Stop hook
```

## Decisions
- **合否は機械で決める。** `verify.sh` は 0=合格、1=失敗、2=未完(未実施・不明な引数)。結果は `.agent-runs/<change>/verify.json`。
- **検証は取りまとめ役が直列に実行する。** 並列はレビューなど読み取りだけ。負荷を抑え、途中状態の衝突を避ける。
- **停止条件(初期値)。** 修正2回、同じ失敗署名が2回で即停止、全体45分、サブエージェント起動10回。実測して調整する。
- **不正検出は base 版の `scripts/guard.py` で行う。** テスト数の減少、assert の緩和、skip や `|| true` の追加、保護対象(`openspec/`、`verify.sh`、`guard.py`、`.claude/`、`AGENTS.md`)の変更を検出する。
- **hook は補助。** 文字列照合は回避できる。実クラスタを守る本命は、エージェントに kubeconfig を渡さないこと。
- **Stop hook は verify が速くなってから入れる。** 遅い検査を毎回走らせると作業が止まる。
- **同じ要件の実装が複数ある箇所は検査で揃える。** 通常 / Blue-Green / Helm / 静的マニフェストのずれはレビュー頼みにしない。

## 確認済みの不具合(Phase 0、修正済み)

`JWT_SECRET` は compose で必須にせず、コンテナの entrypoint で生成する(既存の起動手順と `llm-app` 単体の起動を壊さないため)。

- 72バイトを超えるデモパスワードで起動時に `ValueError`(bcrypt 5.1.0 で確認。今回の更新が原因)
- `verify.sh pyhton` が何も検査せず終了コード 0
- `JWT_SECRET` なしの compose は gunicorn 4ワーカーが別々の鍵を持つ
- Blue-Green モジュールに `DEMO_*`、Redis、DB の環境変数がない
- Helm と静的マニフェストに `securityContext` と `automountServiceAccountToken` がない
- `/metrics` が生のパスをラベルにする(エスケープなし、件数無制限)
- `DATABASE_GUIDE.md` に拒否される `query` の例が残る

## 静的読解のみの指摘(着手時に確認する)
- `ignore_changes` を外したため、切り替え後の素の `apply` で blue に戻る
- Job の Pod が Service の宛先に入る。NetworkPolicy が ingress controller を遮断する
- Advanced CI のイメージタグ不一致と `docker-compose` v1
- `test_asgi.py` の一部が 500 でも合格する。`make test-all` は存在しない `test-asgi` に依存する
- hook の入出力仕様は公式ドキュメントとの照合が必要

## Non-Goals
独自オーケストレータ、常駐・夜間ループ、CI でのエージェント自動実行、LLM 判定の多重化、担当ごとの worktree、ミューテーションテスト、カバレッジ閾値。

## Risks
- ガードが厳しすぎると正当な作業が止まる → 停止時は人が判断し、差分は自動で戻さない。
- `.claude/` の変更は権限確認が必要 → 人の承認を前提にする。
