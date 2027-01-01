"""
Service audio - Transcription avec Whisper, hébergé chez Groq.
"""

import os
from app.services.groq_client import get_groq_client
from app.config import settings


class AudioService:
    def transcribe(self, audio_bytes: bytes, filename: str = "audio.wav") -> str:
        """Transcrit un fichier audio (WAV, MP3 ou WebM) en texte."""
        # Seule l'extension est utile à l'API : le nom envoyé par le client est ignoré
        extension = os.path.splitext(filename or "")[1].lower() or ".wav"

        transcription = get_groq_client().audio.transcriptions.create(
            file=(f"audio{extension}", audio_bytes),
            model=settings.WHISPER_MODEL,
            response_format="json",
            temperature=0,
        )
        return transcription.text.strip()
