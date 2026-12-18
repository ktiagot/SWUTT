"""
Prepare SWU Classification Dataset

This script organizes images for EfficientNet classification training:
- Creates one folder per card class
- Splits data into train/val (80/20)
- Applies data augmentation (rotation, brightness, contrast)
- Generates classification-ready directory structure

Usage:
    python prepare_classification_dataset.py --source data/swu/images --output data/swu/classification
"""

import argparse
import json
import random
import shutil
from pathlib import Path
from PIL import Image, ImageEnhance
import numpy as np


def augment_image(image, augmentation_type):
    """Apply augmentation to an image."""
    if augmentation_type == 'rotate_left':
        return image.rotate(10, expand=True, fillcolor=(255, 255, 255))
    elif augmentation_type == 'rotate_right':
        return image.rotate(-10, expand=True, fillcolor=(255, 255, 255))
    elif augmentation_type == 'brightness_up':
        enhancer = ImageEnhance.Brightness(image)
        return enhancer.enhance(1.3)
    elif augmentation_type == 'brightness_down':
        enhancer = ImageEnhance.Brightness(image)
        return enhancer.enhance(0.7)
    elif augmentation_type == 'contrast_up':
        enhancer = ImageEnhance.Contrast(image)
        return enhancer.enhance(1.2)
    elif augmentation_type == 'contrast_down':
        enhancer = ImageEnhance.Contrast(image)
        return enhancer.enhance(0.8)
    elif augmentation_type == 'color_up':
        enhancer = ImageEnhance.Color(image)
        return enhancer.enhance(1.2)
    elif augmentation_type == 'color_down':
        enhancer = ImageEnhance.Color(image)
        return enhancer.enhance(0.8)
    elif augmentation_type == 'sharpness':
        enhancer = ImageEnhance.Sharpness(image)
        return enhancer.enhance(1.5)
    else:
        return image


def extract_card_id(filename):
    """Extract card ID from filename (assumes format: cardid_variant.jpg)."""
    stem = Path(filename).stem
    # Try to extract card ID (everything before first underscore or entire name)
    parts = stem.split('_')
    if len(parts) > 1:
        return parts[0]
    return stem


def prepare_classification_dataset(source_dir, output_dir, train_split=0.8, augment=True):
    """
    Prepare classification dataset from detection dataset.
    
    Args:
        source_dir: Directory containing train/ and val/ subdirectories with images
        output_dir: Output directory for classification dataset
        train_split: Fraction of data to use for training (default 0.8)
        augment: Whether to apply data augmentation (default True)
    """
    source_path = Path(source_dir)
    output_path = Path(output_dir)
    
    # Create output directories
    train_dir = output_path / 'train'
    val_dir = output_path / 'val'
    train_dir.mkdir(parents=True, exist_ok=True)
    val_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Preparing classification dataset from {source_dir}")
    print(f"Output directory: {output_dir}")
    print(f"Train/Val split: {train_split:.0%}/{1-train_split:.0%}")
    print(f"Augmentation: {'Enabled' if augment else 'Disabled'}")
    
    # Collect all images from both train and val directories
    all_images = []
    for subdir in ['train', 'val']:
        subdir_path = source_path / subdir
        if subdir_path.exists():
            images = list(subdir_path.glob('*.jpg')) + list(subdir_path.glob('*.png'))
            all_images.extend(images)
    
    if not all_images:
        print(f"ERROR: No images found in {source_dir}/train or {source_dir}/val")
        return
    
    print(f"Found {len(all_images)} total images")
    
    # Group images by card ID
    card_groups = {}
    for img_path in all_images:
        card_id = extract_card_id(img_path.name)
        if card_id not in card_groups:
            card_groups[card_id] = []
        card_groups[card_id].append(img_path)
    
    print(f"Found {len(card_groups)} unique cards")
    
    # Statistics
    stats = {
        'total_cards': len(card_groups),
        'train_cards': 0,
        'val_cards': 0,
        'train_images': 0,
        'val_images': 0,
        'augmented_images': 0
    }
    
    # Process each card
    for card_id, images in card_groups.items():
        # Randomly assign to train or val
        is_train = random.random() < train_split
        target_dir = train_dir if is_train else val_dir
        
        # Create class directory
        class_dir = target_dir / card_id
        class_dir.mkdir(exist_ok=True)
        
        if is_train:
            stats['train_cards'] += 1
        else:
            stats['val_cards'] += 1
        
        # Copy original images
        for img_path in images:
            # Copy original
            dest_path = class_dir / img_path.name
            shutil.copy2(img_path, dest_path)
            
            if is_train:
                stats['train_images'] += 1
            else:
                stats['val_images'] += 1
            
            # Apply augmentations (only for training set)
            if augment and is_train:
                try:
                    img = Image.open(img_path)
                    
                    # Apply various augmentations
                    augmentations = [
                        'rotate_left', 'rotate_right',
                        'brightness_up', 'brightness_down',
                        'contrast_up', 'contrast_down',
                        'color_up', 'color_down',
                        'sharpness'
                    ]
                    
                    for aug_type in augmentations:
                        aug_img = augment_image(img, aug_type)
                        aug_filename = f"{Path(img_path).stem}_{aug_type}.jpg"
                        aug_path = class_dir / aug_filename
                        aug_img.save(aug_path, 'JPEG', quality=95)
                        stats['augmented_images'] += 1
                    
                except Exception as e:
                    print(f"Warning: Failed to augment {img_path.name}: {e}")
    
    # Save statistics
    stats_file = output_path / 'dataset_stats.json'
    with open(stats_file, 'w') as f:
        json.dump(stats, indent=2, fp=f)
    
    # Print summary
    print("\n" + "="*60)
    print("Dataset Preparation Complete!")
    print("="*60)
    print(f"Total unique cards: {stats['total_cards']}")
    print(f"Training set: {stats['train_cards']} cards, {stats['train_images']} original images")
    print(f"Validation set: {stats['val_cards']} cards, {stats['val_images']} original images")
    if augment:
        print(f"Augmented images: {stats['augmented_images']}")
        print(f"Total training images (with augmentation): {stats['train_images'] + stats['augmented_images']}")
    print(f"\nDataset saved to: {output_dir}")
    print(f"Statistics saved to: {stats_file}")
    print("="*60)
    
    # Verify directory structure
    print("\nDirectory structure:")
    print(f"  {train_dir}/ ({len(list(train_dir.iterdir()))} classes)")
    print(f"  {val_dir}/ ({len(list(val_dir.iterdir()))} classes)")
    
    return stats


def main():
    parser = argparse.ArgumentParser(description='Prepare SWU classification dataset')
    parser.add_argument('--source', type=str, default='data/swu/images',
                        help='Source directory containing train/val subdirectories')
    parser.add_argument('--output', type=str, default='data/swu/classification',
                        help='Output directory for classification dataset')
    parser.add_argument('--train-split', type=float, default=0.8,
                        help='Fraction of data for training (default: 0.8)')
    parser.add_argument('--no-augment', action='store_true',
                        help='Disable data augmentation')
    parser.add_argument('--seed', type=int, default=42,
                        help='Random seed for reproducibility')
    
    args = parser.parse_args()
    
    # Set random seed
    random.seed(args.seed)
    np.random.seed(args.seed)
    
    # Prepare dataset
    prepare_classification_dataset(
        source_dir=args.source,
        output_dir=args.output,
        train_split=args.train_split,
        augment=not args.no_augment
    )


if __name__ == '__main__':
    main()
