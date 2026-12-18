from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import torch
import numpy as np
import cv2
import requests
from io import BytesIO
from PIL import Image
from efficientnet_pytorch import EfficientNet
from typing import List, Tuple
from torchvision import transforms
import json
import os

# Configuration for SWU card detection and classification
# These will be updated when SWU models are trained
YOLO5_MODEL_NAME = os.getenv('YOLO5_MODEL_PATH', 'runs/train/swu/weights/best.pt')
CLASSIFIER_MODEL_NAME = os.getenv('CLASSIFIER_MODEL_PATH', 'swu_card_classifier.pth')
CARD_DATABASE_PATH = os.getenv('CARD_DB_PATH', 'swu_cards.json')
CONFIDENCE_THRESHOLD = float(os.getenv('CONFIDENCE_THRESHOLD', '0.75'))
MAX_CARDS_PER_FRAME = int(os.getenv('MAX_CARDS_PER_FRAME', '10'))

# SWU API Configuration
# TODO: Update with actual SWU API endpoint when available (SWUDB or official API)
SWU_API_URL = os.getenv('SWU_API_URL', 'https://api.swudb.com/v1')

app = FastAPI()

# Allow all CORS requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global variables for models (will be loaded on startup)
yolov5_model = None
classification_model = None
class_to_idx = {}
idx_to_class = {}
num_classes = 0


def load_models():
    """Load YOLOv5 detection model and EfficientNet classification model for SWU cards."""
    global yolov5_model, classification_model, class_to_idx, idx_to_class, num_classes
    
    # Load class mapping if available
    if os.path.exists('class_to_idx.json'):
        with open('class_to_idx.json', 'r') as f:
            mapping = json.load(f)
            class_to_idx = mapping.get('class_to_idx', {})
            idx_to_class = mapping.get('idx_to_class', {})
            num_classes = len(idx_to_class)
    else:
        print("Warning: class_to_idx.json not found. Classification will not work until models are trained.")
        return
    
    # Load YOLOv5 detection model
    if os.path.exists(YOLO5_MODEL_NAME):
        yolov5_model = torch.hub.load('ultralytics/yolov5', 'custom', path=YOLO5_MODEL_NAME)
        print(f"YOLOv5 model loaded from {YOLO5_MODEL_NAME}")
    else:
        print(f"Warning: YOLOv5 model not found at {YOLO5_MODEL_NAME}")
    
    # Load EfficientNet classification model
    if os.path.exists(CLASSIFIER_MODEL_NAME) and num_classes > 0:
        classification_model = EfficientNet.from_name('efficientnet-b0')
        classification_model._fc = torch.nn.Linear(in_features=1280, out_features=num_classes)
        classification_model.load_state_dict(torch.load(CLASSIFIER_MODEL_NAME))
        classification_model.eval()
        print(f"Classification model loaded with {num_classes} classes from {CLASSIFIER_MODEL_NAME}")
    else:
        print(f"Warning: Classification model not found at {CLASSIFIER_MODEL_NAME}")


@app.on_event("startup")
async def startup_event():
    """Load models on application startup."""
    load_models()


def find_closest_box(detections, click_x, click_y):
    """Find the detected card bounding box closest to user click coordinates."""
    closest_box = None
    min_distance = float('inf')
    
    for box in detections:
        x1, y1, x2, y2, conf, class_id = box
        box_center_x = (x1 + x2) / 2
        box_center_y = (y1 + y2) / 2
        distance = np.sqrt((box_center_x - click_x) ** 2 + (box_center_y - click_y) ** 2)
        
        if distance < min_distance:
            min_distance = distance
            closest_box = box
    
    return closest_box


def fetch_swu_card_details(card_id: str):
    """
    Fetch SWU card details from API.
    TODO: Implement actual SWU API integration (SWUDB or official API).
    """
    try:
        # Placeholder for SWU API integration
        # This will be implemented in Phase 2 when SWU API is researched and integrated
        response = requests.get(f"{SWU_API_URL}/cards/{card_id}", timeout=5)
        
        if response.status_code == 200:
            return response.json()
        else:
            return {"error": f"Failed to fetch card details: {response.status_code}"}
    except Exception as e:
        return {"error": f"API request failed: {str(e)}"}


