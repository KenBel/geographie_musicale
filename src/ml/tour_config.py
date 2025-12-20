from dataclasses import dataclass

@dataclass(frozen=True)
class TourConfig:
    # Fenêtre passée utilisée pour calculer les features
    LOOKBACK_DAYS: int = 28

    # Fenêtre future utilisée comme target (demande future)
    HORIZON_DAYS: int = 14

    # Split temporel
    TRAIN_RATIO: float = 0.8

    # Dataset final
    DATASET_PATH: str = "data/processed/tour_planner_dataset.csv"

    # Modèle sauvegardé
    MODEL_PATH: str = "models/tour_planner.joblib"
