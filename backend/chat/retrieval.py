import asyncio
import hashlib
import json
import os
import tempfile
import time
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher

from langchain_core.documents import Document

from schemes.knowledge import KnowledgeBase

from .providers import ProviderError, Settings, WorkersEmbeddings

ALIASES = {
    'shravan_bal': (
        'shravan bal', 'shrawan bal', 'shravanbal', 'shrawanbal', 'sravan bal',
        'श्रावण बाळ', 'श्रावणबाळ', 'श्रवण बाल', 'श्रावणबाल', 'श्रवण बाळ', 'श्रवणबाळ', 'श्रवणबाल',
        'श्रवणबाळसेवा', 'श्रावणबाळसेवा', 'श्रावणबालसेवा', 'श्रवणबालसेवा',
    ),
    'ignoaps': ('indira gandhi', 'indira pension', 'इंदिरा गांधी', 'इंदिरा पेंशन', 'nsap'),
    'sanjay_gandhi': ('sanjay gandhi', 'niradhar anudan', 'संजय गांधी', 'निराधार अनुदान'),
}
TOPICS = {
    'eligibility': 'Eligibility पात्रता योग्यता age उम्र वय income आय उत्पन्न BPL pension पेंशन पेन्शन',
    'benefits': 'Benefits amount payment money लाभ रक्कम राशि पैसा कितना किती',
    'documents': 'Documents checklist papers कागदपत्रे कागदपत्रांची दस्तावेज़ दस्तावेज कागजात प्रमाणपत्र',
    'application': 'Application form office apply अर्ज आवेदन अप्लाई कार्यालय',
}


def normalize(text: str) -> str:
    return ' '.join(''.join(
        char if unicodedata.category(char)[0] in 'LMN' or char == '_' else ' '
        for char in unicodedata.normalize('NFKC', text).casefold() if unicodedata.category(char) != 'Cf'
    ).split())


def contains(text: str, term: str) -> bool:
    return f' {normalize(term)} ' in f' {text} '


@dataclass(frozen=True)
class SearchResult:
    documents: tuple[Document, ...]
    used_fallback: bool


