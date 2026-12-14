from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.services.operations_service import OperationsService

router = APIRouter(prefix='/api/operations', tags=['Operations assistant (read-only)'])

class Question(BaseModel):
    model_config = ConfigDict(extra='forbid')
    message: str = Field(min_length=1, max_length=500)
    use_ai: bool = False
    wait_minutes: int = Field(default=15, ge=1, le=120)

    @field_validator('message')
    @classmethod
    def trim_message(cls, value):
        value = value.strip()
        if not value: raise ValueError('Enter a question.')
        return value


def get_operations_service():
    return OperationsService()


@router.get('/brief')
def brief(wait_minutes: int = Query(15,ge=1,le=120), service: OperationsService = Depends(get_operations_service)):
    return service.brief(wait_minutes)


@router.post('/ask')
def ask(payload: Question, service: OperationsService = Depends(get_operations_service)):
    return service.ask(payload.message, payload.use_ai, payload.wait_minutes)
