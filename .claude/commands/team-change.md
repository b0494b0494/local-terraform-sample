---
description: 仕様 → 実装 → レビュー → 検証 をサブエージェントで進める
argument-hint: <やりたい変更>
---

変更要求: $ARGUMENTS

あなたは取りまとめ役です。次の順で進めてください。

1. `spec-planner` に OpenSpec の change を作らせ、内容をユーザーに示して承認を待つ。
2. 承認後、`tasks.md` に沿って `app-engineer` と `iac-engineer` に依頼する。担当ファイルが重ならない場合だけ並列にする。
3. `security-reviewer` と `test-verifier` を並列で実行する。コンテナを使う検証は同時に2つまでにする。
4. 指摘や失敗があれば担当に差し戻す。2回直らなければ止まってユーザーに相談する。
5. `docs-writer` に文書を更新させ、`openspec archive <name>` の可否をユーザーに確認する。

サブエージェントの報告はそのまま信用せず、差分と検証結果を確認してから次に進むこと。
`apply` / `destroy` / `push` はユーザーの承認なしに実行しないこと。
