# 🎓 个人中心功能 - 快速开始指南

## 📋 实现总结

已为"墨韵书卷 AI教学智能体"项目完成**教师身份卡与个人中心**功能实现。该功能使 AI 系统能够理解和适应每位教师的独特教学风格和需求，生成"量身定制"的课件。

---

## 🚀 核心功能

### 1️⃣ 个人中心页面 (`/profile`)
- **左侧**：实时身份卡预览卡
- **右侧**：完整信息编辑表单
- 支持编辑的字段：
  - 基本信息：姓名、性别、年龄、头像、简介
  - 教学信息：学校、部门、教学年限、教授年级/学科、教学风格、资格认证
  - 联系方式：电话

### 2️⃣ 左下角用户卡片
- 应用任何页面左下角浮窗显示
- 快速预览用户信息
- 可展开查看更多信息
- 点击"编辑资料"跳转个人中心

### 3️⃣ AI 个性化定制
- 系统可读取用户教学风格
- 根据教授年级/学科自动调整课件
- 支持教学方法个性化

---

## 📦 文件清单

### 后端新增/修改
```
✏️  backend/app/models/db.py              - 数据库模型（+13个字段）
✏️  backend/app/models/schemas.py        - API模型（+2个新类）
✨  backend/app/routers/user_router.py   - 用户API路由（新建）
✏️  backend/app/main.py                   - 注册路由
✨  backend/migrate_users_table.sql       - 数据库迁移脚本（新建）
```

### 前端新增/修改
```
✨  frontend/src/views/ProfileView.vue    - 个人中心页面（新建）
✨  frontend/src/components/UserCard.vue  - 用户卡片组件（新建）
✏️  frontend/src/api/index.js             - API接口（+userApi）
✏️  frontend/src/router/index.js          - 路由配置（+/profile）
✏️  frontend/src/App.vue                  - 集成UserCard组件
```

### 文档
```
✨  docs/USER_CENTER_GUIDE.md            - 详细功能指南（新建）
📄  此文件                               - 快速开始指南
```

---

## 🔧 快速部署

### 1. 数据库迁移（现有项目）

如果你有现有的 PostgreSQL 数据库：

```bash
# 方式一：使用 SQL 文件
psql -U username -d edu_agent -f backend/migrate_users_table.sql

# 方式二：直接执行 SQL 命令
psql -U username -d edu_agent
# 然后复制 migrate_users_table.sql 内容执行
```

**新建项目**会通过 SQLAlchemy 自动创建所有字段，无需手动迁移。

### 2. 后端启动

```bash
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

后端将在 `http://localhost:8000` 运行

### 3. 前端启动

```bash
cd frontend
npm install
npm run dev
```

前端将在 `http://localhost:5173` 运行

---

## 💻 API 端点

| 方法 | 端点 | 说明 |
|------|------|------|
| GET | `/api/user/profile` | 获取当前用户资料 |
| PUT | `/api/user/profile` | 更新用户资料 |
| GET | `/api/user/public/card` | 获取用户卡片数据 |
| GET | `/api/user/{user_id}/profile` | 获取他人资料 |
| POST | `/api/user/profile/complete-setup` | 首次设置信息 |

### 示例：获取用户资料

```bash
curl -H "Authorization: Bearer {token}" \
  http://localhost:8000/api/user/profile
```

### 示例：更新用户资料

```bash
curl -X PUT \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{
    "display_name": "李老师",
    "gender": "女",
    "age": 35,
    "subjects": ["数学", "物理"],
    "grade_levels": ["初一", "初二"],
    "teaching_style": "启发式教学，重点培养学生逻辑思维",
    "school": "北京中学",
    "teaching_experience": 15
  }' \
  http://localhost:8000/api/user/profile
```

---

## 🎯 使用流程

### 用户视角

1. **登录后** → 看到左下角用户卡片
2. **点击卡片** → 展开查看更多信息或点击"编辑资料"
3. **进入个人中心** (`/profile`) → 编辑各项信息
4. **填写关键信息**：
   - ✅ 显示名称（必填）
   - ✅ 教授年级（必填）
   - ✅ 教授学科（必填）
   - ℹ️ 其他字段可选
