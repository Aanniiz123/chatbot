from langchain_groq import ChatGroq
from core.config import settings




class LLM:
    def __init__(self):
        self.model = settings.GROQ_MODEL
        self.api_key = settings.GROQ_API_KEY
        self.temperature = 0.7

    def get_llm(self):
        return ChatGroq(
            model=self.model,
            api_key=self.api_key,
            temperature=self.temperature,
        )

