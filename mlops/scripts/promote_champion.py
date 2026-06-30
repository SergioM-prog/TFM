"""
Script de promoción manual: mueve el alias 'champion' al 'challenger' actual.
Se ejecuta tras validación humana de las métricas del nuevo modelo.

Uso:
  python promote_champion.py --project <id> --region europe-west1 --model impago-credito-lgbm
"""
import argparse
from google.cloud import aiplatform


def promote_challenger_to_champion(project_id: str, region: str, model_display_name: str) -> None:
    aiplatform.init(project=project_id, location=region)

    models = aiplatform.Model.list(
        filter=f'display_name="{model_display_name}"',
        project=project_id,
        location=region,
    )
    if not models:
        print(f"No existe ningún modelo con display_name='{model_display_name}'")
        return

    # Ordenar por version_create_time descendente
    models_sorted = sorted(models, key=lambda m: m.version_create_time, reverse=True)

    champion   = next((m for m in models_sorted if "champion"   in (m.version_aliases or [])), None)
    challenger = next((m for m in models_sorted if "challenger" in (m.version_aliases or [])), None)

    if not challenger:
        print("No hay ningún 'challenger' disponible para promover.")
        return

    print(f"Champion actual:   versión {champion.version_id if champion else 'ninguna'}")
    print(f"Challenger a subir: versión {challenger.version_id}  "
          f"| AUC: {challenger.labels.get('roc_auc', 'N/A')}")

    confirm = input("¿Promover challenger → champion? (yes/no): ")
    if confirm.lower() != "yes":
        print("Cancelado.")
        return

    # Los aliases se gestionan vía ModelRegistry, no sobre el objeto Model.
    registry = challenger.versioning_registry

    # Quitar alias 'champion' al modelo anterior
    if champion:
        registry.remove_version_aliases(target_aliases=["champion"], version=champion.version_id)

    # Asignar 'champion' al challenger y quitar 'challenger'
    registry.add_version_aliases(new_aliases=["champion"], version=challenger.version_id)
    registry.remove_version_aliases(target_aliases=["challenger"], version=challenger.version_id)

    print(f"Versión {challenger.version_id} promovida a 'champion'.")
    print("El endpoint de producción puede ahora apuntar al alias 'champion' sin cambiar la URL.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True)
    parser.add_argument("--region",  default="europe-west1")
    parser.add_argument("--model",   default="impago-credito-lgbm")
    args = parser.parse_args()
    promote_challenger_to_champion(args.project, args.region, args.model)
