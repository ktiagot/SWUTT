"""
Script to download Star Wars Unlimited card images for training dataset.
Downloads images from SWUDB API and organizes them into train/val directories.

Requirements:
- Minimum 100 different cards
- 10 images per card (with augmentation)
- Organized in data/swu/images/train and data/swu/images/val
"""

import os
import requests
import json
import time
from pathlib import Path
from typing import List, Dict
import random
from PIL import Image
from io import BytesIO

# Configuration
SWUDB_API_BASE = "https://api.swu-db.com"
OUTPUT_DIR = Path("data/swu/images")
TRAIN_DIR = OUTPUT_DIR / "train"
VAL_DIR = OUTPUT_DIR / "val"
MIN_CARDS = 100
TRAIN_SPLIT = 0.8  # 80% train, 20% validation

# Create directories
TRAIN_DIR.mkdir(parents=True, exist_ok=True)
VAL_DIR.mkdir(parents=True, exist_ok=True)


def fetch_all_cards() -> List[Dict]:
    """Fetch all SWU cards from SWUDB API."""
    print("Fetching card list from SWUDB API...")
    
    try:
        # Try the cards endpoint
        response = requests.get(f"{SWUDB_API_BASE}/cards", timeout=30)
        response.raise_for_status()
        cards = response.json()
        
        if isinstance(cards, dict) and 'data' in cards:
            cards = cards['data']
        
        print(f"Found {len(cards)} cards")
        return cards
    
    except requests.exceptions.RequestException as e:
        print(f"Error fetching cards: {e}")
        print("Attempting alternative endpoint...")
        
        try:
            # Try alternative endpoint structure
            response = requests.get(f"{SWUDB_API_BASE}/v1/cards", timeout=30)
            response.raise_for_status()
            cards = response.json()
            
            if isinstance(cards, dict) and 'data' in cards:
                cards = cards['data']
            
            print(f"Found {len(cards)} cards")
            return cards
        
        except requests.exceptions.RequestException as e2:
            print(f"Error with alternative endpoint: {e2}")
            return []


def download_card_image(card: Dict, output_path: Path) -> bool:
    """Download a single card image."""
    try:
        # Try different possible image URL fields
        image_url = None
        
        if 'image_url' in card:
            image_url = card['image_url']
        elif 'imageUrl' in card:
            image_url = card['imageUrl']
        elif 'image' in card:
            image_url = card['image']
        elif 'images' in card and isinstance(card['images'], dict):
            # Try different image sizes
            for size in ['large', 'normal', 'small']:
                if size in card['images']:
                    image_url = card['images'][size]
                    break
        
        if not image_url:
            print(f"No image URL found for card: {card.get('name', 'Unknown')}")
            return False
        
        # Download image
        response = requests.get(image_url, timeout=30)
        response.raise_for_status()
        
        # Save image
        img = Image.open(BytesIO(response.content))
        img.save(output_path)
        
        return True
    
    except Exception as e:
        print(f"Error downloading image for {card.get('name', 'Unknown')}: {e}")
        return False


def create_augmented_images(source_image: Path, output_dir: Path, card_id: str, num_augmentations: int = 9):
    """Create augmented versions of a card image."""
    try:
        img = Image.open(source_image)
        
        # Save original
        img.save(output_dir / f"{card_id}_00.jpg")
        
        # Create augmentations
        for i in range(1, num_augmentations + 1):
            aug_img = img.copy()
            
            # Random rotation (-15 to 15 degrees)
            if random.random() > 0.5:
                angle = random.uniform(-15, 15)
                aug_img = aug_img.rotate(angle, fillcolor='white')
            
            # Random brightness adjustment
            if random.random() > 0.5:
                from PIL import ImageEnhance
                enhancer = ImageEnhance.Brightness(aug_img)
                factor = random.uniform(0.7, 1.3)
                aug_img = enhancer.enhance(factor)
            
            # Random contrast adjustment
            if random.random() > 0.5:
                from PIL import ImageEnhance
                enhancer = ImageEnhance.Contrast(aug_img)
                factor = random.uniform(0.8, 1.2)
                aug_img = enhancer.enhance(factor)
            
            # Save augmented image
            aug_img.save(output_dir / f"{card_id}_{i:02d}.jpg")
        
        return True
    
    except Exception as e:
        print(f"Error creating augmentations for {card_id}: {e}")
        return False


