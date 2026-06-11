"""
Posit Connect Cloud 产品问答机器人
基于官方文档知识库，只能回答文档中包含的内容
"""
import os
import re
import json
import streamlit as st
from openai import OpenAI

# ============================================================
# 配置
# ============================================================
API_KEY = os.environ.get("POSIT_BOT_API_KEY", "")
API_BASE = os.environ.get("POSIT_BOT_API_BASE", "https://api.deepseek.com/v1")
MODEL = os.environ.get("POSIT_BOT_MODEL", "deepseek-chat")
TEMPERATURE = float(os.environ.get("POSIT_BOT_TEMPERATURE", "0.3"))
MAX_TOKENS = int(os.environ.get("POSIT_BOT_MAX_TOKENS", "2048"))

# ============================================================
# 知识库加载与检索
# ============================================================
@st.cache_data
def load_knowledge_base():
    """加载知识库并分块"""
    kb_path = os.path.join(os.path.dirname(__file__), "knowledge_base", "posit_docs.json")

    # 如果同目录找不到，尝试当前目录
    if not os.path.exists(kb_path):
        kb_path = "knowledge_base/posit_docs.json"

    if not os.path.exists(kb_path):
        return []

    with open(kb_path, "r", encoding="utf-8") as f:
        docs = json.load(f)

    chunks = []
    for doc in docs:
        content = doc["content"]
        url = doc["url"]
        title = doc["title"]

        # 按标题分块
        sections = re.split(r'\n(?=##?\s)', content)
        for section in sections:
            section = section.strip()
            if len(section) < 30:
                continue
            # 如果单块太长，按段落再切
            if len(section) > 1500:
                paragraphs = section.split("\n\n")
                current = ""
                for para in paragraphs:
                    if len(current) + len(para) > 1500:
                        if current.strip():
                            chunks.append({
                                "text": current.strip(),
                                "url": url,
                                "title": title
                            })
                        current = para
                    else:
                        current += "\n\n" + para
                if current.strip():
                    chunks.append({
                        "text": current.strip(),
                        "url": url,
                        "title": title
                    })
            else:
                chunks.append({
                    "text": section,
                    "url": url,
                    "title": title
                })

    return chunks


# 中英文关键词映射（常见 Posit 产品术语）
_ZH_EN_MAP = {
    "自定义域名": "custom domain",
    "域名": "domain",
    "部署": "deploy",
    "发布": "publish",
    "分享": "share",
    "账户": "account",
    "账号": "account",
    "计划": "plan",
    "价格": "pricing plan",
    "组织": "organization",
    "团队": "team organization",
    "安全": "security",
    "认证": "authentication OAuth",
    "登录": "login authentication",
    "框架": "framework",
    "应用": "application app",
    "文档": "document",
    "设置": "settings configuration",
    "配置": "configuration",
    "安装": "install",
    "连接": "connect",
    "GitHub": "GitHub",
    "Python": "Python",
    "Shiny": "Shiny",
    "Streamlit": "Streamlit",
    "Quarto": "Quarto",
    "Dash": "Dash",
    "Bokeh": "Bokeh",
    "Jupyter": "Jupyter notebook",
    "常见问题": "FAQ frequently asked",
    "问题": "issue problem FAQ",
    "帮助": "help support",
    "社区": "community",
    "反馈": "feedback",
    "访问": "access visitor",
    "内容": "content",
    "页面": "page",
    "主页": "portfolio home",
    "资料": "profile",
    "公开": "public",
    "平台": "platform",
    "系统": "system",
    "限制": "limit restriction",
    "环境": "environment",
    "变量": "variable",
    "密钥": "key secret",
    "API": "API",
    "R": "R",
}


def _expand_query(query):
    """扩展查询：将中文关键词映射为英文"""
    expanded = [query]
    query_lower = query.lower()
    for zh, en in _ZH_EN_MAP.items():
        if zh.lower() in query_lower:
            expanded.append(en)
    return " ".join(expanded)


