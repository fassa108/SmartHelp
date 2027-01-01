"""
Service RAG avec ChromaDB
Recherche documentaire dans la FAQ interne.
"""

from langchain_chroma import Chroma
from app.services.embeddings import OnnxEmbeddings
from app.config import settings


class RAGService:
    _instance = None
    _retriever = None
    _vector_store = None

    def __new__(cls):
        if cls._instance is None:
            instance = super().__new__(cls)
            instance._initialize()
            # Gardée seulement si l'initialisation a réussi
            cls._instance = instance
        return cls._instance

    def _initialize(self):
        """Initialise ChromaDB avec la FAQ."""
        embeddings = OnnxEmbeddings()
        self._create_chromadb(embeddings)
        
        self._retriever = self._vector_store.as_retriever(
            search_kwargs={"k": settings.TOP_K_RESULTS}
        )

    def _create_chromadb(self, embeddings):
        """Cree et indexe ChromaDB (en memoire) a partir du fichier FAQ."""
        with open(settings.FAQ_PATH, "r", encoding="utf-8") as f:
            content = f.read()
        
        chunks = self._extract_sections(content)
        
        self._vector_store = Chroma.from_texts(
            texts=chunks,
            embedding=embeddings
        )

    def _extract_sections(self, content: str) -> list:
        """Extrait les règles du fichier."""
        chunks = []
        current_rule = ""
        
        for line in content.split('\n'):
            if line.strip().startswith('- Règle'):
                if current_rule:
                    chunks.append(current_rule)
                current_rule = line + "\n"
            else:
                current_rule += line + "\n"
        
        if current_rule:
            chunks.append(current_rule)
        
        return chunks or [content]

    def query(self, question: str, top_k: int = None) -> list:
        """Recherche les chunks les plus pertinents via ChromaDB."""
        if top_k is None:
            top_k = settings.TOP_K_RESULTS
        
        self._retriever.search_kwargs["k"] = top_k
        docs = self._retriever.invoke(question)
        return [doc.page_content for doc in docs]
