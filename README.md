# Proyecto Final MDD – Clustering K-Means sobre Open Food Facts 

## Resumen del Proyecto

Este proyecto implementa un pipeline distribuido y escalable para el procesamiento, transformación, clustering y evaluación del dataset **Open Food Facts (OFF)** utilizando **PySpark** sobre **AWS EMR**, siguiendo una metodología de tres etapas definida en el informe del proyecto. La infraestructura y la ejecución están completamente orquestadas con **Terraform** y **EMR Steps**.

Todo el procesamiento se apoya en la ruta principal donde se alojan los artefactos del proyecto:

```
s3://artifacts-off/
```

---

## Estructura del repositorio

```
proyecto-final-mdd/
├── emr-cluster/                # Terraform: cluster EMR + steps automáticos
│   ├── emr/                    # Aprovisionar cluster con steps de EMR para orquestación
│   ├── studio/                 # Gestionar conexión del cluster con EMR Studio
│   ├── main.tf
│   └── variables.tf                # 
│
├── src/
│   ├── config.py               # Loader de config.yaml
│   ├── spark_utils.py          # Sesión Spark estándar
│   └── features/
│       └── nutrition_transformer.py # Transformaciones de preprocesamiento
│
├── jobs/
│   ├── 01_feature_engineering.py
│   ├── 02_clustering.py        # Con selección automática de K
│   └── 03_evaluation.py
│
├── config.yaml                 # Configuración global
├── requirements.txt            # Paquetes necesarios
├── .gitignore
└── README.md
```

---

## Dataset

El dataset crudo obtenido desde HuggingFace se carga desde:

```
s3://artifacts-off/data/off_dataset_raw_hf.parquet
```

---

## Flujo completo del pipeline

El pipeline se divide en tres etapas principales, cada una ejecutada como un **EMR Step**.

### 1️Etapa 1 — Feature Engineering

Objetivo: limpiar, validar y transformar las variables nutricionales.

**Tareas realizadas:**

* Lectura del dataset crudo desde S3
* Depuración y filtrado de valores faltantes críticos
* Reglas nutricionales y eliminación de valores imposibles
* Feature Engineering:

  * `g_sum`
  * `other_carbs`
  * `reconstructed_energy`
* Transformación **Yeo–Johnson** por feature
* Estandarización (Z-score)
* Guardado de parámetros YJ en S3

**Salidas:**

```
/data/off_dataset_cleaned.parquet
/features/nutrition_transformer/
```

---

### Etapa 2 — Clustering 

Esta etapa se compone de dos fases:

#### A. Selección automática del K óptimo 

Se evalúa un rango especificado en `config.yaml`:

```
k_min: 4
k_max: 25
k_step: 1
```

Para cada K se calcula:

* **Inercia** (Elbow)
* **Silhouette Score**
* Normalización de ambas métricas
* Score combinado:

```
score(k) = alpha_metric * silhouette_norm + (1 - alpha_metric) * wssse_norm
```

El K con el mayor score combinado se selecciona como óptimo.
**NOTA**: Si se desea ejecutar con el mismo K de la presentación (K=20)se debe definir el parametro en el config.yaml. Se aclara que los resultados pueden variar respecto a lo presentado, pero se deja la opción para que el entrenamiento sea lo más objetivo posible.

#### B. Entrenamiento del modelo final

Una vez determinado el K óptimo:

* Se entrena el KMeans definitivo
* Se asigna el cluster a cada producto
* Se guarda el modelo en S3

**Salidas:**

```
/data/off_dataset_clustered.parquet
/nmodel/kmeans_model/
```

---

### Etapa 3 — Evaluación y detección de anomalías

**Tareas:**

* Cálculo de métricas de calidad del clustering

  * Silhouette global
* Cálculo de distancia euclidiana al centroide
* Cálculo de Z-score intra-cluster
* Detección de anomalías:

```
z_dist >= 3
```

**Salidas:**

```
/data/off_dataset_anomalies.parquet
```

---

## AWS EMR con Terraform

Terraform crea:

* Cluster EMR configurado para PySpark
* Roles IAM y permisos S3
* Bootstrap para desplegar el código en el nodo maestro
* **EMR Steps automáticos**:

  1. Feature Engineering
  2. Clustering (Selección de K + entrenamiento)
  3. Evaluación + anomalías

---

