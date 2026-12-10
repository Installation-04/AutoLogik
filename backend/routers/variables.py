from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models import Variable
from backend.schemas import KEY_RE, VariableResponse, VariableUpsert

router = APIRouter()
MASKED = "********"


def _out(v: Variable) -> VariableResponse:
    return VariableResponse(key=v.key, value=MASKED if v.is_secret else v.value, is_secret=v.is_secret, updated_at=v.updated_at)


@router.get("/", response_model=list[VariableResponse])
def list_variables(db: Session = Depends(get_db)):
    return [_out(v) for v in db.query(Variable).order_by(Variable.key).all()]


@router.put("/{key}", response_model=VariableResponse)
def upsert_variable(key: str, data: VariableUpsert, db: Session = Depends(get_db)):
    if not KEY_RE.match(key):
        raise HTTPException(422, "Key must match [A-Za-z_][A-Za-z0-9_]* (max 64 chars)")
    var = db.get(Variable, key)
    if var is None:
        if data.value is None:
            raise HTTPException(422, "value is required for a new variable")
        var = Variable(key=key, value=data.value, is_secret=data.is_secret)
        db.add(var)
    else:
        if data.value is not None and data.value != MASKED:
            var.value = data.value
        var.is_secret = data.is_secret
    db.commit()
    db.refresh(var)
    return _out(var)


@router.delete("/{key}", status_code=204)
def delete_variable(key: str, db: Session = Depends(get_db)):
    var = db.get(Variable, key)
    if not var:
        raise HTTPException(404, "Variable not found")
    db.delete(var)
    db.commit()