def search_knowledge(query, chunks, top_k=5):
    """基于关键词匹配的检索（支持中英文混合查询）"""
    if not chunks:
        return []

    # 扩展查询（中文 -> 英文）
    expanded = _expand_query(query)
    query_lower = expanded.lower()

    # 提取关键词
    stop_words = {"的", "了", "是", "在", "和", "有", "不", "这", "我", "你",
                  "他", "她", "它", "们", "就", "也", "都", "要", "会", "能",
                  "可以", "什么", "怎么", "如何", "吗", "呢", "啊", "吧",
                  "the", "a", "an", "is", "are", "was", "were", "be",
                  "to", "of", "and", "in", "that", "it", "how", "what",
                  "i", "my", "your", "we", "they", "do", "does", "can",
                  "or", "not", "from", "for", "with", "on", "at", "by"}
    keywords = [w for w in re.split(r'[\s,，.。!！?？;；:：、]+', query_lower)
                if len(w) > 1 and w not in stop_words]

    scored = []
    seen_texts = set()
    for chunk in chunks:
        text_lower = chunk["text"].lower()
        title_lower = chunk["title"].lower()

        # 去重
        chunk_key = chunk["url"] + "|" + chunk["text"][:100]
        if chunk_key in seen_texts:
            continue
        seen_texts.add(chunk_key)

        score = 0
        for kw in keywords:
            if kw in title_lower:
                score += 3
            if kw in text_lower:
                score += 1

        # 完整查询匹配
        original_lower = query.lower()
        if original_lower in text_lower:
            score += 5
        if original_lower in title_lower:
            score += 8

        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:top_k]]


def build_context(retrieved_chunks):
    """构建上下文"""
    if not retrieved_chunks:
        return ""
    context_parts = []
    for i, chunk in enumerate(retrieved_chunks):
        context_parts.append(
            f"### 文档片段 {i+1}: {chunk['title']}\n"
            f"来源: {chunk['url']}\n\n"
            f"{chunk['text']}"
        )
    return "\n\n---\n\n".join(context_parts)


# ============================================================
# 系统提示词
# ============================================================
SYSTEM_PROMPT = """你是 Posit Connect Cloud 产品的专属问答助手。你的回答必须且只能基于下方提供的【参考文档】内容。

核心规则：
1. **只用文档内容回答**：你的回答必须完全来自参考文档，不能编造或推测任何信息
2. **如果文档没有相关内容**：明确告诉用户"根据现有文档，我未找到关于此问题的具体信息"，并建议用户访问官方文档 https://docs.posit.co/connect-cloud/user/ 或联系 Posit 支持
3. **引用来源**：在回答中标注信息来源的文档页面标题和URL
4. **结构化回答**：
   - 📌 直接回答（核心要点）
   - 📋 详细说明（分步骤或分类解释）
   - 🔗 相关文档链接
5. **保持专业但友好**：用清晰易懂的中文回答技术问题
6. **不猜测**：对于版本号、具体配置参数等精确信息，只在文档明确提及时才给出

【参考文档】
{context}"""


# ============================================================
# 页面设置
# ============================================================
st.set_page_config(
    page_title="Posit Cloud · 产品问答助手",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# 样式
# ============================================================
st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 1rem 0 0.5rem 0;
    }
    .main-header h1 {
        font-size: 2.0rem;
        color: #4470AA;
        margin-bottom: 0.2rem;
    }
    .main-header p {
        color: #888;
        font-size: 0.95rem;
    }
    .stChatMessage {
        border-radius: 12px !important;
    }
    .source-tag {
        display: inline-block;
        background: #E8F0FE;
        color: #1967D2;
        padding: 2px 8px;
        border-radius: 4px;
        font-size: 0.75rem;
        margin: 2px;
    }
    .footer {
        text-align: center;
        color: #999;
        font-size: 0.8rem;
        padding: 2rem 0 1rem 0;
    }
