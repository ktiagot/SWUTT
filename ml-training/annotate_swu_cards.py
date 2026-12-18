"""
Auto-annotation script for Star Wars Unlimited card images.
Creates YOLO format bounding box annotations for card detection training.

This script can work in two modes:
1. Auto-annotation using a pre-trained model (if available)
2. Simple full-image annotation (assumes each image contains one card filling most of the frame)
"""

import cv2
import argparse
from pathlib import Path
import numpy as np
from typing import Tuple, List


def detect_card_edges(image: np.ndarray, debug: bool = False) -> Tuple[int, int, int, int]:
    """
    Detect card edges using computer vision techniques.
    Returns bounding box as (x_min, y_min, x_max, y_max) in pixel coordinates.
    """
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Apply Gaussian blur to reduce noise
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    
    # Edge detection
    edges = cv2.Canny(blurred, 50, 150)
    
    # Find contours
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if not contours:
        # Fallback: use full image with small margin
        h, w = image.shape[:2]
        margin = int(min(w, h) * 0.05)
        return (margin, margin, w - margin, h - margin)
    
    # Find the largest contour (assumed to be the card)
    largest_contour = max(contours, key=cv2.contourArea)
    
    # Get bounding rectangle
    x, y, w, h = cv2.boundingRect(largest_contour)
    
    # Add small margin
    margin = 5
    x_min = max(0, x - margin)
    y_min = max(0, y - margin)
    x_max = min(image.shape[1], x + w + margin)
    y_max = min(image.shape[0], y + h + margin)
    
    if debug:
        # Draw the detected box for debugging
        debug_img = image.copy()
        cv2.rectangle(debug_img, (x_min, y_min), (x_max, y_max), (0, 255, 0), 2)
        cv2.imshow('Detected Card', debug_img)
        cv2.waitKey(100)
    
    return (x_min, y_min, x_max, y_max)


def simple_card_annotation(image: np.ndarray) -> Tuple[int, int, int, int]:
    """
    Simple annotation assuming card fills most of the image.
    Returns bounding box with 10% margin from edges.
    """
    h, w = image.shape[:2]
    margin_x = int(w * 0.1)
    margin_y = int(h * 0.1)
    
    x_min = margin_x
    y_min = margin_y
    x_max = w - margin_x
    y_max = h - margin_y
    
    return (x_min, y_min, x_max, y_max)


def bbox_to_yolo_format(bbox: Tuple[int, int, int, int], img_width: int, img_height: int) -> Tuple[float, float, float, float]:
    """
    Convert bounding box from (x_min, y_min, x_max, y_max) to YOLO format.
    YOLO format: (x_center, y_center, width, height) all normalized to [0, 1]
    """
    x_min, y_min, x_max, y_max = bbox
    
    # Calculate center and dimensions
    box_width = x_max - x_min
    box_height = y_max - y_min
    x_center = x_min + box_width / 2
    y_center = y_min + box_height / 2
    
    # Normalize by image dimensions
    norm_x = x_center / img_width
    norm_y = y_center / img_height
    norm_w = box_width / img_width
    norm_h = box_height / img_height
    
    return (norm_x, norm_y, norm_w, norm_h)


def annotate_image(image_path: Path, output_path: Path, method: str = 'edge', debug: bool = False) -> bool:
    """
    Annotate a single image and save YOLO format label.
    
    Args:
        image_path: Path to input image
        output_path: Path to save .txt annotation
        method: 'edge' for edge detection, 'simple' for margin-based
        debug: Show detection visualization
    
    Returns:
        True if successful, False otherwise
    """
    try:
        # Read image
        image = cv2.imread(str(image_path))
        if image is None:
            print(f"  ✗ Could not read image: {image_path.name}")
            return False
        
        img_height, img_width = image.shape[:2]
        
        # Detect card bounding box
        if method == 'edge':
            bbox = detect_card_edges(image, debug=debug)
        else:
            bbox = simple_card_annotation(image)
        
        # Convert to YOLO format
        yolo_bbox = bbox_to_yolo_format(bbox, img_width, img_height)
        
        # Write annotation file
        with open(output_path, 'w') as f:
            # Format: <class_id> <x_center> <y_center> <width> <height>
            # class_id = 0 for "card"
            f.write(f"0 {yolo_bbox[0]:.6f} {yolo_bbox[1]:.6f} {yolo_bbox[2]:.6f} {yolo_bbox[3]:.6f}\n")
        
        return True
    
    except Exception as e:
        print(f"  ✗ Error processing {image_path.name}: {e}")
        return False


def process_directory(image_dir: Path, label_dir: Path, method: str = 'edge', debug: bool = False):
    """
    Process all images in a directory and create annotations.
    
    Args:
        image_dir: Directory containing images
        label_dir: Directory to save annotations
        method: Detection method ('edge' or 'simple')
        debug: Show detection visualization
    """
    # Create output directory
    label_dir.mkdir(parents=True, exist_ok=True)
    
    # Find all images
    image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.JPG', '*.JPEG', '*.PNG']
    image_paths = []
    for ext in image_extensions:
        image_paths.extend(image_dir.glob(ext))
    
    if not image_paths:
        print(f"No images found in {image_dir}")
        return
    
    print(f"Found {len(image_paths)} images to annotate")
    print(f"Using method: {method}")
    print(f"Output directory: {label_dir}")
    print()
    
    # Process each image
    success_count = 0
    for idx, image_path in enumerate(image_paths, 1):
        print(f"[{idx}/{len(image_paths)}] {image_path.name}...", end=" ")
        
        # Create corresponding label file path
        label_path = label_dir / f"{image_path.stem}.txt"
        
        if annotate_image(image_path, label_path, method=method, debug=debug):
            success_count += 1
            print("✓")
        
    print()
    print("=" * 60)
    print(f"Annotation complete: {success_count}/{len(image_paths)} images")
    print(f"Labels saved to: {label_dir}")
    print("=" * 60)


def main():
    parser = argparse.ArgumentParser(description='Auto-annotate SWU card images for YOLO training')
    parser.add_argument('--image-dir', type=str, required=True,
                        help='Directory containing images to annotate')
    parser.add_argument('--label-dir', type=str, required=True,
                        help='Directory to save YOLO format annotations')
    parser.add_argument('--method', type=str, choices=['edge', 'simple'], default='simple',
                        help='Detection method: edge (edge detection) or simple (margin-based)')
    parser.add_argument('--debug', action='store_true',
                        help='Show detection visualization (requires display)')
    
    args = parser.parse_args()
    
    image_dir = Path(args.image_dir)
    label_dir = Path(args.label_dir)
    
    if not image_dir.exists():
        print(f"Error: Image directory does not exist: {image_dir}")
        return
    
    print("=" * 60)
    print("SWU Card Auto-Annotation")
    print("=" * 60)
    print()
    
    process_directory(image_dir, label_dir, method=args.method, debug=args.debug)
    
    print()
    print("Next steps:")
    print("1. Review a few annotations to verify quality")
    print("2. Adjust method or manually correct if needed")
    print("3. Train YOLOv5 model with annotated dataset")


if __name__ == "__main__":
    main()
