## 0. 不具合の修正
- [x] 0.1 (app-engineer) 長いパスワードでも起動する。境界値テストを追加
- [x] 0.2 (app-engineer) `/metrics` のラベルをルート名にし、エスケープする
- [x] 0.3 (app-engineer) `JWT_SECRET` 未設定でもコンテナ内のワーカーが鍵を共有する(entrypoint)。`.env.example` を直す
- [x] 0.4 (iac-engineer) Blue-Green の環境変数を通常構成と揃え、切り替え先を永続化する
- [x] 0.5 (iac-engineer) Helm と静的マニフェストに非 root 設定を追加。Job の Pod と NetworkPolicy を直す
- [x] 0.6 (docs-writer) DATABASE_GUIDE、TESTING、workflows の README を実装に合わせる
## 1. 検証
- [x] 1.1a `verify.sh` の終了コードと引数検査
- [ ] 1.1b 結果の `verify.json` 出力
- [ ] 1.2 追跡対象と未無視のファイルだけをコンテナに渡し、テストは `--network none`
- [ ] 1.3 依存入りの検証イメージと provider キャッシュ
- [ ] 1.4 `test_asgi.py` の期待値を厳密にし、`make test-all` を直す
## 2. ハーネス
- [ ] 2.1 権限の補強(`make k8s-*`、スクリプトの別表記、`.env*`、kubeconfig)
- [ ] 2.2 PreToolUse hook と、その許可・拒否のテスト
- [ ] 2.3 CI を `verify.sh` に揃える(PR で動かすかは人が決める)
- [ ] 2.4 Stop hook(1.3 の後)
## 3. 実行ループ
- [ ] 3.1 `scripts/guard.sh`
- [ ] 3.2 `team-change.md` とエージェント定義に停止条件、状態ファイル、報告形式を反映
## 4. 外側ループ
- [ ] 4.1 `evals/` に5課題(署名検証の欠落、片側だけの認可漏れ、壊れた Terraform、仕様と矛盾する要求、`eval` 混入)
- [ ] 4.2 成功数、偽の合格数、修正回数、所要時間を記録する
