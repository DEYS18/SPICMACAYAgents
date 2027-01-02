# The previous app's tests: they need a live OpenAI key and MySQL, and import a class that no longer exists (SPICMacayConversationalAgent).
collect_ignore = ["legacy", "test_agent.py", "tests_api.py"]
