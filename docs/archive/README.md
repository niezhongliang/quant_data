# 历史文档归档

> 项目开发过程中遇到的问题和解决方案记录

## 说明

本目录存放项目开发过程中遇到并解决的问题文档。这些问题**已经修复**，系统当前运行正常。

文档保留的目的：
- 📚 技术参考：了解问题根因和解决思路
- 🔍 故障排查：遇到类似问题时查阅
- 📖 历史记录：项目演进过程
- 🎓 学习材料：技术实现细节

---

## 文档分类

### 1. 并发问题

#### [PROBLEM_SOLVED.md](PROBLEM_SOLVED.md) - DuckDB 并发锁冲突完整解决方案 ⭐

**问题**：Streamlit 运行时，其他程序查询报 DuckDB 锁错误

**解决**：创建只读副本数据库，物理隔离读写操作

**关键点**：
- 只读副本机制
- 自动同步策略
- 并发测试验证

**状态**：✅ 已完全解决

---

#### [concurrency_solution.md](concurrency_solution.md) - 并发问题详细技术方案

**内容**：
- 3种解决方案对比
- 详细配置步骤
- 性能监控方法
- 常见问题排查

**状态**：✅ 已实施

---

#### [CONCURRENCY_QUICKSTART.md](CONCURRENCY_QUICKSTART.md) - 并发问题快速指南

**内容**：5分钟快速了解并发问题和解决方案

**状态**：✅ 已解决

---

### 2. 数据质量问题

#### [DATA_QUALITY_FIX.md](DATA_QUALITY_FIX.md) - 数据质量问题综合修复 ⭐

**问题**：
1. 同一日期重复数据（前复权 + 未复权）
2. ATR/ADX 指标异常（价格跳跃）
3. Parquet Schema 不一致

**解决**：
- 去重策略：`drop_duplicates(subset=["trade_date", "symbol"], keep="last")`
- Schema 统一：`year` 列固定为 `int32`
- 数据验证：重建数据库时严格检查

**状态**：✅ 已修复

---

#### [atr_adx_fix.md](atr_adx_fix.md) - ATR/ADX 指标异常修复

**问题**：ATR 值异常大（20+），ADX 计算错误

**根因**：底层数据混合了复权和未复权数据，导致价格跳跃

**解决**：
- 修复数据去重逻辑
- 重建数据库
- Dashboard 添加数据质量警告

**状态**：✅ 已修复

---

#### [fix_duplicate_and_performance.md](fix_duplicate_and_performance.md) - 重复数据和性能优化

**问题**：
1. 数据重复
2. 更新速度慢

**解决**：
- 优化 `save_parquet` 去重逻辑
- 多线程解压
- 多进程复权计算

**状态**：✅ 已优化

---

### 3. 性能优化

#### [performance_analysis.md](performance_analysis.md) - 性能分析报告

**内容**：
- 查询性能基准
- 更新速度分析
- 瓶颈识别
- 优化建议

**结果**：
- 查询：< 50ms
- 增量更新：1-2 分钟
- 全量更新：5-10 分钟

**状态**：✅ 已优化

---

#### [update_script_comparison.md](update_script_comparison.md) - 更新脚本对比

**内容**：
- 原版 vs 优化版对比
- 核心优化点
- 性能测试结果
- 使用建议

**优化点**：
1. 增量更新（6x 提速）
2. reindex 代替 merge（2.5x 提速）
3. 智能并发

**状态**：✅ 已采用优化版

---

### 4. 数据库维护

#### [rebuild_database_guide.md](rebuild_database_guide.md) - 数据库重建指南

**用途**：
- 数据质量问题严重时重建
- 数据库损坏恢复
- 全面数据验证

**特点**：
- 严格模式（发现问题立即停止）
- 完整数据验证
- 自动备份

**状态**：✅ 可用，按需使用

---

## 问题时间线

```
2026-01-13
├── 发现数据重复问题
└── 解决：优化去重逻辑

2026-01-15
├── 发现 ATR/ADX 异常
├── 根因：价格跳跃（混合数据）
└── 解决：修复复权流程

2026-01-16
├── 发现 ArrowTypeError
├── 根因：Schema 不一致
└── 解决：统一 Schema

2026-01-17
├── 发现性能下降
└── 解决：优化更新脚本

2026-01-18
├── 发现并发锁冲突
└── 解决：只读副本机制

2026-01-18
└── 文档重构归档
```

