#!/usr/bin/env python3
"""
Star Wars Unlimited YOLOv5 Training Script

This script trains a YOLOv5 model to detect SWU cards in images.
It uses the dataset prepared in data/swu/ directory.

Prerequisites:
- Dataset must be prepared (see DATASET_SETUP.md)
- Images in data/swu/images/train/ and data/swu/images/val/
- Annotations in data/swu/labels/train/ and data/swu/labels/val/
- data.yaml configured correctly

Usage:
    python train_swu_model.py [--epochs 100] [--batch 16] [--img 640] [--device cpu]

Arguments:
    --epochs: Number of training epochs (default: 100)
    --batch: Batch size (default: 16, adjust based on available memory)
    --img: Image size (default: 640)
    --device: Device to use (default: cpu, use 'cuda' or '0' for GPU)
    --weights: Initial weights (default: yolov5s.pt - will download if not present)
    --name: Experiment name (default: swu_training)
"""

import argparse
import os
import sys
from pathlib import Path

# Add YOLOv5 root to path
FILE = Path(__file__).resolve()
ROOT = FILE.parents[0]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import train as yolo_train


def check_dataset():
    """Check if the dataset is properly set up."""
    data_yaml = ROOT / 'data.yaml'
    train_images = ROOT / 'data' / 'swu' / 'images' / 'train'
    val_images = ROOT / 'data' / 'swu' / 'images' / 'val'
    train_labels = ROOT / 'data' / 'swu' / 'labels' / 'train'
    val_labels = ROOT / 'data' / 'swu' / 'labels' / 'val'
    
    issues = []
    
    if not data_yaml.exists():
        issues.append(f"❌ data.yaml not found at {data_yaml}")
    
    if not train_images.exists() or not list(train_images.glob('*')):
        issues.append(f"❌ No training images found in {train_images}")
    
    if not val_images.exists() or not list(val_images.glob('*')):
        issues.append(f"❌ No validation images found in {val_images}")
    
    if not train_labels.exists() or not list(train_labels.glob('*.txt')):
        issues.append(f"❌ No training labels found in {train_labels}")
    
    if not val_labels.exists() or not list(val_labels.glob('*.txt')):
        issues.append(f"❌ No validation labels found in {val_labels}")
    
    if issues:
        print("\n⚠️  Dataset Issues Detected:\n")
        for issue in issues:
            print(f"  {issue}")
        print("\n📖 Please prepare the dataset first:")
        print("  1. Run download_swu_images.py to collect card images")
        print("  2. Run annotate_swu_cards.py to create annotations")
        print("  3. Ensure images are split into train/val directories")
        print("  4. See DATASET_SETUP.md for detailed instructions\n")
        return False
    
    # Count images and labels
    train_img_count = len(list(train_images.glob('*')))
    val_img_count = len(list(val_images.glob('*')))
    train_lbl_count = len(list(train_labels.glob('*.txt')))
    val_lbl_count = len(list(val_labels.glob('*.txt')))
    
    print("\n✅ Dataset Check Passed!")
    print(f"  Training images: {train_img_count}")
    print(f"  Training labels: {train_lbl_count}")
    print(f"  Validation images: {val_img_count}")
    print(f"  Validation labels: {val_lbl_count}\n")
    
    return True


def main():
    parser = argparse.ArgumentParser(description='Train YOLOv5 model for SWU card detection')
    parser.add_argument('--epochs', type=int, default=100, help='Number of training epochs')
    parser.add_argument('--batch', '--batch-size', type=int, default=16, dest='batch_size', 
                       help='Batch size (adjust based on available memory)')
    parser.add_argument('--img', '--imgsz', type=int, default=640, dest='imgsz',
                       help='Image size for training')
    parser.add_argument('--device', type=str, default='cpu', 
                       help='Device to use (cpu, cuda, or GPU id like 0)')
    parser.add_argument('--weights', type=str, default='yolov5s.pt',
                       help='Initial weights path (yolov5s.pt, yolov5m.pt, etc.)')
    parser.add_argument('--name', type=str, default='swu_training',
                       help='Experiment name for saving results')
    parser.add_argument('--skip-check', action='store_true',
                       help='Skip dataset validation check')
    
    args = parser.parse_args()
    
    # Check dataset before training
    if not args.skip_check:
        if not check_dataset():
            print("❌ Training aborted due to dataset issues.")
            print("   Use --skip-check to bypass this validation (not recommended)\n")
            sys.exit(1)
    
    print("🚀 Starting YOLOv5 Training for Star Wars Unlimited Card Detection\n")
    print(f"Configuration:")
    print(f"  Epochs: {args.epochs}")
    print(f"  Batch size: {args.batch_size}")
    print(f"  Image size: {args.imgsz}")
    print(f"  Device: {args.device}")
    print(f"  Initial weights: {args.weights}")
    print(f"  Experiment name: {args.name}")
    print(f"  Output directory: runs/train/{args.name}\n")
    
    # Prepare training arguments
    train_args = argparse.Namespace(
        weights=args.weights,
        cfg='',  # Use default config from weights
        data=str(ROOT / 'data.yaml'),
        hyp=str(ROOT / 'data' / 'hyps' / 'hyp.scratch-low.yaml'),
        epochs=args.epochs,
        batch_size=args.batch_size,
        imgsz=args.imgsz,
        rect=False,
        resume=False,
        nosave=False,
        noval=False,
        noautoanchor=False,
        noplots=False,
        evolve=None,
        evolve_population=str(ROOT / 'data' / 'hyps'),
        resume_evolve=None,
        bucket='',
        cache=None,
        image_weights=False,
        device=args.device,
        multi_scale=False,
        single_cls=True,  # Single class: "card"
        optimizer='SGD',
        sync_bn=False,
        workers=8,
        project=str(ROOT / 'runs' / 'train'),
        name=args.name,
        exist_ok=False,
        quad=False,
        cos_lr=False,
        label_smoothing=0.0,
        patience=100,
        freeze=[0],
        save_period=-1,
        seed=0,
        local_rank=-1,
        entity=None,
        upload_dataset=False,
        bbox_interval=-1,
        artifact_alias='latest',
        ndjson_console=False,
        ndjson_file=False,
    )
    
    try:
        # Run training
        yolo_train.main(train_args)
        
        print("\n✅ Training completed successfully!")
        print(f"\n📊 Results saved to: runs/train/{args.name}")
        print(f"📈 View training metrics: runs/train/{args.name}/results.png")
        print(f"🎯 Best model saved to: runs/train/{args.name}/weights/best.pt")
        print(f"💾 Last model saved to: runs/train/{args.name}/weights/last.pt")
        print(f"\n🔍 To validate the model, run:")
        print(f"   python val.py --data data.yaml --weights runs/train/{args.name}/weights/best.pt")
        print(f"\n📦 To use the model for detection:")
        print(f"   python detect.py --weights runs/train/{args.name}/weights/best.pt --source <image_path>")
        
        # Copy best model to models/swu/ directory
        best_model = ROOT / 'runs' / 'train' / args.name / 'weights' / 'best.pt'
        target_model = ROOT / 'models' / 'swu' / 'swu_yolov5.pt'
        
        if best_model.exists():
            import shutil
            target_model.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(best_model, target_model)
            print(f"\n✅ Best model copied to: {target_model}")
            print(f"   This is the model that will be used for card detection.\n")
        
    except Exception as e:
        print(f"\n❌ Training failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
