"""
Create Sample SWU Dataset for Testing

This script creates a minimal sample dataset for testing the classification pipeline.
It generates synthetic card images with different patterns to simulate real cards.

Usage:
    python create_sample_dataset.py --num-cards 10 --images-per-card 5
"""

import argparse
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import random


def create_sample_card_image(card_id, variant, width=400, height=560):
    """
    Create a synthetic card image for testing.
    
    Args:
        card_id: Unique card identifier
        variant: Variant number
        width: Image width in pixels
        height: Image height in pixels
    
    Returns:
        PIL Image object
    """
    # Create base image with random background color
    colors = [
        (30, 30, 60),    # Dark blue (Vigilance)
        (60, 30, 30),    # Dark red (Aggression)
        (30, 60, 30),    # Dark green (Cunning)
        (60, 60, 30),    # Dark yellow (Command)
        (60, 30, 60),    # Dark purple (Villainy)
        (30, 60, 60),    # Dark cyan (Heroism)
    ]
    
    # Use card_id hash to consistently pick a color
    color_idx = hash(card_id) % len(colors)
    bg_color = colors[color_idx]
    
    # Add some variation based on variant
    bg_color = tuple(min(255, c + variant * 5) for c in bg_color)
    
    img = Image.new('RGB', (width, height), bg_color)
    draw = ImageDraw.Draw(img)
    
    # Draw card border
    border_color = tuple(min(255, c + 50) for c in bg_color)
    draw.rectangle([10, 10, width-10, height-10], outline=border_color, width=5)
    
    # Draw card name area
    draw.rectangle([20, 20, width-20, 80], fill=(255, 255, 255))
    
    # Draw card text (card ID)
    try:
        # Try to use a default font
        font = ImageFont.truetype("arial.ttf", 24)
    except:
        # Fallback to default font
        font = ImageFont.load_default()
    
    text = f"Card {card_id}"
    # Get text bounding box
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    text_height = bbox[3] - bbox[1]
    text_x = (width - text_width) // 2
    text_y = 35
    draw.text((text_x, text_y), text, fill=(0, 0, 0), font=font)
    
    # Draw variant number
    variant_text = f"v{variant}"
    bbox = draw.textbbox((0, 0), variant_text, font=font)
    variant_width = bbox[2] - bbox[0]
    draw.text((width - variant_width - 30, height - 40), variant_text, fill=(255, 255, 255), font=font)
    
    # Draw some random patterns to make cards distinguishable
    random.seed(hash(card_id) + variant)
    for _ in range(5):
        x1 = random.randint(50, width - 50)
        y1 = random.randint(100, height - 100)
        x2 = x1 + random.randint(20, 80)
        y2 = y1 + random.randint(20, 80)
        shape_color = tuple(random.randint(100, 255) for _ in range(3))
        
        shape_type = random.choice(['rectangle', 'ellipse'])
        if shape_type == 'rectangle':
            draw.rectangle([x1, y1, x2, y2], fill=shape_color)
        else:
            draw.ellipse([x1, y1, x2, y2], fill=shape_color)
    
    return img


def create_sample_dataset(output_dir, num_cards=10, images_per_card=5):
    """
    Create a sample dataset for testing.
    
    Args:
        output_dir: Output directory for the dataset
        num_cards: Number of unique cards to generate
        images_per_card: Number of image variants per card
    """
    output_path = Path(output_dir)
    train_dir = output_path / 'train'
    val_dir = output_path / 'val'
    
    train_dir.mkdir(parents=True, exist_ok=True)
    val_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"Creating sample dataset with {num_cards} cards, {images_per_card} images each")
    print(f"Output directory: {output_dir}")
    
    metadata = {
        'cards': [],
        'total_cards': num_cards,
        'images_per_card': images_per_card,
        'total_images': num_cards * images_per_card
    }
    
    for card_num in range(1, num_cards + 1):
        card_id = f"SWU{card_num:03d}"
        
        card_info = {
            'id': card_id,
            'name': f"Sample Card {card_num}",
            'images': []
        }
        
        for variant in range(1, images_per_card + 1):
            # Create image
            img = create_sample_card_image(card_id, variant)
            
            # Determine if train or val (80/20 split)
            is_train = variant <= int(images_per_card * 0.8)
            target_dir = train_dir if is_train else val_dir
            
            # Save image
            filename = f"{card_id}_v{variant}.jpg"
            img_path = target_dir / filename
            img.save(img_path, 'JPEG', quality=95)
            
            card_info['images'].append({
                'filename': filename,
                'split': 'train' if is_train else 'val'
            })
        
        metadata['cards'].append(card_info)
        print(f"Created card {card_id} with {images_per_card} variants")
    
    # Save metadata
    metadata_file = output_path / 'sample_dataset_metadata.json'
    with open(metadata_file, 'w') as f:
        json.dump(metadata, indent=2, fp=f)
    
    # Count files
    train_count = len(list(train_dir.glob('*.jpg')))
    val_count = len(list(val_dir.glob('*.jpg')))
    
    print("\n" + "="*60)
    print("Sample Dataset Created!")
    print("="*60)
    print(f"Total cards: {num_cards}")
    print(f"Training images: {train_count}")
    print(f"Validation images: {val_count}")
    print(f"Metadata saved to: {metadata_file}")
    print("="*60)
    print("\nNext steps:")
    print("1. Run: python prepare_classification_dataset.py --source data/swu/images")
    print("2. Run: python classify/train.py --model efficientnet_b0 --data data/swu/classification --epochs 50")
    print("="*60)


def main():
    parser = argparse.ArgumentParser(description='Create sample SWU dataset for testing')
    parser.add_argument('--output', type=str, default='data/swu/images',
                        help='Output directory (default: data/swu/images)')
    parser.add_argument('--num-cards', type=int, default=10,
                        help='Number of unique cards (default: 10)')
    parser.add_argument('--images-per-card', type=int, default=5,
                        help='Number of images per card (default: 5)')
    
    args = parser.parse_args()
    
    create_sample_dataset(
        output_dir=args.output,
        num_cards=args.num_cards,
        images_per_card=args.images_per_card
    )


if __name__ == '__main__':
    main()
