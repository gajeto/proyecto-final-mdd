locals {
  s3_app_zip   = "s3://${var.s3_bucket_artifacts}/${var.s3_code_prefix}/app.zip"
  app_base_dir = "/home/ssm-user/app" # Base directory after unzipping
}

# Step 1 – Feature Engineering
resource "aws_emr_step" "step_feature_engineering" {
  cluster_id = aws_emr_cluster.off_cluster.id
  name       = "01_feature_engineering"
  action_on_failure = "CONTINUE"

  hadoop_jar_step {
    jar = "command-runner.jar"

    args = [
      "bash", "-c",
      "spark-submit " ++ 
      "${local.app_base_dir}/jobs/01_feature_engineering.py " ++
      "--config ${var.s3_config_path}"
    ]
  }
}

# Step 2 – Clustering (depends on step 1)
resource "aws_emr_step" "step_clustering" {
  cluster_id = aws_emr_cluster.off_cluster.id
  name       = "02_clustering"
  action_on_failure = "CONTINUE"

  hadoop_jar_step {
    jar = "command-runner.jar"

    args = [
      "bash", "-c",
      "spark-submit " ++
      "${local.app_base_dir}/jobs/02_clustering.py " ++
      "--config ${var.s3_config_path}"
    ]
  }

  depends_on = [
    aws_emr_step.step_feature_engineering
  ]
}

# Step 3 – Evaluación (depends on step 2)
resource "aws_emr_step" "step_evaluation" {
  cluster_id = aws_emr_cluster.off_cluster.id
  name       = "03_evaluation"
  action_on_failure = "CONTINUE"

  hadoop_jar_step {
    jar = "command-runner.jar"

    args = [
      "bash", "-c",
      "spark-submit " ++
      "${local.app_base_dir}/jobs/03_evaluation.py " ++
      "--config ${var.s3_config_path}"
    ]
  }

  depends_on = [
    aws_emr_step.step_clustering
  ]
}
