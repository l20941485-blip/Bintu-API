import unittest

from bintu.rag.answer import RagAnswerService
from bintu.rag.retrieval import RagRetrievalService
from tests.rag.test_answer_paraphrase import FakeRepository, make_chunk

ABSTRACT = (
    "###### Abstract\n\n"
    "The dominant sequence transduction models are based on complex recurrent "
    "or convolutional neural networks that include an encoder and a decoder. "
    "The best performing models also connect the encoder and decoder through "
    "an attention mechanism. We propose a new simple network architecture, "
    "the Transformer, based solely on attention mechanisms, dispensing with "
    "recurrence and convolutions entirely."
)
AUTHOR_BLOCK = (
    "# Attention Is All You Need Ashish Vaswani Equal contribution. "
    "Listing order is random. Affiliation: Google Brain"
)
RFC_TEXT = (
    "1.1.  Motivation\n\n"
    "  The Internet Protocol is designed for use in interconnected systems of\n"
    "  packet-switched computer communication networks.  The internet protocol\n"
    "  also provides for fragmentation and reassembly of long datagrams, if\n"
    "  necessary, for transmission through \"small packet\" networks.\n"
)


def service(*chunks):
    return RagAnswerService(RagRetrievalService(FakeRepository(list(chunks))))


def abstract_chunk():
    return make_chunk(
        "chunk-abstract",
        ABSTRACT,
        ("Attention Is All You Need", "Abstract"),
    )


def rfc_chunk():
    return make_chunk(
        "chunk-rfc", RFC_TEXT, ("RFC 791: STD 5: Internet Protocol",)
    )


class ConceptualQuestionTests(unittest.IsolatedAsyncioTestCase):
    async def assert_answers(self, svc, query, chunk_id):
        result = await svc.answer(query=query)
        self.assertFalse(result.insufficient_evidence, (query, result.abstention_reason))
        self.assertEqual([c.chunk_id for c in result.citations], [chunk_id])

    async def test_transformer_conceptual_questions_answer_from_abstract(self):
        svc = service(abstract_chunk())
        for query in (
            "What is the main contribution of the Transformer paper?",
            "What is the main contribution of the Transformer architecture described in this paper?",
            "What is the key innovation introduced in this paper?",
            "Summarize the main idea of the Transformer in one sentence.",
        ):
            with self.subTest(query=query):
                await self.assert_answers(svc, query, "chunk-abstract")

    async def test_fragmentation_question_matches_internet_protocol_wording(self):
        await self.assert_answers(
            service(rfc_chunk()), "How does fragmentation work in IP?", "chunk-rfc"
        )

    async def test_unrelated_conceptual_questions_still_abstain(self):
        for query, chunk in (
            ("What is the key innovation introduced in the Kubernetes paper?", abstract_chunk()),
            ("Summarize the main idea of Kubernetes in one sentence.", abstract_chunk()),
            ("How does fragmentation work in IP?", abstract_chunk()),
            ("How does routing work in BGP?", rfc_chunk()),
        ):
            with self.subTest(query=query):
                result = await service(chunk).answer(query=query)
                self.assertTrue(result.insufficient_evidence)


class PrecisionProbeTests(unittest.IsolatedAsyncioTestCase):
    async def test_author_note_is_not_preferred_over_the_abstract(self):
        author = make_chunk(
            "chunk-author", AUTHOR_BLOCK, ("Attention Is All You Need",)
        )
        result = await service(author, abstract_chunk()).answer(
            query="What is the main contribution of the Transformer paper?"
        )

        self.assertFalse(result.insufficient_evidence)
        self.assertIn("chunk-abstract", [c.chunk_id for c in result.citations])
        self.assertNotIn("Listing order", result.answer)


if __name__ == "__main__":
    unittest.main(verbosity=2)


def test_wrapped_indented_answer_is_single_line_but_citation_exact():
    import asyncio

    result = asyncio.run(
        service(rfc_chunk()).answer(query="How does fragmentation work in IP?")
    )
    assert "\n" not in result.answer
    assert "  " not in result.answer
    assert "protocol also provides for fragmentation" in result.answer
    assert "\n  also provides" in result.citations[0].quote
