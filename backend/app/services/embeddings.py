"""
Embeddings all-MiniLM-L6-v2 exécutés avec ONNX Runtime, sans PyTorch.
"""

import tempfile
from pathlib import Path
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
from langchain_core.embeddings import Embeddings


class OnnxMiniLM(ONNXMiniLM_L6_V2):
    # En production, seul le dossier temporaire est accessible en écriture
    DOWNLOAD_PATH = Path(tempfile.gettempdir()) / "onnx_models" / ONNXMiniLM_L6_V2.MODEL_NAME


class OnnxEmbeddings(Embeddings):
    def __init__(self):
        self._model = OnnxMiniLM(preferred_providers=["CPUExecutionProvider"])

    def embed_documents(self, texts: list) -> list:
        return [vector.tolist() for vector in self._model(texts)]

    def embed_query(self, text: str) -> list:
        return self.embed_documents([text])[0]
