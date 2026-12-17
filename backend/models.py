import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def new_id() -> str:
    return uuid.uuid4().hex


class Folder(Base):
    __tablename__ = "folders"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    parent_id: Mapped[str | None] = mapped_column(String, ForeignKey("folders.id", ondelete="CASCADE"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Program(Base):
    __tablename__ = "programs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    folder_id: Mapped[str | None] = mapped_column(String, ForeignKey("folders.id", ondelete="CASCADE"), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    vendor: Mapped[str] = mapped_column(String(20), default="rockwell")  # rockwell | siemens | schneider
    description: Mapped[str] = mapped_column(Text, default="")
    spec: Mapped[str] = mapped_column(Text, default="")        # cahier des charges / notes
    plc_model: Mapped[str] = mapped_column(String(60), default="")    # automate cible (ex. 1756-L83E, S7-1500, M241)
    plc_version: Mapped[str] = mapped_column(String(30), default="")  # version du logiciel/firmware cible (ex. 32.00, V18)
    format_ref: Mapped[str] = mapped_column(String(32), default="")   # référence de format choisie (voir FormatRef)
    content: Mapped[str] = mapped_column(Text, default='{"tags":[],"routines":[]}')  # JSON (voir plc/ir.py)
    chat: Mapped[str] = mapped_column(Text, default="[]")      # historique de l'assistant
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Setting(Base):
    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")


class ProgramVersion(Base):
    """Instantané nommé d'un programme (historique local, inclus dans les sauvegardes)."""
    __tablename__ = "program_versions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    program_id: Mapped[str] = mapped_column(String, ForeignKey("programs.id", ondelete="CASCADE"), index=True)
    label: Mapped[str] = mapped_column(String(120), default="")
    auto: Mapped[bool] = mapped_column(default=False)          # créé automatiquement (avant IA, avant restauration…)
    content: Mapped[str] = mapped_column(Text, default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class FormatRef(Base):
    """Référence de format : analyse d'un export réel (L5X, PLCopen, SCL…) d'une version donnée du logiciel du fabricant."""
    __tablename__ = "format_refs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    vendor: Mapped[str] = mapped_column(String(20), default="rockwell")
    name: Mapped[str] = mapped_column(String(120), default="")
    kind: Mapped[str] = mapped_column(String(20), default="xml")      # l5x | plcopen | xml | text
    filename: Mapped[str] = mapped_column(String(200), default="")
    analysis: Mapped[str] = mapped_column(Text, default="{}")         # JSON produit par plc/refs.analyze
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