def preprocess_card_image(card_image):
    """Preprocess card image for classification model."""
    # Ensure the image has 3 channels (RGB)
    if len(card_image.shape) == 2:  # Grayscale
        card_image = cv2.cvtColor(card_image, cv2.COLOR_GRAY2RGB)
    elif card_image.shape[2] == 4:  # RGBA
        card_image = cv2.cvtColor(card_image, cv2.COLOR_RGBA2RGB)
    
    # Resize to model input size
    card_image = cv2.resize(card_image, (224, 224))
    
    # Define preprocessing pipeline
    preprocess = transforms.Compose([
        transforms.ToPILImage(),
        transforms.Resize(224),
        transforms.CenterCrop(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406],
                           std=[0.229, 0.224, 0.225]),
    ])
    
    return preprocess(card_image).unsqueeze(0)


@app.post("/detect")
async def detect_cards(file: UploadFile = File(...)):
    """
    Detect all cards in an image without classification.
    Returns bounding boxes for all detected cards.
    """
    if yolov5_model is None:
        return {"error": "Detection model not loaded. Please train and load YOLOv5 model first."}
    
    # Read and process image
    image_data = await file.read()
    image = Image.open(BytesIO(image_data))
    image_array = np.array(image)
    
    # Run detection
    results = yolov5_model(image_array)
    detections = results.xyxy[0].cpu().numpy()
    
    # Format results
    detected_cards = []
    for i, detection in enumerate(detections[:MAX_CARDS_PER_FRAME]):
        x1, y1, x2, y2, confidence, class_id = detection
        detected_cards.append({
            "id": i,
            "bbox": {
                "x1": float(x1),
                "y1": float(y1),
                "x2": float(x2),
                "y2": float(y2)
            },
            "confidence": float(confidence)
        })
    
    return {
        "num_detected": len(detected_cards),
        "cards": detected_cards
    }


@app.post("/classify")
async def classify_card(file: UploadFile = File(...), x: float = Form(...), y: float = Form(...)):
    """
    Detect and classify a SWU card based on user click location.
    Returns card identification and metadata from SWU API.
    """
    if yolov5_model is None or classification_model is None:
        return {"error": "Models not loaded. Please train and load models first."}
    
    # Read image
    image_data = await file.read()
    image = Image.open(BytesIO(image_data))
    width, height = image.size
    image_array = np.array(image)
    
    # Step 1: Detect cards with YOLOv5
    results = yolov5_model(image_array)
    detections = results.xyxy[0].cpu().numpy()
    
    num_detections = detections.shape[0]
    print(f"Number of detected cards: {num_detections}")
    
    if num_detections == 0:
        return {"error": "No cards detected in image"}
    
    # Step 2: Find closest card to click location
    closest_box = find_closest_box(detections, x * width, y * height)
    
    if closest_box is None:
        return {"error": "No card detected near click location"}
    
    # Extract card region
    x1, y1, x2, y2, detection_conf, _ = closest_box
    card_image = image_array[int(y1):int(y2), int(x1):int(x2)]
    
    # Save cropped image for debugging
    cv2.imwrite('cropped_card_image.jpg', cv2.cvtColor(card_image, cv2.COLOR_RGB2BGR))
    
    # Step 3: Preprocess and classify
    card_image_tensor = preprocess_card_image(card_image)
    
    with torch.no_grad():
        output = classification_model(card_image_tensor)
        probabilities = torch.nn.functional.softmax(output, dim=1)
        confidence, predicted_class = torch.max(probabilities, 1)
        
        predicted_class_idx = predicted_class.item()
        classification_confidence = confidence.item()
    
    print(f"Predicted class index: {predicted_class_idx}, Confidence: {classification_confidence}")
    
    # Check confidence threshold
    if classification_confidence < CONFIDENCE_THRESHOLD:
        return {
            "warning": "Low confidence detection",
            "classification_confidence": classification_confidence,
            "threshold": CONFIDENCE_THRESHOLD
        }
    
    # Map to card ID
    predicted_card_id = idx_to_class.get(str(predicted_class_idx), None)
    
    if predicted_card_id is None:
        return {"error": "Predicted class not mapped to card ID"}
    
    # Step 4: Fetch card details from SWU API
    card_details = fetch_swu_card_details(predicted_card_id)
    
    return {
        "detected_card_id": predicted_card_id,
        "detection_confidence": float(detection_conf),
        "classification_confidence": classification_confidence,
        "card_data": card_details,
        "bbox": {
            "x1": float(x1),
            "y1": float(y1),
            "x2": float(x2),
            "y2": float(y2)
        }
    }


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "models_loaded": {
            "yolov5": yolov5_model is not None,
            "classifier": classification_model is not None
        },
        "num_classes": num_classes
    }
