---
name: spec-driven-change
description: このリポジトリの挙動・API・認可・インフラ構成を変えるときの手順。実装を始める前に使う。
---

1. `openspec list` と `openspec list --specs` で進行中の変更と現行仕様を確認する。
2. `openspec/changes/<name>/` を作る(`/openspec-propose`)。要件は SHALL / MUST で書き、各要件にシナリオを付ける。
3. `openspec validate <name> --strict` を通してから実装する。
4. シナリオごとにテストを追加し、`scripts/verify.sh` を通す。
5. 終わったタスクにチェックを入れ、`openspec archive <name>` で `openspec/specs/` に反映する。
