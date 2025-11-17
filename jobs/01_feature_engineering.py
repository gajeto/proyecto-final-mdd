import argparse
import json

from pyspark.sql import functions as F

from src.config import load_config
from src.spark_utils import create_spark
from src.features.nutrition_transformer import NutritionTransformer


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', required=True, help='Ruta a config.yaml')
    return parser.parse_args()


def main():
    args = parse_args()
    cfg = load_config(args.config)

    spark = create_spark(
        app_name=cfg['spark']['app_name'] + '-fe',
        adaptive_enabled=cfg['spark']['adaptive_enabled'],
    )

    io_cfg = cfg['io']
    feat_cfg = cfg['features']

    raw_path = io_cfg['raw_parquet']
    cleaned_path = io_cfg['cleaned_parquet']
    transformer_params_dir = io_cfg['transformer_params_dir']

    nutr_cols = feat_cfg['numeric']

    # Leer dataset crudo desde S3
    df = spark.read.parquet(raw_path)

    # Marcar filas con algún NULL en nutr_cols
    df_flagged = df.withColumn(
        'isempty',
        F.when(
            F.greatest(*[F.col(c).isNull().cast('int') for c in nutr_cols]) == 1,
            F.lit(1),
        ).otherwise(F.lit(0)),
    )

    # Filtrar solo filas completas
    df_clean = df_flagged.filter(F.col('isempty') == 0).drop('isempty')

    # Ingeniería de características simple (puedes ajustar fórmulas)
    df_feat = (
        df_clean
        .withColumn('g_sum', sum(F.col(c) for c in nutr_cols))
        .withColumn(
            'other_carbs',
            F.col('carbohydrates_100g') - F.col('sugars_100g'),
        )
        .withColumn(
            'reconstructed_energy',
            4 * (F.col('proteins_100g') + F.col('carbohydrates_100g')) +
            9 * F.col('fat_100g'),
        )
    )

    # Eliminar inconsistencias obvias (ejemplo; ajusta thresholds)
    df_filtered = (
        df_feat
        .filter((F.col('energy_100g') >= 0) & (F.col('energy_100g') <= 1200))
        .filter((F.col('fat_100g') >= 0) & (F.col('fat_100g') <= 100))
        .filter((F.col('sugars_100g') >= 0) & (F.col('sugars_100g') <= 100))
        .filter((F.col('proteins_100g') >= 0) & (F.col('proteins_100g') <= 100))
        .filter((F.col('salt_100g') >= 0) & (F.col('salt_100g') <= 100))
        .filter((F.col('carbohydrates_100g') >= 0) & (F.col('carbohydrates_100g') <= 100))
        .filter(F.col('sugars_100g') <= F.col('carbohydrates_100g'))
    )

    df_filtered = df_filtered.repartition(cfg['spark']['repartitions'])

    # Ajustar NutritionTransformer y transformar
    nt = NutritionTransformer(feature_cols=nutr_cols, key_col='code')
    nt.fit(df_filtered)
    df_transformed = nt.transform(df_filtered)

    # Guardar dataframe depurado
    (
        df_transformed
        .write
        .mode('overwrite')
        .parquet(cleaned_path)
    )

    # Guardar parámetros del transformer en S3 como JSON
    params_json = json.dumps(nt.to_dict())
    (
        spark.createDataFrame([(params_json,)], ['params_json'])
        .coalesce(1)
        .write
        .mode('overwrite')
        .text(transformer_params_dir)
    )

    spark.stop()


if __name__ == '__main__':
    main()
