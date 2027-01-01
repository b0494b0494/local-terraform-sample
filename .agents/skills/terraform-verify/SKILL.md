---
name: terraform-verify
description: terraform/ や modules/ を変更したときに、クラスタなし・apply なしで検証する。
---

`scripts/verify.sh terraform` を実行する。ローカルに terraform がなければ `hashicorp/terraform` イメージを CPU・メモリ上限付きで使う。

- `init -backend=false` → `validate` → `fmt -check` → Blue/Green と追加機能の有無それぞれで `plan`(コンテナ内には kubeconfig がないため、クラスタには接続しない)。作業はコンテナ内のコピーで行い、状態ファイルを作らない。
- `validate` はクラスタ側の問題(StorageClass、CNI、イメージの有無)を検出しない。必要なら「未確認」と報告する。
- `plan` / `apply` はユーザーの kubeconfig を使うため、承認を得てから実行する。
