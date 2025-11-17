import argparse
import json
import math

from pyspark.ml.clustering import KMeansModel
from pyspark.ml.evaluation import ClusteringEvaluator
from pyspark.ml.linalg import DenseVector
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType

from src.config import load_config
from src.spark_utils import create_spark


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True)
    return parser.parse_args()


def main():
    args = parse_args()
    cfg = load_config(args.config)

    spark = create_spark(
        app_name=cfg['spark']['app_name'] + '-eval',
        adaptive_enabled=cfg['spark']['adaptive_enabled'],
    )

    io_cfg = cfg['io']
    clustered_path = io_cfg['clustered_parquet']
    anomalies_path = io_cfg['anomalies_parquet']
    model_dir = io_cfg['kmeans_model_dir']

    # Leer dataset con features + cluster
    df = spark.read.parquet(clustered_path)

    # Rearmar vector de features si no está
    if 'features' not in df.columns:
        # Dependería de cómo lo guardaste en Job 2; asumimos que sí está.
        raise ValueError('Column features not found; revisa Job 2.')

    # Métrica Silhouette global
    evaluator = ClusteringEvaluator(
        featuresCol='features',
        predictionCol='cluster',
        metricName='silhouette',
        distanceMeasure='squaredEuclidean',
    )
    silhouette = evaluator.evaluate(df)
    print(f'Silhouette global: {silhouette:.4f}')

    # Cargar modelo para obtener centroides
 
    kmeans_model = KMeansModel.load(model_dir)
    centers = kmeans_model.clusterCenters()

    # UDF distancia euclidiana a centroide
    def dist_to_center(vec: DenseVector, cluster_idx: int) -> float:
        center = centers[cluster_idx]
        return float(math.sqrt(sum((vec[i] - center[i]) ** 2 for i in range(len(vec)))))

    dist_udf = F.udf(dist_to_center, DoubleType())

    df_with_dist = df.withColumn(
        'dist_to_center',
        dist_udf(F.col('features'), F.col('cluster')),
    )

    # Estadísticos por cluster para Z-score
    stats = (
        df_with_dist
        .groupBy('cluster')
        .agg(
            F.mean('dist_to_center').alias('mean_dist'),
            F.stddev('dist_to_center').alias('std_dist'),
        )
    )

    df_stats = df_with_dist.join(stats, on='cluster', how='left')

    df_stats = df_stats.withColumn(
        'z_dist',
        (F.col('dist_to_center') - F.col('mean_dist')) / F.col('std_dist'),
    )

    # Umbral de anomalía 
    z_threshold = 3.0
    df_anomalies = df_stats.filter(F.col('z_dist') >= z_threshold)

    (
        df_anomalies
        .write
        .mode('overwrite')
        .parquet(anomalies_path)
    )

    spark.stop()


if __name__ == '__main__':
    main()