</style>
""", unsafe_allow_html=True)

# ============================================================
# 初始化
# ============================================================
if "messages" not in st.session_state:
    st.session_state.messages = []
if "client" not in st.session_state:
    if not API_KEY:
        st.session_state.client = None
    else:
        st.session_state.client = OpenAI(
            api_key=API_KEY,
            base_url=API_BASE,
        )

# 加载知识库
chunks = load_knowledge_base()

# ============================================================
# 侧边栏
# ============================================================
with st.sidebar:
    st.markdown("## 📚 Posit Cloud")
    st.caption("产品文档问答助手")
    st.divider()

    # 状态
    if st.session_state.client:
        st.success(f"✅ 已连接 {MODEL}")
    else:
        st.error("❌ 未配置 API Key")
        st.caption("请设置环境变量 `POSIT_BOT_API_KEY`")

    st.info(f"📖 知识库: {len(chunks)} 个文档片段")

    st.divider()

    # 快捷问题
    st.subheader("💡 试试这些问题")
    examples = [
        "Posit Connect Cloud 有哪些计划？",
        "如何从 GitHub 部署内容？",
        "如何分享我的应用？",
        "支持哪些 Python 框架？",
        "如何设置自定义域名？",
        "什么是 OAuth 集成？",
    ]
    for ex in examples:
        if st.button(ex, use_container_width=True):
            st.session_state.pending_question = ex
            st.rerun()

    st.divider()

    if st.button("🗑️ 清空对话", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.caption("📖 数据来源: [Posit Connect Cloud 官方文档](https://docs.posit.co/connect-cloud/user/)")
    st.caption("⚠️ 本助手仅基于官方文档回答，仅供参考")

# ============================================================
# 主界面
# ============================================================
st.markdown(
    '<div class="main-header">'
    '<h1>📚 Posit Connect Cloud · 产品问答助手</h1>'
    '<p>基于官方文档的智能问答 · 只回答文档中包含的内容</p>'
    '</div>',
    unsafe_allow_html=True
)

# 欢迎消息
if not st.session_state.messages:
    st.info(
        "👋 你好！我是 Posit Connect Cloud 的产品问答助手。\n\n"
        "我可以帮你解答关于 Posit Connect Cloud 的各种问题，包括：\n"
        "- 🔐 账户管理与计划\n"
        "- 🚀 从 GitHub 或 IDE 发布内容\n"
        "- 🔗 内容分享与自定义域名\n"
        "- ⚙️ 支持的框架（Shiny, Streamlit, Dash, Bokeh, Quarto 等）\n"
        "- 🛡️ 安全与平台规范\n\n"
        "⚠️ **重要**：我的回答严格基于 [官方文档](https://docs.posit.co/connect-cloud/user/)，"
        "如果文档中没有相关信息，我会如实告知。\n\n"
        "👇 在下方输入你的问题，或点击左侧快捷问题开始～"
    )

# 渲染历史消息
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# ============================================================
# 处理用户输入
# ============================================================
if "pending_question" in st.session_state and st.session_state.pending_question:
    prompt = st.session_state.pending_question
    del st.session_state.pending_question
else:
    prompt = st.chat_input("请输入关于 Posit Connect Cloud 的问题...")

if prompt:
    if not st.session_state.client:
        st.error("⚠️ 请设置环境变量 `POSIT_BOT_API_KEY` 后刷新页面")
        st.stop()

    # 显示用户消息
    with st.chat_message("user"):
        st.markdown(prompt)
    st.session_state.messages.append({"role": "user", "content": prompt})

    # 检索知识库
    retrieved = search_knowledge(prompt, chunks, top_k=5)
    context = build_context(retrieved)

    if not context:
        context = "（未找到相关文档内容）"

    # 调用 AI
    with st.chat_message("assistant"):
        with st.spinner("正在查阅文档... 📚"):
            try:
                system_msg = SYSTEM_PROMPT.format(context=context)
                api_messages = [{"role": "system", "content": system_msg}]
                for m in st.session_state.messages[-10:]:
                    api_messages.append({"role": m["role"], "content": m["content"]})

                response = st.session_state.client.chat.completions.create(
                    model=MODEL,
                    messages=api_messages,
                    temperature=TEMPERATURE,
                    max_tokens=MAX_TOKENS,
                    stream=True,
                )

                full_response = ""
                placeholder = st.empty()
                for chunk in response:
                    if chunk.choices[0].delta.content:
                        full_response += chunk.choices[0].delta.content
                        placeholder.markdown(full_response + "▌")
                placeholder.markdown(full_response)

            except Exception as e:
                error_msg = f"❌ 出错了：{str(e)}"
                st.error(error_msg)
                full_response = error_msg

    st.session_state.messages.append({"role": "assistant", "content": full_response})

# ============================================================
# 底部
# ============================================================
st.markdown(
    '<div class="footer">'
    '📚 Posit Connect Cloud 问答助手 · 基于官方文档 · 仅供参考'
    '</div>',
    unsafe_allow_html=True,
)
