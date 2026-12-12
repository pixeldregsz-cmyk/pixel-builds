"""Example: hand the tools to a LangChain agent.

Requires: pip install "langchain-hivemindos[langchain]" plus your model
provider package. Set HIVEMINDOS_API_KEY and HIVEMINDOS_MAX_SPEND_CREDITS
in the environment first (cap defaults to 0 = paid calls blocked).
This file is illustrative only; it makes no calls on import.
"""
from langchain_hivemindos import get_hivemindos_tools

tools = get_hivemindos_tools()

# from langchain.agents import create_agent  # API varies by LangChain version
# agent = create_agent(model="your-model", tools=tools)
# agent.invoke({"messages": [{"role": "user", "content":
#   "Use hivemindos_capabilities for hive-research, then summarize what it can do."}]})
