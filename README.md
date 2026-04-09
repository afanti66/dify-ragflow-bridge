# Dify-RAGflow Bridge

Dify 外部知识库 API 桥接服务，将 Dify 的外部知识库 API 请求转发到 RAGflow 知识库系统。

## 项目简介

本项目是一个中间件服务，用于连接 [Dify](https://dify.ai) AI 应用开发平台和 [RAGflow](https://ragflow.io) 知识库系统。通过本桥接服务，Dify 可以直接使用 RAGflow 作为外部知识库，实现强大的文档检索和知识问答功能。

### 主要功能

- 将 Dify 的外部知识库 API 请求转换为 RAGflow API 格式
- 支持语义检索、关键词检索和混合检索
- 支持自定义检索参数（top_k、score_threshold 等）
- 提供健康检查接口
- 完整的日志记录和错误处理

## 系统架构

```
┌─────────────┐         ┌──────────────────┐         ┌─────────────┐
│    Dify     │ ──────> │  Dify-RAGflow    │ ──────> │   RAGflow   │
│  Knowledge  │  HTTP   │     Bridge       │  HTTP   │  Knowledge  │
│    Base     │  API    │   (Flask App)    │  API    │    Base     │
└─────────────┘         └──────────────────┘         └─────────────┘
```

## 快速开始

### 环境要求

- Python 3.8+
- RAGflow 服务（已部署并可访问）
- Dify 平台（已配置外部知识库）

### 安装步骤

1. **克隆项目**
```bash
cd dify-bridge-ragflow
```

2. **创建虚拟环境**（可选但推荐）
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# Linux/Mac
source venv/bin/activate
```

3. **安装依赖**
```bash
pip install -r requirements.txt
```

4. **配置环境变量**

复制 `.env.example` 文件（如果没有，创建一个新的 `.env` 文件）：

```bash
# RAGflow API 配置
RAGFLOW_API_URL=http://your-ragflow-host:9380
RAGFLOW_API_KEY=your-ragflow-api-key
DIFY_KB_API_KEY=your-dify-knowledge-base-api-key
RAGFLOW_KB_ID=your-ragflow-knowledge-base-id
```

**环境变量说明：**

| 变量名 | 说明 | 示例 |
|--------|------|------|
| `RAGFLOW_API_URL` | RAGflow 服务的 API 地址 | `http://192.168.0.86:9380` |
| `RAGFLOW_API_KEY` | RAGflow API 认证密钥 | `ragflow-xxx` |
| `DIFY_KB_API_KEY` | Dify 访问本桥接服务的 API 密钥 | `ragflow-xxx` |
| `RAGFLOW_KB_ID` | RAGflow 知识库 ID（可选） | `77dd891d32ef11f1babe0af9a49567e1` |

5. **启动服务**
```bash
python app.py
```

服务将在 `http://0.0.0.0:5000` 启动。

### 使用 Docker 运行（可选）

```bash
docker build -t dify-ragflow-bridge .
docker run -d -p 5000:5000 --env-file .env dify-ragflow-bridge
```

## API 接口

### 1. 健康检查

**GET** `/health`

检查桥接服务和 RAGflow 服务的连接状态。

**响应示例：**
```json
{
  "status": "healthy",
  "ragflow_connected": true,
  "timestamp": "2026-04-09T14:40:23.048000"
}
```

### 2. 知识库检索

**POST** `/retrieval`

Dify 外部知识库检索接口，符合 Dify 外部知识库 API 规范。

**请求头：**
```
Authorization: Bearer {DIFY_KB_API_KEY}
Content-Type: application/json
```

**请求体：**
```json
{
  "query": "用户查询文本",
  "knowledge_id": "知识库 ID（可选，默认使用环境变量配置）",
  "retrieval_setting": {
    "search_method": "semantic",
    "top_k": 5,
    "score_threshold": 0.7
  }
}
```

**请求参数说明：**

| 参数 | 类型 | 必填 | 说明 | 默认值 |
|------|------|------|------|--------|
| `query` | string | 是 | 用户查询文本 | - |
| `knowledge_id` | string | 否 | 知识库 ID | 环境变量配置值 |
| `retrieval_setting.search_method` | string | 否 | 检索方法：`semantic`（语义）/`keyword`（关键词）/`hybrid`（混合） | `semantic` |
| `retrieval_setting.top_k` | integer | 否 | 返回结果数量 | `5` |
| `retrieval_setting.score_threshold` | float | 否 | 相似度分数阈值 | `0.7` |

**成功响应：**
```json
{
  "records": [
    {
      "content": "文档片段内容",
      "title": "文档标题",
      "score": 0.95,
      "metadata": {
        "doc_id": "文档 ID",
        "chunk_id": "片段 ID",
        "doc_name": "文档名称",
        "positions": []
      }
    }
  ]
}
```

**错误响应：**

- 401 Unauthorized: API 密钥无效或缺失
- 400 Bad Request: 请求参数错误
- 500 Internal Server Error: 服务器内部错误

### 3. 接口信息

**GET** `/retrieval`

获取检索接口的详细信息和使用说明。

## 在 Dify 中配置

1. 登录 Dify 平台
2. 进入知识库管理页面
3. 选择"外部知识库"
4. 添加新的外部知识库，配置如下：
   - **API 地址**: `http://your-bridge-server:5000/retrieval`
   - **API 密钥**: 与 `.env` 文件中 `DIFY_KB_API_KEY` 一致
5. 测试连接并保存

## 日志管理

日志文件保存在 `logs/dify-bridge.log`

**日志级别配置：**
在 `.env` 文件中设置：
```bash
LOG_LEVEL=INFO  # 可选：DEBUG, INFO, WARNING, ERROR, CRITICAL
```

## 故障排查

### 常见问题

1. **401 Unauthorized 错误**
   - 检查 `.env` 文件中的 `DIFY_KB_API_KEY` 配置
   - 确保 Dify 请求时使用的 API 密钥正确

2. **RAGflow 连接失败**
   - 检查 `RAGFLOW_API_URL` 是否正确
   - 确认 RAGflow 服务是否正常运行
   - 访问 `/health` 接口检查连接状态

3. **检索结果为空**
   - 检查 `RAGFLOW_KB_ID` 是否正确
   - 确认 RAGflow 知识库中已有文档
   - 尝试降低 `score_threshold` 值

### 查看日志

```bash
# 实时查看日志
tail -f logs/dify-bridge.log

# Windows PowerShell
Get-Content logs\dify-bridge.log -Wait -Tail 50
```

## 安全建议

1. **生产环境部署**
   - 使用强密码生成 API 密钥
   - 启用 HTTPS
   - 配置防火墙规则
   - 使用生产级 WSGI 服务器（如 Gunicorn）

2. **密钥管理**
   - 不要将 `.env` 文件提交到版本控制
   - 定期轮换 API 密钥
   - 使用密钥管理服务

## 开发模式

使用 Flask 开发服务器运行（自动重载）：

```bash
# 修改 app.py 中的 debug 参数
app.run(host='0.0.0.0', port=5000, debug=True)
```

## 项目结构

```
dify-bridge-ragflow/
├── app.py                 # 主应用程序
├── .env                   # 环境变量配置
├── .env.example          # 环境变量示例
├── requirements.txt      # Python 依赖
├── README.md            # 项目说明文档
├── logs/                # 日志目录
│   └── dify-bridge.log
├── venv/                # Python 虚拟环境
└── packages/            # Python 包缓存
```

## 技术栈

- **Flask**: Web 框架
- **Pydantic**: 数据验证和序列化
- **Requests**: HTTP 客户端
- **Python-dotenv**: 环境变量管理
- **Logging**: 日志记录

## API 规范参考

- [Dify 外部知识库 API 文档](https://docs.dify.ai/guides/knowledge-base/external-knowledge-api)
- [RAGflow API 文档](https://ragflow.io/docs/api)

## 版本历史

- **v0.1.0** (2026-04-09)
  - 初始版本
  - 支持基本的知识库检索功能
  - 支持语义检索、关键词检索和混合检索
  - 提供健康检查接口

## 贡献指南

欢迎提交 Issue 和 Pull Request！

## 许可证

MIT License

## 联系方式

如有问题或建议，请提交 Issue。

---

**注意**: 本项目仅供学习和研究使用。在生产环境中部署前，请确保进行充分的测试和安全加固。
