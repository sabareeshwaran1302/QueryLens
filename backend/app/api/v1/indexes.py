import uuid
from typing import List

from fastapi import APIRouter, Depends

from app.core.dependencies import get_authorized_connection
from app.models.connection import DatabaseConnection
from app.schemas.index import IndexAnalysisResponse, IndexRecommendationItem
from app.services import index_service

router = APIRouter(tags=["Index Analysis"])


@router.get("/connections/{connection_id}/indexes", response_model=IndexAnalysisResponse)
def list_indexes(
    connection_id: uuid.UUID,
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> IndexAnalysisResponse:
    return index_service.get_index_analysis(connection)


@router.get(
    "/connections/{connection_id}/indexes/recommendations",
    response_model=List[IndexRecommendationItem],
)
def index_recommendations(
    connection_id: uuid.UUID,
    connection: DatabaseConnection = Depends(get_authorized_connection),
) -> List[IndexRecommendationItem]:
    return index_service.get_index_analysis(connection).recommendations
