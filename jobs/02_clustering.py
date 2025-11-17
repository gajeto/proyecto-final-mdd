import argparse
import json

from pyspark.ml.feature import VectorAssembler
from pyspark.ml.clustering import KMeans, KMeansModel
from pyspark.ml.evaluation import ClusteringEvaluator
from pyspark.sql import functions as F

from src.config import load_config
from src.spark_utils import create_spark
from src.features.nutrition_transformer import NutritionTransformer


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    return parser.parse_args()


def load_transformer_params(spark, params_dir: str) -> NutritionTransformer:
    df_params = spark.read.text(params_dir)
    params_json = df_params.limit(1).collect()[0]['value']
    params_dict = json.loads(params_json)
    return NutritionTransformer.from_dict(params_dict)


def select_optimal_k(df_vec,
                     k_min: int,
                     k_max: int,
                     k_step: int,
                     seed: int,
                     alpha_metric: float = 0.5):

    metrics = []

    evaluator = ClusteringEvaluator(
        featuresCol='features',
        predictionCol='cluster',
        metricName='silhouette',
        distanceMeasure='squaredEuclidean',
    )

    ks = list(range(k_min, k_max + 1, k_step))
    print(f'Probando K en el rango: {ks}')

    for k in ks:
        print(f'Entrenando KMeans con k={k} ...')
        kmeans = KMeans(
            k=k,
            seed=seed,
            featuresCol='features',
            predictionCol='cluster',
        )
        model = kmeans.fit(df_vec)
        df_pred = model.transform(df_vec)

        # WSSSE (elbow)
        try:
            wssse = float(model.summary.trainingCost)
        except Exception:
            # fallback si cambia API
            wssse = float(model.computeCost(df_vec))

        # Silhouette
        silhouette = float(evaluator.evaluate(df_pred))

        print(f' -> K={k}: WSSSE={wssse:.2f}, Silhouette={silhouette:.4f}')
        metrics.append((k, wssse, silhouette))

    # Normalizar WSSSE y Silhouette a [0, 1] para combinarlos
    wssse_vals = [m[1] for m in metrics]
    sil_vals = [m[2] for m in metrics]

    w_max, w_min = max(wssse_vals), min(wssse_vals)
    s_max, s_min = max(sil_vals), min(sil_vals)

    # Evitar división por cero
    w_range = w_max - w_min if w_max != w_min else 1.0
    s_range = s_max - s_min if s_max != s_min else 1.0

    best_k = None
    best_score = float('-inf')

    print('\nResumen métricas normalizadas y score combinado:')

    for (k, wssse, sil) in metrics:
        # Para WSSSE, más bajo es mejor → invertimos
        w_norm = (w_max - wssse) / w_range
        # Para silhouette, más alto es mejor
        s_norm = (sil - s_min) / s_range

        combined = alpha_metric * s_norm + (1.0 - alpha_metric) * w_norm
        print(
            f'K={k:3d} | WSSSE={wssse:12.2f} (norm={w_norm: .3f}) '
            f'| Sil={sil: .4f} (norm={s_norm: .3f}) '
            f'| Score={combined: .3f}'
        )

        if combined > best_score:
            best_score = combined
            best_k = k

    print(f'\nK óptimo seleccionado: {best_k} con score combinado={best_score:.3f}')
    return best_k


def main():
    args = parse_args()
    cfg = load_config(args.config)

    spark = create_spark(
        app_name=cfg['spark']['app_name'] + '-clustering',
        adaptive_enabled=cfg['spark']['adaptive_enabled'],
    )

    io_cfg = cfg['io']
    feat_cfg = cfg['features']
    clus_cfg = cfg['clustering']

    cleaned_path = io_cfg['cleaned_parquet']
    clustered_path = io_cfg['clustered_parquet']
    transformer_params_dir = io_cfg['transformer_params_dir']
    model_dir = io_cfg['kmeans_model_dir']

    nutr_cols = feat_cfg['numeric']

    # Leer dataset limpio + features YJZ
    df = spark.read.parquet(cleaned_path)

    # Cargar parámetros del NutritionTransformer 
    _ = load_transformer_params(spark, transformer_params_dir)

    # Columnas ya transformadas (yjz_)
    feature_cols_z = [f'yjz_{c}' for c in nutr_cols]

    assembler = VectorAssembler(
        inputCols=feature_cols_z,
        outputCol='features',
    )

    df_vec = assembler.transform(df).cache()

    # Parametrización de búsqueda de K
    seed = int(clus_cfg.get('seed', 42))
    alpha_metric = float(clus_cfg.get('alpha_metric', 0.5))

    if 'k_min' in clus_cfg and 'k_max' in clus_cfg:
        k_min = int(clus_cfg['k_min'])
        k_max = int(clus_cfg['k_max'])
        k_step = int(clus_cfg.get('k_step', 1))

        best_k = select_optimal_k(
            df_vec=df_vec,
            k_min=k_min,
            k_max=k_max,
            k_step=k_step,
            seed=seed,
            alpha_metric=alpha_metric,
        )
    else:
        best_k = int(clus_cfg.get('k', 6))
        print(
            f'No se detectó rango k_min/k_max en config; '
            f'se usará K fijo={best_k}'
        )

    # Entrenar modelo final con el mejor K encontrado
    print(f'\nEntrenando modelo final KMeans con K={best_k} ...')
    kmeans_final = KMeans(
        k=best_k,
        seed=seed,
        featuresCol='features',
        predictionCol='cluster',
    )
    kmeans_model = kmeans_final.fit(df_vec)

    df_clustered = kmeans_model.transform(df_vec)

    # Guardar dataset clusterizado
    (
        df_clustered
        .write
        .mode('overwrite')
        .parquet(clustered_path)
    )

    # Guardar modelo en S3
    kmeans_model.write().overwrite().save(model_dir)

    spark.stop()


if __name__ == '__main__':
    main()
