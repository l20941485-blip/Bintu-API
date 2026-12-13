import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RetrievedChunk


def _chunk(text: str, heading: tuple[str, ...] = ("8. Errors", "8.2. Exceptions")):
    return RetrievedChunk(
        chunk_id="c1",
        revision_id="r1",
        document_id="d1",
        text=text,
        score=1.0,
        source_url="https://docs.python.org/3/tutorial/errors.html",
        final_url=None,
        heading_path=heading,
        access_labels=(),
    )


def _selected(chunk, query):
    service = RagAnswerService(object())
    return [statement for _, statement, _ in service._select_evidence((chunk,), query)]


EXCEPTIONS_CHUNK = _chunk(
    "The except clause may specify a variable after the exception name.\n"
    "For convenience, builtin exception types define __str__() to print all "
    "the arguments without explicitly accessing .args.\n"
    "The most common pattern for handling Exception is to print or log the "
    "exception and then re-raise it (allowing a caller to handle the "
    "exception as well):\n"
    "import sys\n"
)


class AnswerRelevanceFloorTests(unittest.TestCase):
    def test_reraise_question_selects_colon_ended_reraise_sentence(self):
        statements = _selected(
            EXCEPTIONS_CHUNK,
            "How do I re-raise an exception without losing the traceback?",
        )
        self.assertTrue(any("re-raise it" in s for s in statements), statements)
        self.assertFalse(any("__str__" in s for s in statements), statements)

    def test_weak_match_on_exception_and_without_does_not_qualify(self):
        chunk = _chunk(
            "For convenience, builtin exception types define __str__() to "
            "print all the arguments without explicitly accessing .args.\n"
        )
        statements = _selected(
            chunk, "How do I re-raise an exception without losing the traceback?"
        )
        self.assertEqual(statements, [])

    def test_raise_statement_question_still_answers(self):
        chunk = _chunk(
            "The raise statement allows the programmer to force a specified "
            "exception to occur.\n"
        )
        statements = _selected(
            chunk, "What does the raise statement allow the programmer to do?"
        )
        self.assertTrue(any("force a specified exception" in s for s in statements))

    def test_unrelated_colon_lead_in_is_not_selected(self):
        chunk = _chunk("Run the following command:\nimport sys\n")
        statements = _selected(chunk, "What command installs drones?")
        self.assertEqual(statements, [])

    def test_prose_is_preferred_over_colon_lead_in(self):
        chunk = _chunk(
            "To re-raise an exception without handling it, use the raise statement:\n"
            "The bare form re-raises the active exception.\n"
        )
        statements = _selected(chunk, "How do I re-raise an exception?")
        self.assertEqual(statements, ["The bare form re-raises the active exception."])

    def test_colon_lead_in_beats_prose_that_misses_the_key_term(self):
        chunk = _chunk(
            "If you need to determine whether an exception was raised but do not "
            "intend to handle it, a simpler form of the raise statement allows "
            "you to re-raise the exception:\n"
            "The standard traceback rendering includes all notes, in the order "
            "they were added, after the exception.\n"
        )
        statements = _selected(
            chunk, "How do I re-raise an exception without losing the traceback?"
        )
        self.assertEqual(len(statements), 1)
        self.assertIn("re-raise the exception", statements[0])


if __name__ == "__main__":
    unittest.main()