class SchemeRetriever:
    def __init__(self, knowledge: KnowledgeBase, settings: Settings, embeddings: WorkersEmbeddings):
        self.settings = settings
        self.embeddings = embeddings
        self.aliases = {
            scheme.id: tuple(dict.fromkeys((
                scheme.id, *scheme.localization.names.model_dump().values(),
                *scheme.localization.alternative_names, *ALIASES.get(scheme.id, ()),
            )))
            for scheme in knowledge.schemes
        }
        self.keywords = {scheme.id: scheme.localization.search_keywords for scheme in knowledge.schemes}
        self.documents = self._documents(knowledge)
        fingerprint = hashlib.sha256(json.dumps({
            'version': 1, 'model': settings.embedding_model,
            'knowledge': knowledge.model_dump_json(),
            'documents': [doc.model_dump(mode='json') for doc in self.documents],
        }, sort_keys=True).encode()).hexdigest()
        self.path = settings.chat_index_dir / f'{fingerprint}.faiss'
        self._store = None
        self._last_failure = float('-inf')
        self._lock = asyncio.Lock()

    def _documents(self, knowledge: KnowledgeBase) -> tuple[Document, ...]:
        documents = []
        for scheme in knowledge.schemes:
            grouped = {
                'eligibility': tuple((item.text, item.source_ids) for item in (
                    scheme.description, scheme.geographical_scope, *scheme.target_beneficiaries, *scheme.eligibility_criteria,
                )),
                'benefits': tuple((f'₹{item.monthly_inr} per month. {item.text}', item.source_ids) for item in scheme.benefits),
                'documents': tuple((f'{item.name}. {item.guidance}', item.source_ids) for item in scheme.required_documents),
                'application': tuple((item.text, item.source_ids) for item in (*scheme.application_steps, *scheme.portals)),
            }
            for topic, items in grouped.items():
                source_ids = tuple(dict.fromkeys((
                    *(source_id for _, ids in items for source_id in ids),
                    *(source_id for note in scheme.limitations for source_id in note.source_ids),
                )))
                documents.append(Document(
                    id=f'{scheme.id}:{topic}',
                    page_content='\n'.join((
                        ', '.join((*self.aliases[scheme.id], *self.keywords[scheme.id])),
                        TOPICS[topic], *(item[0] for item in items),
                        *(f'{note.status}: {note.text}' for note in scheme.limitations),
                    )),
                    metadata={
                        'scheme_id': scheme.id, 'topic': topic, 'verified_on': scheme.verified_on.isoformat(),
                        'source_ids': source_ids,
                        'sources': [item.model_dump(mode='json') for item in knowledge.references(source_ids)],
                        'limitations': [item.model_dump(mode='json') for item in scheme.limitations],
                    },
                ))
        return tuple(documents)

    def named_schemes(self, text: str) -> tuple[str, ...]:
        text = normalize(text)
        return tuple(key for key, aliases in self.aliases.items() if any(contains(text, alias) for alias in aliases))

    def fuzzy_schemes(self, text: str) -> tuple[str, ...]:
        words = text.split()
        windows = {''.join(words[index:index + length]) for index in range(len(words)) for length in (1, 2, 3)}
        return tuple(
            key for key in self.aliases
            if any(
                len(anchor) >= 7 and abs(len(anchor) - len(window)) <= 1
                and anchor[:2] == window[:2]
                and SequenceMatcher(None, anchor, window, autojunk=False).ratio() >= 1 - 1 / len(anchor)
                for alias in ALIASES.get(key, ()) for anchor in (normalize(alias).replace(' ', ''),)
                for window in windows
            )
        )

    def _local_score(self, query: str, doc: Document, topic: str | None) -> int:
        scheme_id = doc.metadata['scheme_id']
        keywords = self.keywords[scheme_id]
        matches = sum(4 if contains(query, term) else 0 for term in keywords)
        terms = {word for term in keywords for word in normalize(term).split() if len(word) > 2}
        topic_words = set(normalize(TOPICS[doc.metadata['topic']]).split())
        words = set(query.split())
        return matches + len(terms & words) + len(topic_words & words) + 10 * (topic == doc.metadata['topic'])

    def _restore(self):
        import faiss
        from langchain_community.docstore.in_memory import InMemoryDocstore
        from langchain_community.vectorstores import FAISS

        try:
            index = faiss.read_index(str(self.path))
        except RuntimeError:
            return None
        if not isinstance(index, faiss.IndexFlatL2) or index.ntotal != len(self.documents) or index.d < 1:
            return None
        ids = [doc.id for doc in self.documents]
        return FAISS(
            self.embeddings, index, InMemoryDocstore(dict(zip(ids, self.documents, strict=True))),
            dict(enumerate(ids)), normalize_L2=True,
        )

    def _write(self, index) -> None:
        import faiss

        self.path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent, suffix='.tmp', delete=False) as file:
            temporary = file.name
        try:
            faiss.write_index(index, temporary)
            os.replace(temporary, self.path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    async def _index(self):
        async with self._lock:
            if self._store is not None:
                return self._store
            if time.monotonic() - self._last_failure < 30:
                raise ProviderError('Vector index is temporarily unavailable')
            try:
                from langchain_community.vectorstores import FAISS

                if self.path.is_file():
                    self._store = await asyncio.to_thread(self._restore)
                if self._store is None:
                    texts = [doc.page_content for doc in self.documents]
                    vectors = await self.embeddings.aembed_documents(texts)
                    self._store = FAISS.from_embeddings(
                        zip(texts, vectors, strict=True), self.embeddings,
                        metadatas=[doc.metadata for doc in self.documents],
                        ids=[doc.id for doc in self.documents], normalize_L2=True,
                    )
                    try:
                        await asyncio.to_thread(self._write, self._store.index)
                    except (OSError, RuntimeError):
                        # A read-only deployment can continue using its in-memory index.
                        pass
                return self._store
            except (ProviderError, ImportError, OSError, RuntimeError, ValueError):
                self._last_failure = time.monotonic()
                raise

    async def search(self, query: str, *, scheme_ids: tuple[str, ...] = (), topic: str | None = None,
                     semantic: bool = True) -> SearchResult:
        normalized = normalize(query)
        scheme_ids = scheme_ids or self.named_schemes(normalized)
        candidates = tuple(doc for doc in self.documents if (
            (not scheme_ids or doc.metadata['scheme_id'] in scheme_ids)
            and (topic is None or doc.metadata['topic'] == topic)
        ))
        top_k = self.settings.chat_retrieval_top_k
        local = sorted(candidates, key=lambda doc: self._local_score(normalized, doc, topic), reverse=True)
        if not self.embeddings.provider.enabled:
            return SearchResult(tuple(local[:top_k]), True)
        if not semantic:
            return SearchResult(tuple(local), False)
        try:
            store = await self._index()
            if len(local) == 1:
                # A fixed scheme and topic already identify the only eligible document.
                return SearchResult(tuple(local), False)
            query_vector = await self.embeddings.aembed_query(query)
            if store.index.d != len(query_vector):
                raise ProviderError('Embedding dimension changed')
            allowed = {doc.id for doc in candidates}
            matches = store.similarity_search_by_vector(query_vector, k=len(self.documents))
            # Prefer lexical matches when the query contains a catalog keyword, then vector rank.
            ranked = sorted((doc for doc in matches if doc.id in allowed),
                            key=lambda doc: self._local_score(normalized, doc, topic), reverse=True)
            return SearchResult(tuple(ranked[:top_k]), False)
        except (ProviderError, ImportError, OSError, RuntimeError, ValueError):
            return SearchResult(tuple(local[:top_k]), True)
