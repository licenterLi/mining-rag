"""统一配置管理 — pydantic-settings 读环境变量"""

from __future__ import annotations

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # Qdrant
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_collection: str = "mining_docs"

    # Embedding
    embedding_model: str = "BAAI/bge-m3"
    embedding_device: str = "cpu"
    embedding_dim: int = 1024

    # LLM
    llm_provider: str = "openai"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = "sk-xxx"
    llm_base_url: str = "https://api.openai.com/v1"

    # 采集
    request_timeout: int = 30
    max_retries: int = 3
    rate_limit_rps: float = 2.0
    user_agent: str = "MiningRAG/0.1 (research project; contact@example.com)"


settings = Settings()
