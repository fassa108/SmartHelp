from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings
from app.routes import router, test_router

app = FastAPI(
    title=settings.APP_NAME,
    debug=settings.DEBUG
)

# === CORS ===
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",    
        "http://localhost:3000",    
        "http://127.0.0.1:5173",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
if settings.DEBUG:
    app.include_router(test_router)

@app.get("/")
async def root():
    return {"message": "Support Ticket Assistant API"}

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        # Présence des réglages uniquement, jamais leur valeur
        "groq": bool(settings.GROQ_API_KEY),
        "database": bool(settings.DATABASE_URL),
    }
