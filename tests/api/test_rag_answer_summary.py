import unittest

from bintu.api.schemas import RagAnswerCitation, RagAnswerResponse


def _citation(status: str, origin: str = "chunk_evidence"):
    return RagAnswerCitation.model_construct(
        chunk_id="c",
        revision_id="r",
        document_id="d",
        source_url="https://example.com",
        verification_status=status,
        citation_origin=origin,
    )


def _response(statuses, *, insufficient=False, origin="exact_source_span"):
    return RagAnswerResponse.model_construct(
        answer="a",
        insufficient_evidence=insufficient,
        abstention_reason=None,
        citations=[_citation(status, origin) for status in statuses],
    )


class VerificationSummaryTests(unittest.TestCase):
    def test_summary_values(self):
        cases = {
            "none": [],
            "verified": ["verified", "verified"],
            "partial": ["verified", "unverified"],
            "source_unavailable": ["source_unavailable", "source_unavailable"],
            "unverified": ["unverified", "source_unavailable"],
        }
        for expected, statuses in cases.items():
            with self.subTest(expected):
                self.assertEqual(_response(statuses).verification_summary, expected)

    def test_confidence_rules(self):
        self.assertEqual(_response(["verified"]).confidence, "high")
        self.assertEqual(_response(["verified"], origin="chunk_evidence").confidence, "medium")
        self.assertEqual(_response(["verified", "unverified"]).confidence, "medium")
        self.assertEqual(_response([]).confidence, "low")
        self.assertEqual(_response(["verified"], insufficient=True).confidence, "low")

    def test_fields_are_in_the_published_schema(self):
        schema = RagAnswerResponse.model_json_schema(mode="serialization")
        for name in ("verification_summary", "confidence"):
            with self.subTest(name):
                self.assertIn(name, schema["properties"])
                self.assertIn(name, schema["required"])


if __name__ == "__main__":
    unittest.main()
