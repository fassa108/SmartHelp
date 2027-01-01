"""
Orchestrateur du pipeline de traitement des réclamations.
"""

import logging
from pathlib import Path
from threading import Lock
from typing import Optional
from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from app.config import settings
from app.database import enregistrer_ticket
from app.services.audio_service import AudioService
from app.services.vision_service import VisionService
from app.services.rag_service import RAGService
from app.services.diagnostic_service import DiagnosticService
from app.utils.validators import (
    validate_audio_file,
    validate_image_file,
    read_file_within_limit
)

logger = logging.getLogger(__name__)


class Orchestrator:
    def __init__(self):
        self._audio_service = AudioService()
        self._vision_service = VisionService()
        self._rag_service = None
        self._rag_lock = Lock()
        self._diagnostic_service = DiagnosticService()

    def _rechercher_regles(self, question: str) -> list:
        """Ouvre la base Chroma à la première recherche, puis l'interroge."""
        try:
            with self._rag_lock:
                if self._rag_service is None:
                    self._rag_service = RAGService()
            return self._rag_service.query(question, top_k=3)
        except Exception as error:
            # La FAQ est courte : sans recherche, le LLM la reçoit en entier
            detail = getattr(error, "strerror", None) or ""
            logger.error("Recherche Chroma impossible : %s %s", type(error).__name__, detail)
            return [Path(settings.FAQ_PATH).read_text(encoding="utf-8")]

    async def process(
        self,
        audio: Optional[UploadFile],
        image: Optional[UploadFile],
        description: Optional[str]
    ) -> dict:
        """
        Exécute le pipeline complet.
        """
        transcription = None
        description_image = None

        # === 1. TRAITEMENT AUDIO ===
        if audio:
            audio_bytes = await read_file_within_limit(audio)
            validate_audio_file(audio, audio_bytes)
            transcription = await run_in_threadpool(
                self._audio_service.transcribe, audio_bytes, audio.filename
            )

        # === 2. TRAITEMENT IMAGE ===
        if image:
            image_bytes = await read_file_within_limit(image)
            validate_image_file(image, image_bytes)
            description_image = await run_in_threadpool(
                self._vision_service.analyser, image_bytes
            )

        # === 3. RAG ===
        question = "\n".join(filter(None, [description, transcription, description_image]))
        regles = await run_in_threadpool(self._rechercher_regles, question) if question else []
        rag_rule = "\n\n".join(regles) or None

        # === 4. DIAGNOSTIC FINAL ===
        diagnostic = await run_in_threadpool(
            self._diagnostic_service.diagnostiquer,
            description=description,
            transcription=transcription,
            description_image=description_image,
            rag_rule=rag_rule
        )

        ticket = {
            "transcription": transcription,
            "description_image": description_image,
            "rag_rule": rag_rule,
            **diagnostic
        }

        # === 5. HISTORIQUE ===
        ticket_id = await run_in_threadpool(
            enregistrer_ticket, description=description, **ticket
        )
        return {"ticket_id": ticket_id, **ticket}
