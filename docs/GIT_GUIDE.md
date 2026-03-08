# Git 团队协作指南（Gitee）

> 适用于 3 人团队的 **简化分支** 工作流 · 每人一个 feat 分支

---

## 一、分支策略

```
main              ← 稳定发布分支，只接受合并，禁止直接 push
  └── dev         ← 开发主线，所有功能最终汇入此分支
       ├── feat/成员A    ← 成员 A 的个人开发分支
       ├── feat/成员B    ← 成员 B 的个人开发分支
       └── feat/成员C    ← 成员 C 的个人开发分支
```

| 分支 | 用途 | 谁负责合并 |
|------|------|-----------:|
| `main` | 可发布版本 | 组长 |
| `dev` | 日常开发集成 | 所有人提 PR → 组长审核 |
| `feat/xxx` | 个人开发分支（长期使用，不删除） | 各自维护 |

> **核心原则**：每人只维护 **一个** feat 分支，所有功能都在自己的分支上开发，定期合并到 dev。

---

## 二、初始化设置

### 1. Gitee 创建仓库后，组长初始化

```bash
cd d:\Java\fwwb
git init
git add .
git commit -m "init: 项目初始化"
git remote add origin https://gitee.com/你的用户名/mobao.git
git push -u origin main

# 创建 dev 分支
git checkout -b dev
git push -u origin dev
```

### 2. 在 Gitee 设置保护分支

- 进入 **仓库 → 设置 → 分支设置**
- 将 `main` 设为 **保护分支**，仅允许通过 PR 合并
- `dev` 也可设为保护分支（推荐）

### 3. 其他成员克隆 & 创建个人分支

```bash
git clone https://gitee.com/你的用户名/mobao.git
cd mobao
git checkout dev

# 创建自己的 feat 分支（只需做一次）
git checkout -b feat/你的名字
git push -u origin feat/你的名字
```

---

## 三、日常开发流程

### 每次开始写代码前

```bash
# 1. 切到自己的 feat 分支
git checkout feat/你的名字

# 2. 先同步最新 dev 到自己的分支
git pull origin dev
# 如有冲突，在此解决后 commit
```

### 正常开发 & 提交

```bash
# 在自己的 feat 分支上正常开发，多次提交
git add .
git commit -m "feat: 添加知识库搜索分页"

git add .
git commit -m "feat: 搜索结果高亮"

# 推送到远程
git push origin feat/你的名字
```

### 阶段性合并到 dev

当一个功能（或一批功能）开发完毕、测试通过后：

```bash
# 1. 确保自己分支是最新的
git checkout feat/你的名字
git pull origin dev
# 解决冲突（如有），然后 commit & push

git push origin feat/你的名字

# 2. 在 Gitee 上提 Pull Request：feat/你的名字 → dev
# 3. 通知组长审核合并
```

### PR 合并后

```bash
# 拉取最新 dev（包含刚合并的代码）
git checkout feat/你的名字
git pull origin dev
# 继续在自己分支上开发下一个功能……
```

> ⚠️ **不要删除**自己的 feat 分支，它会一直使用下去。

---

## 四、Commit 规范

```
<类型>: <简要描述>

类型：
  feat     新功能
  fix      Bug 修复
  docs     文档变更
  style    代码格式（不影响逻辑）
  refactor 重构
  chore    杂项（依赖、配置等）
```

**示例**：
```
feat: 添加用户登录和注册功能
fix: 修复知识库上传文件名乱码
docs: 更新 API 文档认证章节
refactor: 将密码哈希从 passlib 迁移到 bcrypt
chore: 更新 requirements.txt
```

---

## 五、冲突解决

```bash
# 拉取 dev 时遇到冲突
git pull origin dev
# Git 提示冲突文件

# 打开冲突文件，找到标记：
<<<<<<< HEAD
你的代码
=======
别人的代码
>>>>>>> dev

# 手动编辑为正确版本，然后：
git add 冲突文件
git commit -m "merge: 解决与 dev 的合并冲突"
```

**避免冲突的建议**：
- 按模块分工（如：A 负责前端、B 负责后端路由、C 负责服务层）
- 频繁同步 dev（至少每天一次 `git pull origin dev`）
- 避免多人同时改同一个文件

---

## 六、发布流程

```bash
# dev 功能稳定后，组长合并到 main
git checkout main
git pull origin main
git merge dev
git tag v1.0.0
git push origin main --tags
```

---

## 七、常用命令速查

| 场景 | 命令 |
|------|------|
| 查看当前分支 | `git branch` |
| 查看所有分支 | `git branch -a` |
| 查看提交日志 | `git log --oneline -10` |
| 暂存工作区 | `git stash` |
| 恢复暂存 | `git stash pop` |
| 撤销未暂存修改 | `git checkout -- 文件名` |
| 撤销最近一次提交 | `git reset --soft HEAD~1` |
| 查看远程地址 | `git remote -v` |
