from datetime import UTC, datetime
from uuid import UUID

from app.modules.missions.exceptions import MissionNotFoundError
from app.modules.missions.models import Mission
from app.modules.missions.repository import MissionRepository
from app.modules.missions.schemas import MissionCreate, MissionUpdate


class MissionService:
    def __init__(self, repository: MissionRepository):
        self.repository = repository

    def create(self, data: MissionCreate) -> Mission:
        now = datetime.now(UTC)

        mission = Mission(
            **data.model_dump(),
            created_at=now,
            updated_at=now,
        )

        return self.repository.create(mission)

    def get(self, mission_id: UUID) -> Mission:
        mission = self.repository.get(mission_id)

        if mission is None:
            raise MissionNotFoundError("Mission not found")

        return mission

    def list_all(self) -> list[Mission]:
        return self.repository.list_all()

    def update(
        self,
        mission_id: UUID,
        data: MissionUpdate,
    ) -> Mission:
        changes = data.model_dump(
            mode="json",
            exclude_unset=True,
        )

        return self.repository.update(mission_id, changes)

    def delete(self, mission_id: UUID) -> None:
        self.repository.delete(mission_id)
