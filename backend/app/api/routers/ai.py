"""AI model registry and inference status router."""

from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import AIModel
from app.schemas.domain import AIModelOut

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/models", response_model=List[AIModelOut])
def list_models(db: Session = Depends(get_db)) -> list[AIModel]:
    return db.query(AIModel).order_by(AIModel.id.asc()).all()
