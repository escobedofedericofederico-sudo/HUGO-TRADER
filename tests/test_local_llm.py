import unittest
from unittest.mock import patch
import hugo.local_llm as local_llm


class LocalLLMTests(unittest.TestCase):
    def test_rejects_empty_prompt(self):
        with self.assertRaises(ValueError):
            local_llm.ask("   ")

    def test_attempts_are_capped(self):
        with self.assertRaises(ValueError):
            local_llm.ask("hola", attempts=4)

    @patch("hugo.local_llm.urllib.request.urlopen")
    def test_parses_openai_compatible_response(self, urlopen):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): return False
            def read(self):
                return b'{"choices":[{"message":{"content":"Hola, soy HUGO."}}]}'
        urlopen.return_value = Response()
        self.assertEqual(local_llm.ask("hola"), "Hola, soy HUGO.")


if __name__ == "__main__":
    unittest.main()