def main():
    """Main function to download and organize SWU card images."""
    print("=" * 60)
    print("SWU Card Image Downloader")
    print("=" * 60)
    
    # Fetch cards
    cards = fetch_all_cards()
    
    if not cards:
        print("\nERROR: Could not fetch cards from API.")
        print("Please check:")
        print("1. Internet connection")
        print("2. SWUDB API availability")
        print("3. API endpoint URL")
        return
    
    # Limit to MIN_CARDS for initial dataset
    if len(cards) > MIN_CARDS:
        print(f"\nSelecting {MIN_CARDS} random cards from {len(cards)} available...")
        cards = random.sample(cards, MIN_CARDS)
    
    # Split into train/val
    random.shuffle(cards)
    split_idx = int(len(cards) * TRAIN_SPLIT)
    train_cards = cards[:split_idx]
    val_cards = cards[split_idx:]
    
    print(f"\nDataset split:")
    print(f"  Training: {len(train_cards)} cards")
    print(f"  Validation: {len(val_cards)} cards")
    
    # Download and process training images
    print("\n" + "=" * 60)
    print("Downloading training images...")
    print("=" * 60)
    
    train_success = 0
    for idx, card in enumerate(train_cards, 1):
        card_id = card.get('id', card.get('card_id', f"card_{idx}"))
        card_name = card.get('name', 'Unknown')
        
        print(f"[{idx}/{len(train_cards)}] {card_name}...", end=" ")
        
        temp_path = TRAIN_DIR / f"{card_id}_temp.jpg"
        
        if download_card_image(card, temp_path):
            # Create augmented versions
            if create_augmented_images(temp_path, TRAIN_DIR, card_id, num_augmentations=9):
                train_success += 1
                print("✓")
            else:
                print("✗ (augmentation failed)")
            
            # Remove temp file
            if temp_path.exists():
                temp_path.unlink()
        else:
            print("✗ (download failed)")
        
        # Rate limiting
        time.sleep(0.5)
    
    # Download and process validation images
    print("\n" + "=" * 60)
    print("Downloading validation images...")
    print("=" * 60)
    
    val_success = 0
    for idx, card in enumerate(val_cards, 1):
        card_id = card.get('id', card.get('card_id', f"card_{idx}"))
        card_name = card.get('name', 'Unknown')
        
        print(f"[{idx}/{len(val_cards)}] {card_name}...", end=" ")
        
        temp_path = VAL_DIR / f"{card_id}_temp.jpg"
        
        if download_card_image(card, temp_path):
            # Create augmented versions
            if create_augmented_images(temp_path, VAL_DIR, card_id, num_augmentations=9):
                val_success += 1
                print("✓")
            else:
                print("✗ (augmentation failed)")
            
            # Remove temp file
            if temp_path.exists():
                temp_path.unlink()
        else:
            print("✗ (download failed)")
        
        # Rate limiting
        time.sleep(0.5)
    
    # Summary
    print("\n" + "=" * 60)
    print("Download Summary")
    print("=" * 60)
    print(f"Training images: {train_success}/{len(train_cards)} cards")
    print(f"  Total images: {train_success * 10} (with augmentations)")
    print(f"Validation images: {val_success}/{len(val_cards)} cards")
    print(f"  Total images: {val_success * 10} (with augmentations)")
    print(f"\nTotal dataset: {(train_success + val_success) * 10} images")
    print(f"Unique cards: {train_success + val_success}")
    
    # Save card metadata
    metadata = {
        'train_cards': [{'id': c.get('id'), 'name': c.get('name')} for c in train_cards],
        'val_cards': [{'id': c.get('id'), 'name': c.get('name')} for c in val_cards],
        'total_cards': train_success + val_success,
        'total_images': (train_success + val_success) * 10
    }
    
    with open(OUTPUT_DIR / 'dataset_metadata.json', 'w') as f:
        json.dump(metadata, f, indent=2)
    
    print(f"\nMetadata saved to: {OUTPUT_DIR / 'dataset_metadata.json'}")
    print("\nNext steps:")
    print("1. Run annotation script to create YOLO labels")
    print("2. Train YOLOv5 model with this dataset")


if __name__ == "__main__":
    main()