## Archivo de configuración (config.yaml)

El proyecto se controla 100% vía YAML, incluyendo parámetros globales, rutas S3 y configuración de selección de K:

```
clustering:
  k_min: 4
  k_max: 25
  k_step: 1
  seed: 42
  alpha_metric: 0.5
```

Si se define un valor fijo:

```
k: 20
```

Este sobrescribe el rango anterior.

---

## Despliegue del proyecto

### 1. Empaquetar y copiar el código
Lo primero es comprimir los scripts y llevarlos a S3 para que puedan ser homologados en el sistema de archivos de la instancia del nodo maestro. Ubicarse en la raíz del repo e ingresar los siguientes comandos:

```
zip -r app.zip jobs src config.yaml requirements.txt
aws s3 cp app.zip s3://artifacts-off/code/proyecto-final-mdd/app.zip
```

### 2. Crear la infraestructura

Ubicarse en la raiz del folser */emr-cluster* y aplicar los siguientes comandos:

```bash
terraform init
terraform plan
terraform apply
```

Al finalizar la configuración se muestran algunos datos de la instancia creada. Se debe copiar la salida de **emr_master_node_instance_id** para acceder al nodo maestro mediante SSM.

![⚠️ IMPORTANTE](https://img.shields.io/badge/%E2%9A%A0%EF%B8%8F-WARNING-red?style=for-the-badge) 

---

## Artefactos generados por etapa

| Etapa               | Artefacto                               | Ubicación                             |
| ------------------- | --------------------------------------- | ------------------------------------- |
| Feature Engineering | Dataset limpio + features transformadas | `/data/off_dataset_cleaned.parquet`   |
| Feature Engineering | Parámetros Yeo Jhonson                  | `/features/nutrition_transformer/`    |
| Clustering          | Dataset clusterizado                    | `/data/off_dataset_clustered.parquet` |
| Clustering          | Modelo KMeans                           | `/nmodel/kmeans_model/`               |
| Evaluación          | Anomalías detectadas                    | `/data/off_dataset_anomalies.parquet` |

---

## Resultados del clustering

| Métrica | Valor | Interpretación |
|--------|--------|----------------|
| **Silhouette Score** | **0.52** | Indica que, en promedio, los productos están razonablemente bien agrupados y separados entre sí. Refleja una estructura interna coherente. |
| **Davies–Bouldin Index** | **0.61** | Al ser menor que 1, muestra buena compactación dentro de los clusters y adecuada separación entre ellos. |
| **Calinski–Harabasz Score** | **349.3** | La varianza entre clusters es mucho mayor que la varianza interna, confirmando una segmentación clara del espacio nutricional. |
| **Observaciones adicionales** | — | Algunos clusters con silhouette bajo (como se evidencia en el gráfico en rojo) representan categorías ambiguas o difíciles de separar, lo que podría justificar una revisión adicional. |


![scores](results/scores.png)

---

## Conclusiones

Este proyecto implementa un pipeline completo, distribuido y escalable para el análisis nutricional de productos mediante clustering. Combina:

* Transformación estadística avanzada
* Algoritmos de clustering optimizados
* Selección automática de hiperparámetros
* Análisis de anomalías
* Infraestructura como código

La implementación demuestra que, pese a la complejidad y el ruido del dataset de Open Food Facts, es posible obtener agrupaciones nutricionales coherentes mediante un pipeline sólido de *
preprocesamiento y clustering. El análisis exploratorio inicial evidenció fuertes asimetrías y valores inconsistentes que hacían inapropiado aplicar KMeans directamente. Por ello, la combinación de limpieza profunda, ingeniería de características, corrección de sesgos mediante Yeo–Johnson y estandarización completa permitió transformar el espacio nutricional en uno más estable y adecuado para modelos basados en distancias.

La elección de **K = 20**, guiada por métricas como **Elbow** y **Silhouette**, generó clusters interpretables que capturan patrones reales entre categorías de alimentos. Las métricas de desempeño indican una estructura global fuerte, aunque algunos grupos ambiguos, especialmente el *clúster 6*, requirieron revisión adicional para garantizar su idoneidad. El análisis de densidad mediante **IQR** confirmó qué clústeres son más homogéneos, mientras que la detección de anomalías con **Z-score intra-clúster** permitió revelar grupos problemáticos e identificar productos incoherentes o mal registrados.

