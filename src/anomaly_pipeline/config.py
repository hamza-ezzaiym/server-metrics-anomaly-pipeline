"""Configuration : source des données, liste des séries et paramètres."""
import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "data"))
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://metrics:metrics@localhost:5432/metrics")

# Commit figé : le jeu de données ne peut pas changer entre deux exécutions.
NAB_COMMIT = "ea702d75cc2258d9d7dd35ca8e5e2539d71f3140"
NAB_URL = f"https://raw.githubusercontent.com/numenta/NAB/{NAB_COMMIT}"
LABELS_PATH = "labels/combined_windows.json"

FREQ = "5min"  # pas de mesure de CloudWatch

# Les seuils sont choisis sur "dev" et les résultats annoncés sont mesurés sur "test".
# Une série entière est dans l'un ou dans l'autre, jamais dans les deux.
SERIES = {
    "ec2_cpu_utilization_24ae8d": "dev",
    "ec2_cpu_utilization_5f5533": "dev",
    "ec2_cpu_utilization_825cc2": "dev",
    "ec2_cpu_utilization_c6585a": "dev",
    "ec2_disk_write_bytes_1ef3de": "dev",
    "ec2_network_in_257a54": "dev",
    "elb_request_count_8c0756": "dev",
    "rds_cpu_utilization_cc0c53": "dev",
    "ec2_cpu_utilization_53ea38": "test",
    "ec2_cpu_utilization_77c1ca": "test",
    "ec2_cpu_utilization_ac20cd": "test",
    "ec2_cpu_utilization_fe7f93": "test",
    "ec2_disk_write_bytes_c0d644": "test",
    "ec2_network_in_5abac7": "test",
    "grok_asg_anomaly": "test",
    "iio_us-east-1_i-a2eb1cd9_NetworkIn": "test",
    "rds_cpu_utilization_e47b3b": "test",
}
