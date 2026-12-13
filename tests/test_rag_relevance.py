from types import SimpleNamespace

import pytest

from rag_engine import retrieve_relevant_chunks


class ScoredStore:
    def __init__(self, scored_documents):
        self.scored_documents = scored_documents
        self.search_calls = []

    def similarity_search_with_relevance_scores(self, question, k):
        self.search_calls.append((question, k))
        return self.scored_documents[:k]


def _document(text, chunk_type="page_content"):
    return SimpleNamespace(
        page_content=text,
        metadata={"page": 1, "chunk_id": text, "chunk_type": chunk_type},
    )


def test_retriever_filters_irrelevant_passages_and_does_not_append_metadata():
    relevant = _document("The statement period is January to March.")
    unrelated_metadata = _document("Account name and branch details.", "account_metadata")
    store = ScoredStore([(relevant, 0.82), (unrelated_metadata, 0.12)])

    results = retrieve_relevant_chunks(store, "What period does this statement cover?", k=4)

    assert results == [relevant]
    assert store.search_calls == [("What period does this statement cover?", 4)]


def test_retriever_keeps_metadata_only_when_the_query_scores_it_as_relevant():
    metadata = _document("Account name and branch details.", "account_metadata")
    store = ScoredStore([(metadata, 0.7)])

    assert retrieve_relevant_chunks(store, "Which bank branch is shown?", k=4) == [metadata]


def test_retriever_returns_no_passages_when_every_score_is_below_threshold():
    store = ScoredStore([(_document("A passage from the PDF."), 0.2)])

    assert retrieve_relevant_chunks(store, "What is the weather?", k=4) == []


def test_retriever_rejects_invalid_threshold():
    store = ScoredStore([])

    with pytest.raises(ValueError, match="between 0 and 1"):
        retrieve_relevant_chunks(store, "question", min_relevance_score=1.5)
