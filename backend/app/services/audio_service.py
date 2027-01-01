import io
import math
import os
import torch
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly
from transformers import pipeline
from app.config import settings


class AudioService:
    _instance = None
    _pipe = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialize()
        return cls._instance

    def _initialize(self):
        """Charge le modèle Whisper une seule fois (Singleton)."""
        device = 0 if torch.cuda.is_available() and settings.INFERENCE_DEVICE == "cuda" else -1
        
        self._pipe = pipeline(
            "automatic-speech-recognition",
            model=settings.WHISPER_MODEL,
            device=device
        )

    def transcribe(self, audio_bytes: bytes, filename: str = "audio.mp3") -> str:
        """Transcrit un fichier audio en texte."""
        if os.path.splitext(filename)[1].lower() == ".wav":
            sample_rate, samples = wavfile.read(io.BytesIO(audio_bytes))
            if samples.ndim > 1:
                samples = samples.astype(np.float32).mean(axis=1)

            if np.issubdtype(samples.dtype, np.integer):
                limits = np.iinfo(samples.dtype)
                if np.issubdtype(samples.dtype, np.unsignedinteger):
                    midpoint = (limits.max + 1) / 2
                    samples = (samples.astype(np.float32) - midpoint) / midpoint
                else:
                    scale = max(abs(limits.min), limits.max)
                    samples = samples.astype(np.float32) / scale
            else:
                samples = samples.astype(np.float32)

            target_rate = self._pipe.feature_extractor.sampling_rate
            if sample_rate != target_rate:
                divisor = math.gcd(sample_rate, target_rate)
                samples = resample_poly(
                    samples,
                    target_rate // divisor,
                    sample_rate // divisor,
                ).astype(np.float32)

            result = self._pipe(
                {"raw": samples, "sampling_rate": target_rate},
                return_timestamps=True,
            )
            return result["text"]

        # MP3 et WebM nécessitent FFmpeg pour être décodés par Transformers.
        # Créer le dossier uploads s'il n'existe pas
        os.makedirs("uploads", exist_ok=True)
        
        # Sauvegarder le fichier temporairement
        audio_path = f"uploads/{filename}"
        with open(audio_path, "wb") as f:
            f.write(audio_bytes)
        
        try:
            # Transcrire
            result = self._pipe(audio_path,
            return_timestamps = True)
            return result["text"]
        finally:
            # Nettoyer
            if os.path.exists(audio_path):
                os.remove(audio_path)
