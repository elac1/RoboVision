from app.models import Dataset, Experiment, User
from app.schemas.auth import UserOut
from app.schemas.dataset import DatasetOut
from app.schemas.experiment import ExperimentOut


def serialize_user(user: User) -> UserOut:
    return UserOut.model_validate(user)


def serialize_dataset(dataset: Dataset) -> DatasetOut:
    return DatasetOut.model_validate(dataset).model_copy(
        update={
            "uploader_name": dataset.uploader.display_name if dataset.uploader else None,
            "experiment_count": len(dataset.experiments),
            "video_url": f"/api/datasets/{dataset.id}/video",
        }
    )


def serialize_experiment(experiment: Experiment) -> ExperimentOut:
    return ExperimentOut.model_validate(experiment).model_copy(
        update={
            "dataset_name": experiment.dataset.name if experiment.dataset else None,
            "source_frames": (
                experiment.dataset.frame_count if experiment.dataset else None
            ),
            "creator_name": experiment.creator.display_name if experiment.creator else None,
            "result_video_url": (
                f"/api/experiments/{experiment.id}/result-video"
                if experiment.result_video_path
                else None
            ),
            "thumbnail_url": (
                f"/api/experiments/{experiment.id}/thumbnail"
                if experiment.thumbnail_path
                else None
            ),
            "has_result": bool(experiment.result_video_path),
        }
    )
