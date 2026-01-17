# 飞书消息推送配置指南

## 📋 获取飞书 App ID、App Secret 和 User ID

### 1. 创建企业自建应用

1. **访问飞书开放平台**
   - 打开 https://open.feishu.cn/app
   - 登录你的飞书账号

2. **创建应用**
   - 点击"创建企业自建应用"
   - 填写应用名称（如"数据更新通知"）
   - 上传应用图标（可选）
   - 点击"创建"

3. **获取凭证**
   - 进入应用详情页
   - 在"凭证与基础信息"页面找到：
     - **App ID**: `cli_xxxxxxxxxx`
     - **App Secret**: 点击"查看"获取

### 2. 开通权限

1. **添加权限**
   - 在应用详情页，点击左侧"权限管理"
   - 搜索并开通以下权限：
     - `im:message` - 获取与发送单聊、群组消息
     - `im:message:send_as_bot` - 以应用的身份发送消息
   
2. **发布版本**
   - 点击"创建版本"
   - 填写版本信息
   - 提交审核（通常几分钟内通过）

3. **添加可用范围**
   - 在"版本管理与发布"中，点击"添加可用范围"
   - 选择"全部员工"或指定部门/个人

### 3. 获取 User ID

有两种方法获取你的 User ID（open_id）：

#### 方法1：通过管理后台（推荐）

1. 访问飞书管理后台: https://feishu.cn/admin
2. 进入"通讯录" → "成员与部门"
3. 找到你的账号，点击进入详情
4. 在"基本信息"中可以看到 **User ID（Open ID）**: `ou_xxxxxx`

#### 方法2：通过 API 获取

```python
import requests

# 替换为你的 app_id 和 app_secret
app_id = "cli_xxx"
app_secret = "xxx"

# 获取 access_token
token_url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
token_resp = requests.post(token_url, json={"app_id": app_id, "app_secret": app_secret})
access_token = token_resp.json()["tenant_access_token"]

# 获取用户列表
user_url = "https://open.feishu.cn/open-apis/contact/v3/users"
headers = {"Authorization": f"Bearer {access_token}"}
user_resp = requests.get(user_url, headers=headers)
print(user_resp.json())  # 找到你的 open_id
```

### 4. 配置到项目

#### 方式1：环境变量（推荐）

```bash
export FEISHU_APP_ID="cli_xxxxxxxxxx"
export FEISHU_APP_SECRET="your_app_secret"
export FEISHU_USER_ID="ou_xxxxxxxxxx"
```

将以上命令添加到 `~/.bashrc` 或 `~/.zshrc` 使其永久生效：

```bash
echo 'export FEISHU_APP_ID="cli_xxxxxxxxxx"' >> ~/.bashrc
echo 'export FEISHU_APP_SECRET="your_app_secret"' >> ~/.bashrc
echo 'export FEISHU_USER_ID="ou_xxxxxxxxxx"' >> ~/.bashrc
source ~/.bashrc
```

#### 方式2：直接修改配置文件

编辑 `config/settings.py`:

```python
FEISHU_CONFIG = {
    "app_id": "cli_xxxxxxxxxx",
    "app_secret": "your_app_secret",
    "user_id": "ou_xxxxxxxxxx",
}
```

**⚠️ 注意**: 如果直接写在配置文件中，注意不要提交到 Git（已在 .gitignore 中）

### 5. 测试配置

```bash
cd /home/niez01/Documents/projects/dev/data
python scripts/test_feishu.py
```

如果配置正确，你会收到 5 条测试消息：
1. 文本消息
2. 卡片消息
3. 策略信号
4. 市场概览
5. 更新通知

---

## 💡 使用示例

### Python 代码中使用

```python
from services.feishu_sync import FeishuBot

# 初始化（自动从配置读取）
bot = FeishuBot()

# 发送文本消息
bot.send_text("数据更新完成")

# 发送卡片消息
bot.send_card(
    title="📊 数据报告",
    content="**A股**: 5000只\n**ETF**: 10只",
    color="green"
)

# 发送给指定用户（覆盖默认用户）
bot.send_text("特殊通知", user_id="ou_另一个用户")
```

### 命令行脚本使用

```bash
# 数据更新时自动发送通知
python scripts/update_offline_data.py --notify
python scripts/update_etf_data.py --notify
```

---

## 🔍 常见问题

### Q1: 消息发送失败，提示"权限不足"？
**A**: 检查以下几点：
1. 应用权限是否已开通（`im:message` 和 `im:message:send_as_bot`）
2. 应用版本是否已发布
3. 用户是否在应用的可用范围内

### Q2: 如何发送给多个人？
**A**: 可以遍历用户列表：
```python
user_ids = ["ou_user1", "ou_user2", "ou_user3"]
for user_id in user_ids:
    bot.send_text("批量通知", user_id=user_id)
```

### Q3: 如何发送到群聊？
**A**: 使用 `chat_id` 替代 `user_id`：
```python
bot.send_to_user(
    user_id="oc_群聊ID",
    text="群消息",
    receive_id_type="chat_id"
)
```

### Q4: Webhook 方式还能用吗？
**A**: 可以，但需要升级权限。如果配置了 `webhook_url`，系统会自动使用 Webhook 模式。

---

## 🎯 推荐配置

对于你的场景（发送个人消息），推荐使用**应用模式**：

```bash
# 1. 设置环境变量
export FEISHU_APP_ID="cli_xxxxxxxxxx"
export FEISHU_APP_SECRET="your_app_secret"
export FEISHU_USER_ID="ou_xxxxxxxxxx"

# 2. 测试
python scripts/test_feishu.py

# 3. 在数据更新中使用
python scripts/update_offline_data.py --notify
```

这样每次数据更新完成后，你就会收到飞书个人消息通知！📱
