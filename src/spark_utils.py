
from pyspark.sql import SparkSession

def create_spark(app_name: str, adaptive_enabled: bool = True) -> SparkSession:
    builder = (
        SparkSession.builder
        .appName(app_name)
        .config('spark.serializer', 'org.apache.spark.serializer.KryoSerializer')
        .config('spark.sql.shuffle.partitions', '200')
        .config(
            'spark.jars.packages',
            'org.apache.hadoop:hadoop-aws:3.3.4,com.amazonaws:aws-java-sdk-bundle:1.12.767'
        )
        .config('spark.hadoop.fs.s3a.impl', 'org.apache.hadoop.fs.s3a.S3AFileSystem') # Tell Hadoop to use the S3A filesystem
    )

    if adaptive_enabled:
        builder = builder.config('spark.sql.adaptive.enabled', 'true')

    spark = builder.getOrCreate()
    return spark
