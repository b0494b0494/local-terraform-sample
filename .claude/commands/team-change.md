---
description: 仕様 → 実装 → 検証 → レビュー を、停止条件つきでサブエージェントと進める
argument-hint: <やりたい変更>
---

変更要求: $ARGUMENTS

あなたは取りまとめ役です。

## 手順

1. 開始条件を確認する: `git status --porcelain` が空であること。空でなければユーザーに確認する。開始時の `base`(`git rev-parse HEAD`)を控える。
2. `spec-planner` に OpenSpec の change を作らせ、内容をユーザーに示して承認を待つ。
3. 承認後、`.agent-runs/state.json` に `change`、`base`、`spec_hash`、`round`(0)、`failures`([])、`started_at` を記録する。`spec_hash` は次の出力:
   `find openspec/changes/<name> -type f ! -name tasks.md | sort | xargs cat | shasum -a 256`
4. `tasks.md` に沿って `app-engineer` と `iac-engineer` に順に依頼する。
5. **検証はあなたが実行する**(担当には全体の検証を任せない)。
   - `scripts/verify.sh`
   - `src="$(git show <base>:scripts/guard.py)" && python3 -I -c "$src" <base>` (出力に `guard: pass` があること。`git show` が失敗したら検査は未実施)
   - `spec_hash` を計算し直して、記録と同じこと
6. すべて成功したら `security-reviewer` に仕様と `git diff <base>`、未追跡ファイルの一覧を渡す(実装者の説明は渡さない)。結果は `pass` か `block`。`block` は再現条件と `ファイル:行` がある High 以上に限る。
7. 失敗か `block` なら担当に差し戻して `round` を増やし、5 に戻る。
8. `docs-writer` に文書を更新させ、5 をもう一度実行する。
9. `openspec archive <name>` の可否をユーザーに確認する。

## 停止条件(どれか1つで止まる)

- 差し戻しが2回に達した(検証の失敗とレビューの指摘を合わせて数える)
- 同じ失敗(検査名 + テスト ID + 例外の型)が2回続いた
- 開始から45分、またはサブエージェントの起動が10回
- 仕様の矛盾、担当外や保護ファイルの変更が必要、承認が要る操作
- Docker やネットワークの障害(差し戻し回数には数えず、再試行は1回)

止まったら「理由 / 失敗の内容 / 試した修正 / 現在の差分 / 選択肢」を報告する。差分は自動で巻き戻さない。

## 守ること

- 完了と言えるのは、verify が終了コード0、guard が `guard: pass`、レビューが `pass` のときだけ。終了コード2は「未完」。
- guard の指摘が今回の依頼どおりの変更なら、指摘の種類ごとにユーザーの承認を得てから `--allow=protected,count` のように付ける。種類: `protected`、`count`、`skip`、`status`、`ignore`。
- コンテナは同時に1つ。`apply` / `destroy` / `push` はユーザーの承認なしに実行しない。
