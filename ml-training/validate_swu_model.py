#!/usr/bin/env python3
"""
Star Wars Unlimited YOLOv5 Model Validation Script

This script validates the trained YOLOv5 model for SWU card detection.
It checks if the model meets the required performance metrics.

Requirements (from design.md):
- mAP@0.5 > 0.90 (90% accuracy)
- Precision > 0.85
- Recall > 0.85

Usage:
    python validate_swu_model.py [--weights models/swu/swu_yolov5.pt] [--img 640]

Arguments:
    --weights: Path to model weights (default: models/swu/swu_yolov5.pt)
    --img: Image size for validation (default: 640)
    --batch: Batch size (default: 32)
    --device: Device to use (default: cpu)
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

import val as yolo_val


def check_model_exists(weights_path):
    """Check if the model file exists."""
    if not weights_path.exists():
        print(f"\n❌ Model not found: {weights_path}")
        print("\n📖 Please train the model first:")
        print("   python train_swu_model.py")
        print("\nOr specify a different model path:")
        print("   python validate_swu_model.py --weights <path_to_model>\n")
        return False
    return True


def check_validation_data():
    """Check if validation data exists."""
    val_images = ROOT / 'data' / 'swu' / 'images' / 'val'
    val_labels = ROOT / 'data' / 'swu' / 'labels' / 'val'
    
    if not val_images.exists() or not list(val_images.glob('*')):
        print(f"\n❌ No validation images found in {val_images}")
        return False
    
    if not val_labels.exists() or not list(val_labels.glob('*.txt')):
        print(f"\n❌ No validation labels found in {val_labels}")
        return False
    
    img_count = len(list(val_images.glob('*')))
    lbl_count = len(list(val_labels.glob('*.txt')))
    
    print(f"\n✅ Validation data found:")
    print(f"   Images: {img_count}")
    print(f"   Labels: {lbl_count}\n")
    
    return True


def evaluate_metrics(results):
    """
    Evaluate if the model meets the required performance metrics.
    
    Args:
        results: Tuple of (P, R, mAP50, mAP50-95, val_loss(box, obj, cls))
    
    Returns:
        bool: True if all requirements are met
    """
    precision, recall, map50, map50_95 = results[:4]
    
    # Requirements from design.md
    REQUIRED_MAP50 = 0.90
    REQUIRED_PRECISION = 0.85
    REQUIRED_RECALL = 0.85
    
    print("\n" + "="*60)
    print("VALIDATION RESULTS")
    print("="*60)
    print(f"\n📊 Performance Metrics:")
    print(f"   Precision:    {precision:.4f} (Required: ≥ {REQUIRED_PRECISION})")
    print(f"   Recall:       {recall:.4f} (Required: ≥ {REQUIRED_RECALL})")
    print(f"   mAP@0.5:      {map50:.4f} (Required: ≥ {REQUIRED_MAP50})")
    print(f"   mAP@0.5-0.95: {map50_95:.4f} (Informational)")
    
    # Check requirements
    meets_map = map50 >= REQUIRED_MAP50
    meets_precision = precision >= REQUIRED_PRECISION
    meets_recall = recall >= REQUIRED_RECALL
    
    print(f"\n✓ Requirements Check:")
    print(f"   {'✅' if meets_map else '❌'} mAP@0.5 ≥ 0.90: {map50:.4f}")
    print(f"   {'✅' if meets_precision else '❌'} Precision ≥ 0.85: {precision:.4f}")
    print(f"   {'✅' if meets_recall else '❌'} Recall ≥ 0.85: {recall:.4f}")
    
    all_requirements_met = meets_map and meets_precision and meets_recall
    
    if all_requirements_met:
        print(f"\n🎉 SUCCESS! Model meets all performance requirements!")
        print(f"   The model is ready for deployment.")
    else:
        print(f"\n⚠️  WARNING: Model does not meet all requirements.")
        print(f"\n💡 Suggestions to improve performance:")
        
        if not meets_map:
            print(f"   • Train for more epochs (current mAP: {map50:.4f})")
            print(f"   • Collect more training data")
            print(f"   • Use a larger model (yolov5m or yolov5l)")
        
        if not meets_precision:
            print(f"   • Increase confidence threshold during inference")
            print(f"   • Improve annotation quality")
            print(f"   • Remove ambiguous training samples")
        
        if not meets_recall:
            print(f"   • Collect more diverse training data")
            print(f"   • Include more challenging examples")
            print(f"   • Reduce confidence threshold during inference")
    
    print("="*60 + "\n")
    
    return all_requirements_met


def main():
    parser = argparse.ArgumentParser(description='Validate YOLOv5 model for SWU card detection')
    parser.add_argument('--weights', type=str, default='models/swu/swu_yolov5.pt',
                       help='Path to model weights')
    parser.add_argument('--img', '--imgsz', type=int, default=640, dest='imgsz',
                       help='Image size for validation')
    parser.add_argument('--batch', '--batch-size', type=int, default=32, dest='batch_size',
                       help='Batch size for validation')
    parser.add_argument('--device', type=str, default='cpu',
                       help='Device to use (cpu, cuda, or GPU id)')
    parser.add_argument('--conf-thres', type=float, default=0.001,
                       help='Confidence threshold for validation')
    parser.add_argument('--iou-thres', type=float, default=0.6,
                       help='IoU threshold for NMS')
    parser.add_argument('--save-txt', action='store_true',
                       help='Save results to *.txt files')
    parser.add_argument('--save-conf', action='store_true',
                       help='Save confidences in --save-txt labels')
    parser.add_argument('--save-json', action='store_true',
                       help='Save results to JSON file')
    parser.add_argument('--project', type=str, default='runs/val',
                       help='Save results to project/name')
    parser.add_argument('--name', type=str, default='swu_validation',
                       help='Save results to project/name')
    
    args = parser.parse_args()
    
    weights_path = Path(args.weights)
    
    print("\n🔍 Star Wars Unlimited Model Validation")
    print("="*60)
    
    # Check if model exists
    if not check_model_exists(weights_path):
        sys.exit(1)
    
    # Check if validation data exists
    if not check_validation_data():
        print("\n❌ Validation aborted: No validation data found.")
        print("   Please prepare the dataset first (see DATASET_SETUP.md)\n")
        sys.exit(1)
    
    print(f"Configuration:")
    print(f"  Model: {weights_path}")
    print(f"  Image size: {args.imgsz}")
    print(f"  Batch size: {args.batch_size}")
    print(f"  Device: {args.device}")
    print(f"  Confidence threshold: {args.conf_thres}")
    print(f"  IoU threshold: {args.iou_thres}\n")
    
    # Prepare validation arguments
    val_args = argparse.Namespace(
        data=str(ROOT / 'data.yaml'),
        weights=str(weights_path),
        batch_size=args.batch_size,
        imgsz=args.imgsz,
        conf_thres=args.conf_thres,
        iou_thres=args.iou_thres,
        max_det=300,
        task='val',
        device=args.device,
        workers=8,
        single_cls=True,
        augment=False,
        verbose=False,
        save_txt=args.save_txt,
        save_hybrid=False,
        save_conf=args.save_conf,
        save_json=args.save_json,
        project=args.project,
        name=args.name,
        exist_ok=False,
        half=False,
        dnn=False,
    )
    
    try:
        print("🚀 Running validation...\n")
        
        # Run validation
        results = yolo_val.run(**vars(val_args))
        
        # Evaluate metrics
        success = evaluate_metrics(results[0])  # results is tuple of (metrics, maps, times)
        
        print(f"📁 Detailed results saved to: {args.project}/{args.name}/")
        
        # Exit with appropriate code
        sys.exit(0 if success else 1)
        
    except Exception as e:
        print(f"\n❌ Validation failed with error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
