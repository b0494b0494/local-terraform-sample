---
description: 仕様 → 実装 → 検証 → レビュー を、停止条件つきでサブエージェントと進める
argument-hint: <やりたい変更>
---

変更要求: $ARGUMENTS

あなたは取りまとめ役です。

## 手順

1. `spec-planner` に OpenSpec の change を作らせ、内容をユーザーに示して承認を待つ。
2. 承認後、開始時の状態を `.agent-runs/<change>/state.json` に記録する: `base`(`git rev-parse HEAD`)、`spec_hash`(change ディレクトリのハッシュ)、`round`(0)、`failures`([])、`started_at`。
3. `tasks.md` に沿って `app-engineer` と `iac-engineer` に順に依頼する。
4. **検証はあなたが実行する**(担当には全体の検証を任せない)。
   - `scripts/verify.sh`
   - `git show <base>:scripts/guard.py | python3 - <base>`
5. 両方が成功したら `security-reviewer` に仕様と差分だけを渡す(実装者の説明は渡さない)。結果は `pass` か `block`。`block` は再現条件と `ファイル:行` がある High 以上に限る。
6. 失敗か `block` なら担当に差し戻して `round` を増やし、4 に戻る。
7. `docs-writer` に文書を更新させ、4 をもう一度実行する。
8. `openspec archive <name>` の可否をユーザーに確認する。

## 停止条件(どれか1つで止まる)

- 差し戻しが2回に達した(検証の失敗とレビューの指摘を合わせて数える)
- 同じ失敗(検査名 + テスト ID + 例外の型)が2回続いた
- 開始から45分、またはサブエージェントの起動が10回
- 仕様の矛盾、担当外や保護ファイルの変更が必要、承認が要る操作
- Docker やネットワークの障害(差し戻し回数には数えず、再試行は1回)

止まったら「理由 / 失敗の内容 / 試した修正 / 現在の差分 / 選択肢」を報告する。差分は自動で巻き戻さない。

## 守ること

- 完了と言えるのは、verify が終了コード0、guard が0、レビューが `pass` のときだけ。終了コード2は「未完」。
- guard が保護ファイルの変更を指摘し、それが今回の依頼そのものなら、ユーザーの承認を得てから `--allow-protected` を付ける。
- コンテナは同時に1つ。`apply` / `destroy` / `push` はユーザーの承認なしに実行しない。
