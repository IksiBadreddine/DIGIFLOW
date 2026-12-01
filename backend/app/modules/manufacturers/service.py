from __future__ import annotations

import unicodedata
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictAppError, NotFoundAppError, ValidationAppError
from app.modules.documents.schemas import DocumentList
from app.modules.documents.service import _document_out

from .models import Manufacturer, ManufacturerAlias
from .repository import ManufacturerRepository
from .schemas import ManufacturerCreate, ManufacturerList, ManufacturerOut, ManufacturerStatus, ManufacturerUpdate


def normalize_name(value: str) -> str:
    """Normalize Unicode, case and whitespace for deterministic identity checks."""
    normalized = unicodedata.normalize("NFKC", value or "")
    return " ".join(normalized.casefold().split())


def _alias_pairs(values: list[str]) -> list[tuple[str, str]]:
    pairs = [(value, normalize_name(value)) for value in values]
    if any(not normalized for _, normalized in pairs):
        raise ValidationAppError("Les alias ne peuvent pas être vides.")
    if len({normalized for _, normalized in pairs}) != len(pairs):
        raise ValidationAppError("Les alias doivent être uniques après normalisation.")
    return pairs


def _out(manufacturer: Manufacturer) -> ManufacturerOut:
    return ManufacturerOut(
        id=manufacturer.id,
        name=manufacturer.name,
        normalized_name=manufacturer.normalized_name,
        description=manufacturer.description,
        website_url=manufacturer.website_url,
        country=manufacturer.country,
        domains=list(manufacturer.domains or []),
        aliases=[alias.alias for alias in manufacturer.aliases],
        status=manufacturer.status,
        created_at=manufacturer.created_at,
        updated_at=manufacturer.updated_at,
        archived_at=manufacturer.archived_at,
    )


class ManufacturerService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ManufacturerRepository(db)

    def _ensure_available(self, values: set[str], exclude_id: str | None = None) -> None:
        if self.repo.find_collision(values, exclude_id):
            raise ConflictAppError("Le nom ou un alias du fabricant existe déjà.")

    def create(self, data: ManufacturerCreate, request_id: str | None = None) -> ManufacturerOut:
        normalized_name = normalize_name(data.name)
        aliases = _alias_pairs(data.aliases)
        alias_norms = {normalized for _, normalized in aliases}
        if normalized_name in alias_norms:
            raise ValidationAppError("Le nom du fabricant ne peut pas être un alias.")
        self._ensure_available({normalized_name, *alias_norms})
        manufacturer = Manufacturer(
            name=data.name,
            normalized_name=normalized_name,
            description=data.description,
            website_url=str(data.website_url) if data.website_url else None,
            country=data.country,
            domains=[domain.value for domain in data.domains],
            status=ManufacturerStatus.ACTIVE.value,
        )
        self.db.add(manufacturer)
        try:
            self.db.flush()
            for alias, normalized in aliases:
                self.db.add(
                    ManufacturerAlias(manufacturer_id=manufacturer.id, alias=alias, normalized_alias=normalized)
                )
            self.repo.audit(manufacturer.id, "MANUFACTURER_CREATED", request_id)
            self.db.commit()
            self.db.refresh(manufacturer)
            return _out(manufacturer)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError("Le nom ou un alias du fabricant existe déjà.") from exc
        except Exception:
            self.db.rollback()
            raise

    def get(self, manufacturer_id: str) -> ManufacturerOut:
        manufacturer = self.repo.get(manufacturer_id)
        if not manufacturer:
            raise NotFoundAppError("Fabricant introuvable")
        return _out(manufacturer)

    def list(self, limit, offset, *, status="active", domain=None, search=None) -> ManufacturerList:
        rows, total = self.repo.list(limit, offset, status=status, domain=domain, search=search)
        return ManufacturerList(items=[_out(row) for row in rows], total=total, limit=limit, offset=offset)

    def update(self, manufacturer_id: str, data: ManufacturerUpdate, request_id: str | None = None) -> ManufacturerOut:
        manufacturer = self.repo.get(manufacturer_id)
        if not manufacturer:
            raise NotFoundAppError("Fabricant introuvable")
        values = data.model_dump(exclude_unset=True)
        candidate_name = values.get("name", manufacturer.name)
        candidate_normalized = normalize_name(candidate_name)
        candidate_aliases = values.get("aliases", [alias.alias for alias in manufacturer.aliases])
        aliases = _alias_pairs(candidate_aliases)
        alias_norms = {normalized for _, normalized in aliases}
        if candidate_normalized in alias_norms:
            raise ValidationAppError("Le nom du fabricant ne peut pas être un alias.")
        self._ensure_available({candidate_normalized, *alias_norms}, exclude_id=manufacturer.id)
        manufacturer.name = candidate_name
        manufacturer.normalized_name = candidate_normalized
        for field in ("description", "country"):
            if field in values:
                setattr(manufacturer, field, values[field])
        if "website_url" in values:
            manufacturer.website_url = str(values["website_url"]) if values["website_url"] else None
        if "domains" in values:
            manufacturer.domains = [
                domain.value if hasattr(domain, "value") else domain for domain in values["domains"]
            ]
        if "aliases" in values:
            self.db.query(ManufacturerAlias).filter_by(manufacturer_id=manufacturer.id).delete(
                synchronize_session=False
            )
            for alias, normalized in aliases:
                self.db.add(
                    ManufacturerAlias(manufacturer_id=manufacturer.id, alias=alias, normalized_alias=normalized)
                )
        manufacturer.updated_at = datetime.now(timezone.utc)
        self.repo.audit(manufacturer.id, "MANUFACTURER_UPDATED", request_id)
        try:
            self.db.commit()
            self.db.refresh(manufacturer)
            return _out(manufacturer)
        except IntegrityError as exc:
            self.db.rollback()
            raise ConflictAppError("Le nom ou un alias du fabricant existe déjà.") from exc

    def archive(self, manufacturer_id: str, request_id: str | None = None) -> ManufacturerOut:
        manufacturer = self.repo.get(manufacturer_id)
        if not manufacturer:
            raise NotFoundAppError("Fabricant introuvable")
        if manufacturer.status != ManufacturerStatus.ARCHIVED.value:
            manufacturer.status = ManufacturerStatus.ARCHIVED.value
            manufacturer.archived_at = datetime.now(timezone.utc)
            manufacturer.updated_at = datetime.now(timezone.utc)
            self.repo.audit(manufacturer.id, "MANUFACTURER_ARCHIVED", request_id)
            self.db.commit()
        return _out(manufacturer)

    def documents(self, manufacturer_id: str, limit: int, offset: int) -> DocumentList:
        if not self.repo.get(manufacturer_id):
            raise NotFoundAppError("Fabricant introuvable")
        rows, total = self.repo.documents(manufacturer_id, limit, offset)
        return DocumentList(
            items=[_document_out(self.db, row) for row in rows], total=total, limit=limit, offset=offset
        )