5. **点击保存** → 信息已更新

### AI 系统视角

```python
# 生成课件时读取用户信息
user = await db.get(DBUser, user_id)

# 构建提示词，融入用户风格
prompt = f"""
根据用户教学特点生成课件：
- 教学风格：{user.teaching_style}
- 教授年级：{', '.join(user.grade_levels)}
- 教授学科：{', '.join(user.subjects)}
- 教学经验：{user.teaching_experience}年

生成相应的教学内容...
"""
```

---

## 🎨 功能特性亮点

### ✨ 实时预览
编辑时左侧卡片实时显示修改效果

### 📱 响应式设计
完全支持手机、平板、桌面各种设备

### ✅ 表单验证
- 必填项检查
- 错误提示
- 成功提示

### 🎯 直观界面
- 标签式选择年级/学科
- 清晰的分组布局
- 友好的交互反馈

### 🔐 权限控制
- 用户只能编辑自己的资料
- 他人资料为公开只读模式

---

## 📊 数据结构

### 用户表新增字段

```sql
-- 基本信息
gender VARCHAR(20)
age INTEGER
bio TEXT
avatar_url VARCHAR(500)

-- 教学信息
grade_levels JSONB        -- ["初一", "初二"]
subjects JSONB             -- ["数学", "物理"]
teaching_style TEXT
teaching_experience INTEGER

-- 学校信息
school VARCHAR(200)
department VARCHAR(100)
certifications JSONB       -- ["高级教师", "骨干教师"]

-- 联系方式
phone VARCHAR(20)

-- 时间戳
updated_at TIMESTAMPTZ
```

---

## 🛠️ 常见问题

### Q: 如何上传头像？
A: 当前版本支持输入头像 URL。可上传至阿里云 OSS、七牛云等，获得 URL 后填入。

### Q: 首次设置提示找不到必填字段是什么原因？
A: 确保至少填写了"显示名称"和至少一个学科/年级。

### Q: 如何让 AI 使用用户风格？
A: 在课件生成前调用 `get_user_profile(user_id)` 获取信息，融入提示词。

### Q: 多个用户的数据会不会混乱？
A: 不会。系统通过 JWT token 自动隔离用户数据。

### Q: 能否批量导入用户信息？
A: 可通过 API 循环调用实现。建议使用脚本或数据导入工具。

---

## 🔗 相关链接

- 📖 [完整功能指南](./docs/USER_CENTER_GUIDE.md)
- 🔑 API 文档: `/docs` (Swagger UI)
- 📚 数据库设计: `docs/DATABASE_DESIGN.md`

---

## 📈 后续优化

- [ ] 头像直接上传
- [ ] 用户搜索和关注
- [ ] 教师认证系统
- [ ] 资料导出（简历等）
- [ ] 隐私设置
- [ ] 教学数据统计分析
- [ ] 教师间协作功能

---

## 📞 技术支持

遇到问题？

1. 查看 `USER_CENTER_GUIDE.md` 获取详细说明
2. 检查后台日志：`backend/app/main.py` 中的日志输出
3. 查看浏览器开发者工具中的网络请求
4. 检查数据库连接和字段是否正确迁移

---

## ✅ 验证清单

部署后请验证以下功能：

- [ ] 登录成功后看到左下角用户卡片
- [ ] 用户卡片可点击展开/收起
- [ ] "编辑资料"按钮可跳转到 `/profile` 页面
- [ ] 个人中心页面左侧显示卡片预览
- [ ] 编辑表单字段可输入
- [ ] 选项字段（年级/学科）可多选
- [ ] 点击保存后收到成功提示
- [ ] 重新加载页面后数据已保存
- [ ] 其他用户看不到编辑功能（只读模式）
- [ ] 手机设备上页面仍然可用

all done! 🎉

---

**版本**: 1.0.0  
**最后更新**: 2024年3月5日  
**状态**: ✅ 生产就绪
