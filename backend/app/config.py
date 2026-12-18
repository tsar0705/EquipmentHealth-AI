"""Application settings for EquipmentHealth AI local backend."""

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Configuration bound to local-only execution."""

    app_name: str = "EquipmentHealth AI Backend"
    app_version: str = "0.2.0"
    host: str = "127.0.0.1"
    port: int = 8000
    log_level: str = "INFO"

    base_dir: Path = Path(__file__).resolve().parent.parent
    artifacts_dir: Path = base_dir / "artifacts"
    model_filename: str = "model_bundle.joblib"
    metadata_filename: str = "model_metadata.json"
    database_path: Path = base_dir / "equipment_health.db"

    max_csv_bytes: int = 20 * 1024 * 1024  # 20 MB
    max_csv_rows: int = 50_000

    dataset_attribution: str = (
        "UCI AI4I 2020 Predictive Maintenance Dataset (Synthetic), "
        "Stephan Matzka, HTW Berlin, CC BY 4.0"
    )
    probabilistic_disclaimer: str = (
        "Model outputs represent calibrated statistical failure risk for current sensor "
        "readings, not a guarantee of future failure or remaining useful life (RUL)."
    )
    advisory_disclaimer: str = (
        "Advisory Only: Rules are inspired by the synthetic AI4I 2020 dataset and are "
        "not validated maintenance or safety limits for real-world industrial machinery."
    )

    @property
    def model_path(self) -> Path:
        """Trusted local path for the trained model bundle."""
        return (self.artifacts_dir / self.model_filename).resolve()

    @property
    def metadata_path(self) -> Path:
        """Trusted local path for the trained model metadata JSON."""
        return (self.artifacts_dir / self.metadata_filename).resolve()


settings = Settings()
