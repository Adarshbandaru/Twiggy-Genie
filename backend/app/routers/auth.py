"""Evaluation token endpoint — exact competition contract."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.auth import issue_access_token
from app.db import get_db
from app.models import User, UserProfile
from app.schemas import EvalTokenRequest, EvalTokenResponse

router = APIRouter(prefix="/api/eval", tags=["auth"])


@router.post("/token", response_model=EvalTokenResponse)
def create_eval_token(
    payload: EvalTokenRequest,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    """Create a fresh eval user, profile, and 256-bit opaque bearer token.

    Returns exact competition contract: {"token": "..."}.
    """
    user = User(is_eval=True)
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        diet=payload.diet,
        allergens=list(payload.allergens),
        city=payload.city,
        budget=payload.budget,
    )
    db.add(profile)
    db.flush()

    plaintext_token, _ = issue_access_token(db, user.id, scope="mcp:commerce")
    db.commit()

    return EvalTokenResponse(token=plaintext_token)
