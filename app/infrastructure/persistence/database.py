"""Persistance SQLAlchemy : engine, session, unit of work.

Pourquoi SQLAlchemy 2 + requêtes paramétrées : injection SQL impossible par
construction (aucune concaténation de chaînes), migrations versionnées via
Alembic, style typé moderne.

L'UnitOfWork partage la session de la requête : repositories et cas d'usage
vivent dans UNE seule transaction — atomicité garantie (tout ou rien).
"""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.domain.ports import UnitOfWork


class SqlAlchemyUnitOfWork(UnitOfWork):
    """UoW adossé à une session existante (fournie par l'injection FastAPI).

    `commit` valide l'ensemble des écritures du cas d'usage ; toute exception
    déclenche un rollback complet — jamais d'état partiel en base.
    """

    def __init__(self, session: Session) -> None:
        self.session = session

    def __enter__(self) -> "SqlAlchemyUnitOfWork":
        return self

    def __exit__(self, *exc: object) -> None:
        if exc[0] is not None:
            self.session.rollback()

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()


def build_session_factory(database_url: str) -> "sessionmaker[Session]":
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, pool_pre_ping=True, connect_args=connect_args)
    return sessionmaker(bind=engine, expire_on_commit=False)
