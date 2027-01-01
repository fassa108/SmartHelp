"""
Base de données PostgreSQL - historique des réclamations.
"""

import logging
from datetime import datetime
from functools import lru_cache
from typing import Optional
from sqlalchemy import DateTime, Float, Text, create_engine, func, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column
from sqlalchemy.pool import NullPool
from app.config import settings

logger = logging.getLogger(__name__)

# Schéma à part : contrairement à "public", il n'est pas exposé par l'API de Supabase
SCHEMA = "smarthelp"


class Base(DeclarativeBase):
    pass


class Ticket(Base):
    __tablename__ = "tickets"
    __table_args__ = {"schema": SCHEMA}

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    description: Mapped[Optional[str]] = mapped_column(Text)
    transcription: Mapped[Optional[str]] = mapped_column(Text)
    description_image: Mapped[Optional[str]] = mapped_column(Text)
    rag_rule: Mapped[Optional[str]] = mapped_column(Text)
    ticket_status: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float] = mapped_column(Float)
    reasoning: Mapped[Optional[str]] = mapped_column(Text)


@lru_cache(maxsize=1)
def get_engine():
    """Ouvre l'accès à la base et crée la table si elle n'existe pas."""
    url = make_url(settings.DATABASE_URL.strip()).set(drivername="postgresql+psycopg", query={})
    local = url.host in {None, "localhost", "127.0.0.1"}
    engine = create_engine(
        url,
        # Le pooler de Supabase gère déjà les connexions
        poolclass=NullPool,
        connect_args={
            "sslmode": "prefer" if local else "require",
            "connect_timeout": 10,
            "prepare_threshold": None,
        },
    )
    with engine.begin() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        Base.metadata.create_all(connection)
        connection.execute(text(f"ALTER TABLE {SCHEMA}.tickets ENABLE ROW LEVEL SECURITY"))
    return engine


def enregistrer_ticket(**champs) -> Optional[int]:
    """Enregistre une réclamation et renvoie son numéro.

    Une panne de la base ne doit pas priver le client de sa réponse : on renvoie None.
    """
    if not settings.DATABASE_URL:
        return None
    try:
        with Session(get_engine()) as session:
            ticket = Ticket(**champs)
            session.add(ticket)
            session.commit()
            return ticket.id
    except Exception as error:
        # Le type suffit : le message complet peut contenir la réclamation du client
        logger.error("Réclamation non enregistrée : %s", type(error).__name__)
        return None
