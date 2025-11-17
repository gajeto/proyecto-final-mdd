from typing import List, Dict, Any
import json

import pandas as pd
from sklearn.preprocessing import PowerTransformer

from pyspark.sql import DataFrame
from pyspark.sql import functions as F


def yeo_johnson_expr(col: str, lam: float):
    x = F.col(col)

    # x >= 0
    if lam == 0:
        pos = F.log1p(F.when(x >= 0, x).otherwise(0.0))
    else:
        pos = (((x + F.lit(1.0)) ** F.lit(lam)) - F.lit(1.0)) / F.lit(lam)

    # x < 0
    if lam == 2:
        neg = -F.log1p(F.when(x < 0, -x).otherwise(0.0))
    else:
        neg = -((( -x + F.lit(1.0)) ** F.lit(2.0 - lam)) - F.lit(1.0)) / F.lit(2.0 - lam)

    return (
        F.when(x.isNull(), F.lit(None))
         .when(x >= 0, pos)
         .otherwise(neg)
    )


class NutritionTransformer:
    def __init__(
        self,
        feature_cols: List[str] = None,
        key_col: str = 'code',
        prefix_yj: str = 'yj_',
        prefix_yjz: str = 'yjz_',
    ):
        if feature_cols is None:
            feature_cols = [
                'energy_100g',
                'fat_100g',
                'sugars_100g',
                'proteins_100g',
                'salt_100g',
                'carbohydrates_100g',
            ]

        self.key_col = key_col
        self.feature_cols = feature_cols
        self.prefix_yj = prefix_yj
        self.prefix_yjz = prefix_yjz

        self.lambda_by_feature: Dict[str, float] = {}
        self.mean_by_feature: Dict[str, float] = {}
        self.scale_by_feature: Dict[str, float] = {}

        self._fitted = False

    def fit(self, df: DataFrame) -> 'NutritionTransformer':
        df_sub = (
            df.select([self.key_col] + self.feature_cols)
              .dropna(subset=self.feature_cols)
              .dropDuplicates([self.key_col])
        )

        pdf = df_sub.toPandas()
        X = pdf[self.feature_cols].values

        pt = PowerTransformer(method='yeo-johnson', standardize=True)
        pt.fit(X)

        self.lambda_by_feature = dict(zip(self.feature_cols, pt.lambdas_))
        self.mean_by_feature = dict(zip(self.feature_cols, pt.mean_))
        self.scale_by_feature = dict(zip(self.feature_cols, pt.scale_))
        self._fitted = True
        return self

    def transform(self, df: DataFrame) -> DataFrame:
        if not self._fitted:
            raise RuntimeError('NutritionTransformer must be fitted antes de transform().')

        out_df = df
        for col_name in self.feature_cols:
            lam = float(self.lambda_by_feature[col_name])
            mu = float(self.mean_by_feature[col_name])
            sig = float(self.scale_by_feature[col_name])

            yj_col = f'{self.prefix_yj}{col_name}'
            z_col = f'{self.prefix_yjz}{col_name}'

            out_df = out_df.withColumn(yj_col, yeo_johnson_expr(col_name, lam))
            out_df = out_df.withColumn(
                z_col,
                (F.col(yj_col) - F.lit(mu)) / F.lit(sig)
            )

        return out_df

    def to_dict(self) -> Dict[str, Any]:
        return {
            'key_col': self.key_col,
            'feature_cols': self.feature_cols,
            'prefix_yj': self.prefix_yj,
            'prefix_yjz': self.prefix_yjz,
            'lambda_by_feature': self.lambda_by_feature,
            'mean_by_feature': self.mean_by_feature,
            'scale_by_feature': self.scale_by_feature,
            '_fitted': self._fitted,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'NutritionTransformer':
        obj = cls(
            feature_cols=data['feature_cols'],
            key_col=data['key_col'],
            prefix_yj=data.get('prefix_yj', 'yj_'),
            prefix_yjz=data.get('prefix_yjz', 'yjz_'),
        )
        obj.lambda_by_feature = data['lambda_by_feature']
        obj.mean_by_feature = data['mean_by_feature']
        obj.scale_by_feature = data['scale_by_feature']
        obj._fitted = data.get('_fitted', True)
        return obj
