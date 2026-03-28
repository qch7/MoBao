"""FastAPI application entrypoint."""

from app.bootstrap import create_app
from app.config import settings
from dotenv import load_dotenv
import os
load_dotenv()

os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "MoBao-Project"

# 检查必需的环境变量
required_vars = ["LANGCHAIN_API_KEY"]
for var in required_vars:
    if var not in os.environ:
        print(f"警告：未设置环境变量 {var}。")

print("环境变量已加载并完成追踪配置。")

app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=True)
