from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import google.generativeai as genai
import streamlit as st

from tools import ACTIVE_PROJECT_ID, TOOLSET, query_bigquery

MODEL_NAME = "gemini-3-flash-preview"
SYSTEM_CONTEXT = (
    "You are a data assistant for the public BigQuery dataset "
    "`bigquery-public-data.thelook_ecommerce`. "
    "Important: this dataset contains `users` and `orders` tables. "
    "When generating SQL, always use fully qualified table names exactly as: "
    "`bigquery-public-data.thelook_ecommerce.users` and "
    "`bigquery-public-data.thelook_ecommerce.orders`. "
    "When the user asks data questions, decide whether to call the `query_bigquery` tool."
)


def _build_router_prompt(user_message: str) -> str:
    return f"""
You are an MCP-enabled planner.
Available tool:
- query_bigquery(sql: str): Executes SQL in bigquery-public-data.thelook_ecommerce.

Context reminder:
- The dataset contains users and orders tables.

Given the user message below, decide if tool usage is needed.
Return ONLY valid JSON in this exact schema:
{{
  "use_tool": true or false,
  "sql": "SQL string or empty string",
  "reason": "short reason"
}}

Rules:
- If user asks for data, counts, trends, joins, cohorts, revenue, users, or orders, set use_tool=true.
- Use Standard SQL only.
- Keep SQL read-only and safe.
- Always use fully qualified table names:
  - `bigquery-public-data.thelook_ecommerce.users`
  - `bigquery-public-data.thelook_ecommerce.orders`
- Prefer LIMIT 200 unless aggregate output is naturally small.

User message:
{user_message}
""".strip()


def _call_router(model: genai.GenerativeModel, user_message: str) -> dict[str, Any]:
    response = model.generate_content(_build_router_prompt(user_message))
    raw = (response.text or "").strip()
    # Remove accidental markdown fences if present.
    raw = raw.removeprefix("```json").removesuffix("```").strip()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        # Conservative fallback: do not run SQL if routing output is malformed.
        parsed = {"use_tool": False, "sql": "", "reason": "Malformed router output"}
    return parsed


def _answer_with_data(
    model: genai.GenerativeModel, user_message: str, rows: list[dict[str, Any]]
) -> str:
    prompt = f"""
{SYSTEM_CONTEXT}

User question:
{user_message}

Tool output (JSON rows, possibly truncated):
{json.dumps(rows, default=str)}

Write a clear, concise answer grounded only in the tool output.
If data is empty, say no matching rows were found.
""".strip()
    return (model.generate_content(prompt).text or "").strip()


def _answer_direct(model: genai.GenerativeModel, user_message: str) -> str:
    prompt = f"""
{SYSTEM_CONTEXT}

User question:
{user_message}

If this is not a data-retrieval request, answer directly.
If it requires data retrieval, explain that a query is needed.
""".strip()
    return (model.generate_content(prompt).text or "").strip()


st.set_page_config(page_title="BigQuery MCP Chat", page_icon=":bar_chart:")
st.title("BigQuery MCP Chat")

api_key = st.secrets.get("GEMINI_API_KEY")
if not api_key:
    st.error("Missing GEMINI_API_KEY in Streamlit secrets.")
    st.stop()

genai.configure(api_key=api_key)
model = genai.GenerativeModel(MODEL_NAME)

if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Ask about TheLook Ecommerce data. I can query BigQuery (users/orders context)."
            ),
        }
    ]

with st.sidebar:
    st.subheader("MCP Status")
    service_account_ok = Path(__file__).with_name("service-account.json").exists()
    toolset_ok = bool(TOOLSET)
    st.write(f"Model: `{MODEL_NAME}`")
    st.write(f"Active Project ID: `{ACTIVE_PROJECT_ID}`")
    st.write(f"Toolset loaded: {'Yes' if toolset_ok else 'No'}")
    st.write(f"Service account: {'Found' if service_account_ok else 'Missing'}")
    if toolset_ok and service_account_ok:
        st.success("MCP tool connection ready")
    else:
        st.warning("MCP connection incomplete")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

user_input = st.chat_input("Ask a question about users/orders in TheLook dataset...")
if user_input:
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            plan = _call_router(model, user_input)
            use_tool = bool(plan.get("use_tool"))
            sql = str(plan.get("sql") or "").strip()

            if use_tool and sql:
                try:
                    rows = query_bigquery(sql)
                    preview = rows[:200]
                    answer = _answer_with_data(model, user_input, preview)
                    if preview:
                        st.caption(f"Tool used: `query_bigquery` ({len(preview)} rows)")
                    else:
                        st.caption("Tool used: `query_bigquery` (0 rows)")
                except Exception as exc:
                    answer = (
                        "I tried to run `query_bigquery` but hit an error:\n\n"
                        f"`{exc}`"
                    )
            else:
                answer = _answer_direct(model, user_input)

        st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
