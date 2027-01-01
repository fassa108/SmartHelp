import logging
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from groq import APIStatusError, RateLimitError
from typing import Optional
from app.models.schemas import TicketResponse
from app.core.orchestrator import Orchestrator

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Support Tickets"])
# Routes de test : actives seulement avec DEBUG=true (voir main.py)
test_router = APIRouter(prefix="/test", tags=["Tests"])
MAX_DESCRIPTION = 5000
orchestrator = None


def get_orchestrator() -> Orchestrator:
    """Charge les services IA à la première réclamation, pas au démarrage de l'API."""
    global orchestrator
    if orchestrator is None:
        orchestrator = Orchestrator()
    return orchestrator


@router.post("/support-ticket", response_model=TicketResponse)
async def create_support_ticket(
    audio: Optional[UploadFile] = File(None),
    image: Optional[UploadFile] = File(None),
    description: Optional[str] = Form(None)
):
    description = (description or "").strip() or None
    if not audio and not image and not description:
        raise HTTPException(400, "Au moins un fichier ou une description est requis")
    if description and len(description) > MAX_DESCRIPTION:
        raise HTTPException(413, f"Message trop long (maximum {MAX_DESCRIPTION} caractères)")

    try:
        return TicketResponse(**await get_orchestrator().process(audio, image, description))
    except HTTPException:
        raise
    except RateLimitError:
        raise HTTPException(503, "Le service est très sollicité. Réessayez dans une minute.")
    except Exception as error:
        # Le détail reste dans les journaux du serveur, sans le contenu de la réclamation
        code = error.status_code if isinstance(error, APIStatusError) else ""
        logger.error("Analyse impossible : %s %s", type(error).__name__, code)
        raise HTTPException(500, "L'analyse a échoué. Réessayez dans un instant.")


@test_router.post("/audio")
async def test_audio(audio: UploadFile = File(...)):
    """
    Teste uniquement le service audio (Whisper).
    """
    try:
        from app.utils.validators import read_file_within_limit, validate_audio_file
        from app.services.audio_service import AudioService
        
        audio_bytes = await read_file_within_limit(audio)
        validate_audio_file(audio, audio_bytes)
        
        service = AudioService()
        transcription = service.transcribe(audio_bytes, audio.filename)
        
        return {
            "success": True,
            "filename": audio.filename,
            "transcription": transcription
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@test_router.post("/image")
async def test_image(image: UploadFile = File(...)):
    """
    Teste uniquement le service vision (description d'image).
    """
    try:
        from app.utils.validators import read_file_within_limit, validate_image_file
        from app.services.vision_service import VisionService
        
        image_bytes = await read_file_within_limit(image)
        validate_image_file(image, image_bytes)
        
        service = VisionService()
        description = service.analyser(image_bytes)
        
        return {
            "success": True,
            "filename": image.filename,
            "description": description
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@test_router.post("/rag")
async def test_rag(question: str):
    """
    Teste uniquement le service RAG.
    """
    try:
        from app.services.rag_service import RAGService
        
        service = RAGService()
        results = service.query(question, top_k=3)
        
        return {
            "success": True,
            "question": question,
            "results": results
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@test_router.post("/diagnostic")
async def test_diagnostic(
    description: Optional[str] = None,
    transcription: Optional[str] = None,
    description_image: Optional[str] = None,
    rag_rule: Optional[str] = None
):
    """
    Teste uniquement le service diagnostic (LLM Groq).
    """
    try:
        from app.services.diagnostic_service import DiagnosticService
        
        service = DiagnosticService()
        result = service.diagnostiquer(
            description=description,
            transcription=transcription,
            description_image=description_image,
            rag_rule=rag_rule
        )
        
        return {
            "success": True,
            "diagnostic": result
        }
    except Exception as e:
        return {"success": False, "error": str(e)}
