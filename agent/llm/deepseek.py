import os

from openai import OpenAI


DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_MODEL = "deepseek-v4-flash"


def chat_with_deepseek(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 1200,
) -> str:
    # 不同模型节点的输出规模不同：Analyzer/Planner 输出较短，而 Editor
    # 需要返回完整文件内容。调用方必须显式选择适合自身契约的上限。
    if max_tokens <= 0:
        raise ValueError("max_tokens must be greater than zero")

    # 不在源码中保存密钥。环境变量缺失时让 KeyError 直接暴露配置问题，
    # 避免使用空密钥继续发起一个注定失败且难以诊断的请求。
    api_key = os.environ["DEEPSEEK_API_KEY"]
    client = OpenAI(
        api_key=api_key,
        base_url=DEEPSEEK_BASE_URL,
        timeout=60.0,
        # Harness 将在后续步骤显式实现 Retry Loop，因此关闭 SDK 隐式重试。
        max_retries=0,
    )
    response = client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        response_format={"type": "json_object"},
        # DeepSeek V4 默认启用思考模式；这里显式固定行为，避免依赖服务端默认值。
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}},
        max_tokens=max_tokens,
        stream=False,
    )

    content = response.choices[0].message.content

    if content is None or not content.strip():
        raise ValueError("DeepSeek returned empty content")
    return content.strip()
