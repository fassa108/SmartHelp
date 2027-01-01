"""
Embeddings all-MiniLM-L6-v2 exécutés avec ONNX Runtime, sans PyTorch.

Le modèle est chargé directement en mémoire : en production, l'espace disque est
très limité.
"""

import hashlib
import io
import tarfile
from functools import cached_property
import httpx
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
from langchain_core.embeddings import Embeddings


class OnnxMiniLM(ONNXMiniLM_L6_V2):
    def _download_model_if_not_exists(self) -> None:
        """Rien à écrire sur le disque : voir _fichiers."""

    @cached_property
    def _fichiers(self) -> dict:
        """Télécharge l'archive du modèle et en extrait les deux fichiers utiles."""
        response = httpx.get(self.MODEL_DOWNLOAD_URL, timeout=60, follow_redirects=True)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != self._MODEL_SHA256:
            raise ValueError("Modèle d'embeddings corrompu")

        with tarfile.open(fileobj=io.BytesIO(response.content), mode="r:gz") as archive:
            return {
                nom: archive.extractfile(f"{self.EXTRACTED_FOLDER_NAME}/{nom}").read()
                for nom in ("model.onnx", "tokenizer.json")
            }

    @cached_property
    def tokenizer(self):
        tokenizer = self.Tokenizer.from_str(self._fichiers["tokenizer.json"].decode("utf-8"))
        tokenizer.enable_truncation(max_length=256)
        tokenizer.enable_padding(pad_id=0, pad_token="[PAD]", length=256)
        return tokenizer

    @cached_property
    def model(self):
        return self.ort.InferenceSession(
            self._fichiers["model.onnx"], providers=["CPUExecutionProvider"]
        )


class OnnxEmbeddings(Embeddings):
    def __init__(self):
        self._model = OnnxMiniLM(preferred_providers=["CPUExecutionProvider"])

    def embed_documents(self, texts: list) -> list:
        return [vector.tolist() for vector in self._model(texts)]

    def embed_query(self, text: str) -> list:
        return self.embed_documents([text])[0]
