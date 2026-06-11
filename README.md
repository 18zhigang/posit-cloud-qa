# Posit Connect Cloud · 产品问答助手

基于官方文档的智能问答机器人，**只能回答文档中包含的内容**。

## 功能

- 📚 基于 Posit Connect Cloud 官方文档知识库回答问题
- 🔍 智能检索相关文档片段
- 🚫 不会编造文档外的信息
- 🔗 回答中标注信息来源链接

## 部署到 Posit.Cloud

1. 在 [Posit Cloud](https://posit.cloud/) 创建新项目
2. 选择 "New RStudio Project" 或 "Upload"
3. 上传整个项目文件夹
4. 在终端运行：

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py --server.port 8080
```

## 环境变量

| 变量名 | 说明 | 默认值 |
|--------|------|--------|
| `POSIT_BOT_API_KEY` | API Key (必填) | - |
| `POSIT_BOT_API_BASE` | API Base URL | `https://api.deepseek.com/v1` |
| `POSIT_BOT_MODEL` | 模型名称 | `deepseek-chat` |
| `POSIT_BOT_TEMPERATURE` | 温度 | `0.3` |
| `POSIT_BOT_MAX_TOKENS` | 最大 token | `2048` |

## 知识库

数据来源：https://docs.posit.co/connect-cloud/user/

包含以下文档：
- 账户管理（计划、组织、OAuth、GitHub）
- 发布（从 GitHub、从 IDE）
- 分享（内容分享、自定义域名、公开资料）
- 管理内容（主页、内容页面、设置、访问者信息）
- 支持框架（Shiny、Streamlit、Dash、Bokeh、Quarto、Jupyter、R Markdown）
- 平台规范（系统、安全、Python、R、Quarto）
- 帮助（社区、已知问题、FAQ）

## 本地运行

```bash
# 安装依赖
pip install -r requirements.txt

# 设置 API Key
export POSIT_BOT_API_KEY="your-api-key"

# 启动
streamlit run streamlit_app.py
```
