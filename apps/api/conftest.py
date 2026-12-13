"""Los tests nunca llaman a servicios externos: LLM y STT mock, sin observabilidad."""
import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ["STT_PROVIDER"] = "mock"
os.environ["OBSERVABILITY_BACKEND"] = "none"
os.environ["DB_BACKEND"] = "local"
os.environ["EMBEDDINGS_PROVIDER"] = "lexical"
for _k in ("REDIS_URL", "DATABASE_URL", "VOYAGE_API_KEY", "TYPESAFE_API_KEY", "CROMA_API_KEY"):
    os.environ[_k] = ""
os.environ["ALLOWED_ORIGINS"] = "http://localhost:5173"
os.environ["RATE_LIMIT_PER_MIN"] = "1000"

import pytest  # noqa: E402

from app.db.local_store import get_store  # noqa: E402
from app.llm.client import MockLLM  # noqa: E402


@pytest.fixture(scope="session")
def store():
    return get_store()


@pytest.fixture(scope="session")
def mock_llm(store):
    return MockLLM(store)
