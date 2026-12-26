
import mlflow
import mlflow.sklearn
from typing import Dict, Any
import logging

from core.config import settings

logger = logging.getLogger(__name__)


class MLflowClient:
    def __init__(self):
        self.experiment_name = settings.MLFLOW_EXPERIMENT_NAME
        self.setup_mlflow()

    def setup_mlflow(self):
        """Setup MLflow tracking using configured local or remote storage."""
        try:
            mlflow.set_tracking_uri(settings.MLFLOW_TRACKING_URI)
            mlflow.set_experiment(self.experiment_name)
            logger.info(
                "MLflow setup completed. Tracking URI: %s",
                settings.MLFLOW_TRACKING_URI
            )
        except Exception as e:
            logger.exception("MLflow setup failed: %s", e)
            raise

    def log_metric(self, key: str, value: float):
        """Log metric to MLflow."""
        try:
            mlflow.log_metric(key, value)
        except Exception as e:
            logger.error("Error logging metric %s: %s", key, e)

    def log_param(self, key: str, value: Any):
        """Log parameter to MLflow."""
        try:
            mlflow.log_param(key, value)
        except Exception as e:
            logger.error("Error logging param %s: %s", key, e)

    def log_prediction(self, model_name: str, inputs: Dict, outputs: Dict):
        """Log prediction details."""
        try:
            with mlflow.start_run(run_name=f"prediction-{model_name}"):
                mlflow.log_params(inputs)
                mlflow.log_metrics(outputs)
                mlflow.set_tag("model_type", model_name)
        except Exception as e:
            logger.error("Error logging prediction: %s", e)
