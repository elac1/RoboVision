from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Dataset, DetectionResult, Experiment, User
from app.schemas.experiment import (
    CountItem,
    DashboardOverview,
    RecentExperiment,
)

router = APIRouter(prefix="/dashboard", tags=["数据概览"])

STATUS_ORDER = ["pending", "running", "completed", "failed"]


@router.get("/overview", response_model=DashboardOverview)
def overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardOverview:
    total_users = int(db.scalar(select(func.count(User.id))) or 0)
    total_datasets = int(db.scalar(select(func.count(Dataset.id))) or 0)
    total_experiments = int(db.scalar(select(func.count(Experiment.id))) or 0)
    completed_experiments = int(
        db.scalar(
            select(func.count(Experiment.id)).where(
                Experiment.status == "completed"
            )
        )
        or 0
    )
    running_experiments = int(
        db.scalar(
            select(func.count(Experiment.id)).where(
                Experiment.status == "running"
            )
        )
        or 0
    )
    total_detections = int(
        db.scalar(select(func.coalesce(func.sum(Experiment.detection_count), 0))) or 0
    )
    total_tracks = int(
        db.scalar(select(func.coalesce(func.sum(Experiment.track_count), 0))) or 0
    )

    status_rows = db.execute(
        select(Experiment.status, func.count(Experiment.id)).group_by(
            Experiment.status
        )
    ).all()
    status_counts = {status: int(count) for status, count in status_rows}
    experiments_by_status = [
        CountItem(name=status, count=status_counts.get(status, 0))
        for status in STATUS_ORDER
    ]

    class_rows = db.execute(
        select(
            DetectionResult.class_name,
            func.count(DetectionResult.id),
        )
        .join(Experiment, DetectionResult.experiment_id == Experiment.id)
        .where(Experiment.status == "completed")
        .group_by(DetectionResult.class_name)
        .order_by(
            func.count(DetectionResult.id).desc(),
            DetectionResult.class_name,
        )
        .limit(10)
    ).all()
    detections_by_class = [
        CountItem(name=name, count=int(count)) for name, count in class_rows
    ]

    recent = db.scalars(
        select(Experiment)
        .options(
            selectinload(Experiment.dataset),
            selectinload(Experiment.creator),
        )
        .order_by(Experiment.created_at.desc(), Experiment.id.desc())
        .limit(5)
    ).all()

    return DashboardOverview(
        total_users=total_users,
        total_datasets=total_datasets,
        total_experiments=total_experiments,
        completed_experiments=completed_experiments,
        running_experiments=running_experiments,
        total_detections=total_detections,
        total_tracks=total_tracks,
        experiments_by_status=experiments_by_status,
        detections_by_class=detections_by_class,
        recent_experiments=[
            RecentExperiment(
                id=experiment.id,
                name=experiment.name,
                status=experiment.status,
                algorithm=experiment.algorithm,
                dataset_name=experiment.dataset.name if experiment.dataset else None,
                creator_name=(
                    experiment.creator.display_name if experiment.creator else None
                ),
                detection_count=experiment.detection_count,
                created_at=experiment.created_at,
            )
            for experiment in recent
        ],
    )

