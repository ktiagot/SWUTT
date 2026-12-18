# ML Training

Scripts for training, annotating, and validating the Star Wars Unlimited (SWU) card detection and classification models. This directory is separate from the `ml-service/` inference API and is meant for local or notebook-based training workflows.

## Setup

### 1. Create a virtual environment

```bash
cd ml-training
python -m venv venv
```

Activate it:

- **Linux/macOS**: `source venv/bin/activate`
- **Windows**: `venv\Scripts\activate`

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

> For GPU-accelerated training, install the CUDA version of PyTorch instead of the CPU version. See https://pytorch.org/get-started/locally/ for instructions.

## Available Scripts

### Training

| Script | Description |
|--------|-------------|
| `train_swu_model.py` | Train the YOLOv5 detection model for card localization |
| `train_swu_classifier.py` | Train the EfficientNet classifier for card identification |
| `train.py` | Generic YOLOv5 training CLI (standard ultralytics interface) |

### Dataset Preparation

| Script | Description |
|--------|-------------|
| `annotate_dataset.py` | Annotate images with bounding boxes in YOLO format |
| `annotate_swu_cards.py` | SWU-specific annotation tool for card images |
| `auto-annotate.py` | Automatically generate annotations using a pre-trained model |
| `create_sample_dataset.py` | Create a small sample dataset for quick experiments |
| `prepare_classification_dataset.py` | Prepare and organize data for classifier training |
| `download_swu_images.py` | Download SWU card images from online sources |

### Validation & Testing

| Script | Description |
|--------|-------------|
| `validate_swu_model.py` | Validate the trained detection model (mAP, precision, recall) |
| `validate_swu_classifier.py` | Validate the trained classification model |
| `benchmarks.py` | Run inference speed and accuracy benchmarks |

### Detection & Classification CLI

| Script | Description |
|--------|-------------|
| `detect.py` | Run YOLOv5 detection on images or video |
| `classify.py` | Run classification on detected card crops |
| `detection-model.py` | Detection model utilities and helpers |
| `export.py` | Export trained models to different formats (ONNX, TorchScript, etc.) |

### Subdirectories

| Directory | Description |
|-----------|-------------|
| `classify/` | Classification training scripts (`train.py`, `val.py`, `predict.py`) and tutorial notebook |
| `data/` | Hyperparameters (`hyps/`), dataset configs, and download scripts |
| `image_training_and_download/` | Image augmentation, cleanup, and download utilities |

## Quick Start

```bash
# 1. Download card images
python download_swu_images.py

# 2. Annotate the dataset
python annotate_swu_cards.py

# 3. Train the detection model
python train_swu_model.py --epochs 100 --batch 16 --img 640

# 4. Validate the model
python validate_swu_model.py

# 5. Train the classifier
python train_swu_classifier.py
```

## Dataset Setup

### Directory Structure (YOLO format)

```
data/swu/
├── images/
│   ├── train/   # 80% das imagens
│   └── val/     # 20% das imagens
└── labels/
    ├── train/   # Anotações correspondentes
    └── val/
```

### Download de Imagens

```bash
python download_swu_images.py
```

O script baixa imagens de cartas SWU, cria versões com augmentation (rotação, brilho, contraste) e divide em train/val (80/20).

### Anotação

```bash
python annotate_dataset.py
```

Gera bounding boxes em formato YOLO (`.txt` por imagem): `<class_id> <x_center> <y_center> <width> <height>` (valores normalizados 0-1).

### Configuração data.yaml

```yaml
train: data/swu/images/train
val: data/swu/images/val
nc: 1
names: ['card']
```

## Training Details

### Parâmetros de Treinamento

```bash
python train_swu_model.py --epochs 100 --batch 16 --img 640 --device cpu --weights yolov5s.pt
```

| Parâmetro | Default | Descrição |
|-----------|---------|-----------|
| `--epochs` | 100 | Número de épocas |
| `--batch` | 16 | Batch size (reduzir se OOM) |
| `--img` | 640 | Tamanho da imagem |
| `--device` | cpu | `cpu` ou `cuda` |
| `--weights` | yolov5s.pt | Modelo base (s/m/l) |

### Tempo Estimado de Treinamento

- **CPU**: 4-8h para 100 épocas
- **GPU (CUDA)**: 30-60min para 100 épocas

### Métricas Alvo

| Métrica | Target |
|---------|--------|
| mAP@0.5 | > 0.90 |
| Precision | > 0.85 |
| Recall | > 0.85 |

### Resultados

Os pesos treinados ficam em: `runs/train/swu_training/weights/best.pt`

**Deploy**: copiar `best.pt` para `ml-service/models/`

## Classification Dataset

### Formato

```
data/swu/classification/
├── train/
│   ├── {card_id}/
│   │   ├── image1.jpg
│   │   ├── image1_rotate_left.jpg
│   │   └── ...
│   └── ...
└── val/
    └── ...
```

### Preparação

```bash
python prepare_classification_dataset.py --source data/swu/images --output data/swu/classification
```

### Augmentations Aplicadas (apenas no train)

- Rotação: ±10°
- Brilho: 0.7x a 1.3x
- Contraste: 0.8x a 1.2x
- Saturação: 0.8x a 1.2x
- Sharpness enhancement

## Relationship to ml-service

This directory contains **training-only** code. The production inference API lives in `ml-service/` at the project root. After training, copy the resulting model weights (`.pt` files) to `ml-service/models/` for deployment.