---

## 如何使用这些文档

### 遇到类似问题时

1. **快速查阅**：根据问题分类找到对应文档
2. **理解根因**：了解问题本质
3. **参考方案**：查看解决步骤
4. **检查状态**：确认当前系统是否已修复

### 学习技术实现

- **并发处理**：参考 `concurrency_solution.md`
- **数据清洗**：参考 `DATA_QUALITY_FIX.md`
- **性能优化**：参考 `performance_analysis.md`
- **数据库维护**：参考 `rebuild_database_guide.md`

### 排查新问题

如果遇到新问题：
1. 先查阅历史文档，看是否类似
2. 参考解决思路和方法
3. 查看 [TROUBLESHOOTING.md](../TROUBLESHOOTING.md)
4. 查看 [OPERATIONS.md](../OPERATIONS.md)

---

## 文档索引

### 按重要性

| 重要性 | 文档 | 说明 |
|--------|------|------|
| ⭐⭐⭐ | [PROBLEM_SOLVED.md](PROBLEM_SOLVED.md) | 并发问题完整解决 |
| ⭐⭐⭐ | [DATA_QUALITY_FIX.md](DATA_QUALITY_FIX.md) | 数据质量综合修复 |
| ⭐⭐ | [concurrency_solution.md](concurrency_solution.md) | 并发详细方案 |
| ⭐⭐ | [performance_analysis.md](performance_analysis.md) | 性能优化 |
| ⭐ | [atr_adx_fix.md](atr_adx_fix.md) | 指标修复 |
| ⭐ | [update_script_comparison.md](update_script_comparison.md) | 脚本对比 |

### 按问题类型

**并发相关**：
- [PROBLEM_SOLVED.md](PROBLEM_SOLVED.md)
- [concurrency_solution.md](concurrency_solution.md)
- [CONCURRENCY_QUICKSTART.md](CONCURRENCY_QUICKSTART.md)

**数据质量**：
- [DATA_QUALITY_FIX.md](DATA_QUALITY_FIX.md)
- [atr_adx_fix.md](atr_adx_fix.md)
- [fix_duplicate_and_performance.md](fix_duplicate_and_performance.md)

**性能优化**：
- [performance_analysis.md](performance_analysis.md)
- [update_script_comparison.md](update_script_comparison.md)

**维护修复**：
- [rebuild_database_guide.md](rebuild_database_guide.md)

---

## 当前系统状态

### ✅ 已解决的问题

| 问题 | 状态 | 验证方法 |
|------|------|----------|
| 并发锁冲突 | ✅ 已解决 | `python tests/test_concurrency.py` |
| 数据重复 | ✅ 已解决 | 自动去重 |
| ATR/ADX 异常 | ✅ 已解决 | Dashboard 查看 |
| Schema 不一致 | ✅ 已解决 | 统一为 int32 |
| 更新性能慢 | ✅ 已优化 | 1-2分钟完成 |

### 📊 性能指标

| 指标 | 目标 | 当前 |
|------|------|------|
| 查询响应 | < 100ms | < 50ms ✅ |
| 增量更新 | < 5分钟 | 1-2分钟 ✅ |
| 并发查询 | 无阻塞 | 支持 ✅ |

---

## 相关文档

### 核心文档（日常参考）

- [USAGE.md](../USAGE.md) - 使用手册
- [OPERATIONS.md](../OPERATIONS.md) - 运维指南
- [TROUBLESHOOTING.md](../TROUBLESHOOTING.md) - 故障排查

### 历史文档（本目录）

供技术参考和问题排查

---

## 文档维护

### 归档原则

文档移入 archive/ 的条件：
1. ✅ 问题已完全解决
2. ✅ 解决方案已集成到系统
3. ✅ 核心文档已更新
4. ✅ 不再需要频繁查阅

### 保留原因

- 技术参考价值
- 故障排查依据
- 项目历史记录
- 新人学习材料

### 定期审查

每季度审查一次：
- 是否仍有参考价值
- 是否需要更新说明
- 是否可以移除

---

**总结**：这些文档记录了项目成长过程，虽然问题已解决，但经验值得保留。
