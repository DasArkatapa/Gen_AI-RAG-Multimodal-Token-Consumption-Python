import unittest

from modules.prompt_builder import build_research_system_prompt


class PromptBuilderTests(unittest.TestCase):
    def test_build_research_system_prompt_includes_structured_sections(self):
        prompt = build_research_system_prompt("sample context")

        self.assertIn("Summary:", prompt)
        self.assertIn("Key findings:", prompt)
        self.assertIn("Relevant evidence:", prompt)
        self.assertIn("Limitations / uncertainty:", prompt)
        self.assertIn("sample context", prompt)


if __name__ == "__main__":
    unittest.main()
