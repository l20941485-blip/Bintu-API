from bintu.rag.answer_factory import build_rag_answer_service


def test_builder_service_has_revision_source_repository_and_observer():
    service = build_rag_answer_service(object())
    assert getattr(service, "_revision_source_repository", None) is not None
    assert getattr(service, "_observer", None) is not None
