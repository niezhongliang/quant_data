# 文档目录

## 核心文档

### 安装与配置
- [INSTALL.md](INSTALL.md) - 项目安装指南
- [feishu_setup.md](feishu_setup.md) - 飞书通知配置

### 使用指南
- [USAGE.md](USAGE.md) - **完整使用手册（必读）**
- [cross_repo_usage.md](cross_repo_usage.md) - 在其他仓库中调用数据接口
- [technical_indicators_guide.md](technical_indicators_guide.md) - 技术指标使用（ATR/ADX）

### 运维手册
- [OPERATIONS.md](OPERATIONS.md) - **日常运维指南**
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) - 常见问题排查

## 历史文档（archive/）

以下文档记录了项目开发过程中遇到的问题和解决方案，已归档供参考：

- **并发问题**
  - `concurrency_solution.md` - DuckDB 并发锁问题完整解决方案
  - `CONCURRENCY_QUICKSTART.md` - 快速指南
  - `PROBLEM_SOLVED.md` - 问题总结

- **数据质量**
  - `DATA_QUALITY_FIX.md` - 数据质量问题修复
  - `atr_adx_fix.md` - ATR/ADX 指标异常修复
  - `fix_duplicate_and_performance.md` - 重复数据和性能优化

- **性能优化**
  - `performance_analysis.md` - 性能分析报告
  - `update_script_comparison.md` - 更新脚本对比

- **数据库重建**
  - `rebuild_database_guide.md` - 数据库重建指南

> 💡 **提示**：这些文档保留作为技术参考，但当前系统已修复相关问题，日常使用请参考核心文档。

## 文档导航

**快速开始**：
1. [安装](INSTALL.md) → 2. [使用](USAGE.md) → 3. [跨仓库调用](cross_repo_usage.md)

**遇到问题**：
1. [常见问题](TROUBLESHOOTING.md) → 2. [运维手册](OPERATIONS.md) → 3. [历史文档](archive/)

---

📝 **文档维护原则**：
- 核心文档保持简洁、最新
- 历史问题文档归档保留
- 定期审查文档有效性
