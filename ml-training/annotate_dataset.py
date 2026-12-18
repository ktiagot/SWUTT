"""
Batch annotation script for the complete SWU dataset.
Annotates both training and validation images.
"""

import subprocess
from pathlib import Path
import sys


def run_annotation(image_dir: Path, label_dir: Path, method: str = 'simple'):
    """Run annotation for a directory."""
    print(f"\nAnnotating: {image_dir}")
    print(f"Output to: {label_dir}")
    print("-" * 60)
    
    cmd = [
        sys.executable,
        'annotate_swu_cards.py',
        '--image-dir', str(image_dir),
        '--label-dir', str(label_dir),
        '--method', method
    ]
    
    result = subprocess.run(cmd, cwd=Path(__file__).parent)
    
    if result.returncode != 0:
        print(f"Warning: Annotation failed for {image_dir}")
        return False
    
    return True


def main():
    """Annotate the complete SWU dataset."""
    print("=" * 60)
    print("SWU Dataset Batch Annotation")
    print("=" * 60)
    
    # Define paths
    base_dir = Path(__file__).parent / 'data' / 'swu'
    
    train_images = base_dir / 'images' / 'train'
    train_labels = base_dir / 'labels' / 'train'
    
    val_images = base_dir / 'images' / 'val'
    val_labels = base_dir / 'labels' / 'val'
    
    # Check if image directories exist
    if not train_images.exists():
        print(f"Error: Training images directory not found: {train_images}")
        print("Please run download_swu_images.py first")
        return
    
    if not val_images.exists():
        print(f"Error: Validation images directory not found: {val_images}")
        print("Please run download_swu_images.py first")
        return
    
    # Create label directories
    train_labels.mkdir(parents=True, exist_ok=True)
    val_labels.mkdir(parents=True, exist_ok=True)
    
    # Annotate training set
    print("\n" + "=" * 60)
    print("STEP 1: Annotating Training Set")
    print("=" * 60)
    success_train = run_annotation(train_images, train_labels, method='simple')
    
    # Annotate validation set
    print("\n" + "=" * 60)
    print("STEP 2: Annotating Validation Set")
    print("=" * 60)
    success_val = run_annotation(val_images, val_labels, method='simple')
    
    # Summary
    print("\n" + "=" * 60)
    print("Annotation Summary")
    print("=" * 60)
    
    if success_train:
        print(f"✓ Training set annotated: {train_labels}")
    else:
        print(f"✗ Training set annotation failed")
    
    if success_val:
        print(f"✓ Validation set annotated: {val_labels}")
    else:
        print(f"✗ Validation set annotation failed")
    
    if success_train and success_val:
        print("\n✓ Dataset annotation complete!")
        print("\nNext steps:")
        print("1. Review annotations: Check a few .txt files")
        print("2. Verify data.yaml configuration")
        print("3. Train YOLOv5 model: python train.py --data data.yaml")
    else:
        print("\n✗ Some annotations failed. Please check errors above.")


if __name__ == "__main__":
    main()
