"""
Validate SWU EfficientNet Classifier

This script validates the trained classifier and measures performance metrics.

Usage:
    python validate_swu_classifier.py --model models/swu/swu_efficientnet_best.pt --data data/swu/classification
"""

import argparse
import json
import time
from pathlib import Path
import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from torchvision import datasets, transforms, models
from tqdm import tqdm
import numpy as np


def get_transforms(img_size=224):
    """Get validation transforms."""
    return transforms.Compose([
        transforms.Resize((img_size, img_size)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])


def load_model(model_path, num_classes, device):
    """Load trained model."""
    # Create model architecture
    model = models.efficientnet_b0(weights=None)
    num_ftrs = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(num_ftrs, num_classes)
    
    # Load weights
    checkpoint = torch.load(model_path, map_location=device)
    model.load_state_dict(checkpoint['model_state_dict'])
    model = model.to(device)
    model.eval()
    
    return model, checkpoint


def validate_classifier(args):
    """Validate the classifier."""
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")
    
    model_path = Path(args.model)
    data_dir = Path(args.data)
    val_dir = data_dir / 'val'
    
    if not model_path.exists():
        raise ValueError(f"Model not found: {model_path}")
    
    if not val_dir.exists():
        raise ValueError(f"Validation data not found: {val_dir}")
    
    # Load class mapping
    class_mapping_file = model_path.parent / 'class_mapping.json'
    if class_mapping_file.exists():
        with open(class_mapping_file, 'r') as f:
            class_mapping = json.load(f)
            num_classes = class_mapping['num_classes']
            idx_to_class = {int(k): v for k, v in class_mapping['idx_to_class'].items()}
    else:
        # Infer from checkpoint
        checkpoint = torch.load(model_path, map_location='cpu')
        num_classes = checkpoint.get('num_classes', None)
        if num_classes is None:
            raise ValueError("Cannot determine number of classes. Ensure class_mapping.json exists.")
        idx_to_class = None
    
    print(f"Number of classes: {num_classes}")
    
    # Load model
    print("Loading model...")
    model, checkpoint = load_model(model_path, num_classes, device)
    print(f"Model loaded from epoch {checkpoint.get('epoch', 'unknown')}")
    print(f"Training validation accuracy: {checkpoint.get('val_acc', 'unknown'):.4f}")
    
    # Load validation dataset
    print("Loading validation dataset...")
    val_dataset = datasets.ImageFolder(val_dir, transform=get_transforms(args.img_size))
    val_loader = DataLoader(
        val_dataset,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=args.workers,
        pin_memory=True if device.type == 'cuda' else False
    )
    
    print(f"Validation samples: {len(val_dataset)}")
    
    # Validate
    print("\nRunning validation...")
    print("="*60)
    
    correct = 0
    total = 0
    inference_times = []
    
    # Per-class accuracy
    class_correct = [0] * num_classes
    class_total = [0] * num_classes
    
    with torch.no_grad():
        pbar = tqdm(val_loader, desc='Validating')
        for inputs, labels in pbar:
            inputs, labels = inputs.to(device), labels.to(device)
            
            # Measure inference time
            start_time = time.time()
            outputs = model(inputs)
            inference_time = (time.time() - start_time) * 1000  # ms
            inference_times.append(inference_time / inputs.size(0))  # per image
            
            # Predictions
            _, predicted = torch.max(outputs, 1)
            total += labels.size(0)
            correct += (predicted == labels).sum().item()
            
            # Per-class accuracy
            for i in range(len(labels)):
                label = labels[i].item()
                class_total[label] += 1
                if predicted[i] == label:
                    class_correct[label] += 1
            
            # Update progress bar
            pbar.set_postfix({'acc': f'{100 * correct / total:.2f}%'})
    
    # Calculate metrics
    overall_acc = correct / total
    avg_inference_time = np.mean(inference_times)
    
    # Results
    print("\n" + "="*60)
    print("Validation Results")
    print("="*60)
    print(f"Overall Accuracy: {overall_acc:.4f} ({overall_acc * 100:.2f}%)")
    print(f"Correct: {correct}/{total}")
    print(f"Average Inference Time: {avg_inference_time:.2f} ms per image")
    print(f"Throughput: {1000 / avg_inference_time:.2f} images/second")
    
    # Check requirements
    print("\n" + "="*60)
    print("Requirements Check")
    print("="*60)
    print(f"✓ Accuracy > 0.85: {'PASS' if overall_acc > 0.85 else 'FAIL'} ({overall_acc:.4f})")
    print(f"✓ Inference < 100ms: {'PASS' if avg_inference_time < 100 else 'FAIL'} ({avg_inference_time:.2f} ms)")
    
    # Per-class accuracy
    if idx_to_class and args.verbose:
        print("\n" + "="*60)
        print("Per-Class Accuracy")
        print("="*60)
        for i in range(num_classes):
            if class_total[i] > 0:
                class_acc = class_correct[i] / class_total[i]
                class_name = idx_to_class.get(i, f"Class {i}")
                print(f"{class_name}: {class_acc:.4f} ({class_correct[i]}/{class_total[i]})")
    
    # Save results
    results = {
        'model_path': str(model_path),
        'overall_accuracy': overall_acc,
        'correct': correct,
        'total': total,
        'avg_inference_time_ms': avg_inference_time,
        'throughput_images_per_sec': 1000 / avg_inference_time,
        'requirements': {
            'accuracy_gt_0.85': overall_acc > 0.85,
            'inference_lt_100ms': avg_inference_time < 100
        }
    }
    
    if args.output:
        output_file = Path(args.output)
        with open(output_file, 'w') as f:
            json.dump(results, f, indent=2)
        print(f"\nResults saved to: {output_file}")
    
    print("="*60)
    
    return results


def main():
    parser = argparse.ArgumentParser(description='Validate SWU EfficientNet Classifier')
    parser.add_argument('--model', type=str, default='models/swu/swu_efficientnet_best.pt',
                        help='Path to trained model')
    parser.add_argument('--data', type=str, default='data/swu/classification',
                        help='Path to classification dataset')
    parser.add_argument('--batch-size', type=int, default=32,
                        help='Batch size')
    parser.add_argument('--img-size', type=int, default=224,
                        help='Input image size')
    parser.add_argument('--workers', type=int, default=4,
                        help='Number of data loading workers')
    parser.add_argument('--output', type=str, default='models/swu/validation_results.json',
                        help='Output file for results')
    parser.add_argument('--verbose', action='store_true',
                        help='Print per-class accuracy')
    
    args = parser.parse_args()
    
    print("="*60)
    print("SWU EfficientNet Classifier Validation")
    print("="*60)
    print(f"Model: {args.model}")
    print(f"Data: {args.data}")
    print(f"Batch size: {args.batch_size}")
    print("="*60)
    
    validate_classifier(args)


if __name__ == '__main__':
    main()
