# Skill 安装排查

## 源码与脚本排查

1. 按[安装步骤](../hooks/install-skill.md)核对仓库和原选择参数。用同一 `--target` 预览原操作。
2. 找不到 Python 时，按 `scripts/skills.sh` 的条件检查本机解释器。

```bash
/opt/homebrew/bin/bash -s -- <<'BASH'
# 查找本地可用解释器，不下载新版本
uv python find --system --no-python-downloads '>=3.11'
BASH
```

3. 源文件缺失时检查 `skills/<名称>/SKILL.md`、配套资源和 `packages/dev-toolkits/pyproject.toml` 的版本。目标异常时保留目录和受管清单。

## 安装与更新中断处理

- 默认安装共用父目录锁，指定目标时使用该目标的锁。遇竞争停止，保留锁文件。协作锁不能阻止其他写入，更新期间暂停其他写入者。
- 首次创建父目录或替换旧版时，导航和首项一起发布。其余子项独立发布再刷新导航。中断后先用 `skills show` 回读正式目录，再核对 `.名称.skill-stage-*` 临时副本。
- macOS/Linux 用原子目录操作。交换后若检测到旧目录变化，工具会撤回并保留现场。不能据此保证断电后的状态。
