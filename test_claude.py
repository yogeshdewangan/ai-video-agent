from llm_manager import LLMManager


llm = LLMManager.get_llm()

response = llm.call(
    "Write two sentences in Hindi about Grih Vastu."
)

print(response)