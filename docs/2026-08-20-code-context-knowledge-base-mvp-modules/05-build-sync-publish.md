# 05 Bootstrap、Sync 与导入发布

## 原文范围

第 3.1-3.2 节、第 4.3 节、第 6.6-6.8 节，以及第 9.1、9.4 节涉及的发布和 stale 规则。

## 验证边界

覆盖 `analysis_runs`、staging 工件、`artifact_manifest`、`snapshot_catalog`、`ingest/update/detect_conflicts/check_coverage/publish/job/status`，以及 A/M/D/R 变更对应的 `stale_events`。发布前必须完成同版本、schema、稳定 ID、引用、证据、哈希、覆盖率和冲突校验；发布必须使用 parent snapshot CAS。

任务失败/取消不能污染当前 published 结果。只有完整一致的 staging 快照可以原子成为 active published 快照。

## 目录映射（仅按目录）

候选目录：`src/.../publication`、`src/.../services`、`src/.../handlers`、`migrations`、`tests/blackbox`、`tests/fixtures`。

## E2E 重点

固定 commit 做首次构建；分别制造新增、修改、删除、重命名，验证影响闭包、stale、重分析和发布。另测冲突、缺证据、覆盖率不足、hash 不一致、任务失败和并发 publish，确认 active 指针保持不变。
