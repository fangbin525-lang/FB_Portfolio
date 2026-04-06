import os
import openai
from dotenv import load_dotenv

load_dotenv()

client = openai.OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url=os.getenv("OPENAI_BASE_URL"),
    timeout=30
)

prompt = """请给这条AI资讯的重要性打分，范围0-1，只返回数字：
标题：OpenAI发布GPT-4o新更新
内容：OpenAI今日发布GPT-4o最新版本，提升多模态能力..."""

response = client.chat.completions.create(
    model=os.getenv("OPENAI_MODEL"),
    messages=[{"role": "user", "content": prompt}],
    temperature=0.1,
    max_tokens=512
)

print("AI评分结果：", response.choices[0].message.content)
print("✅ 请求成功！")