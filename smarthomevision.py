import cv2
import mediapipe as mp
import pandas as pd
import os
import numpy as np
import tensorflow as tf
from PIL import Image
from io import BytesIO
import requests
import socket
import threading
import time
import logging
from queue import Queue
from logger_config import setup_logger

logger = setup_logger("AI")

logger.info("Starting smarthomevision.py...")
# Definition
res_x = 1280
res_y = 720
#labels = ["paper", "rock", "scissors"]
labels = ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q", "R", "S", "Sch", "T", "U", "V", "W", "X", "Y", "Z"]
training_folder = 'training_images_rps'
minconfidence = 0.8
shelly_state = "OFF"

queue = Queue()

def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception as e:
        logger.error(f"Error getting IP: {e}")
        return None


openhab_ip = get_local_ip()

url_app = f"http://localhost:5001/ki_input"
url_cam = "http://admin:admin@172.17.1.111/image/jpeg.cgi" 

def get_picture_from_url(url, timeout=5, downscale_res=(640, 480)):
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        image = Image.open(BytesIO(response.content))
        frame = np.array(image)
        
        # Resize to lower resolution for faster processing
        if downscale_res:
            frame = cv2.resize(frame, downscale_res, interpolation=cv2.INTER_LINEAR)
        
        return frame
    except requests.exceptions.ConnectionError:
        logger.error(f"Connection error: Cannot reach camera at {url}")
        return None
    except requests.exceptions.Timeout:
        logger.error(f"Timeout: Camera at {url} is not responding")
        return None
    except requests.exceptions.HTTPError as e:
        logger.error(f"HTTP error: {e.response.status_code} - {e}")
        return None
    except Exception as e:
        logger.error(f"Error fetching image: {e}")
        return None

def normalize_landmarks(landmarks_array):
    landmarks = landmarks_array.reshape(-1, 3)
    wrist = landmarks[0].copy()
    landmarks = landmarks - wrist
    distances = np.linalg.norm(landmarks, axis=1)
    max_distance = np.max(distances)
    if max_distance > 0:
        landmarks = landmarks / max_distance
    return landmarks.flatten()

def process_image_by_mediapipe(image, hands):
    hand_results = hands.process(image)
    if hand_results.multi_hand_landmarks:
        hand_landmarks = hand_results.multi_hand_landmarks[0]
        # Use vectorized operations for speed
        landmarks_array = np.array([
            [lm.x, lm.y, lm.z] for lm in hand_landmarks.landmark
        ]).flatten()
        landmarks_array = normalize_landmarks(landmarks_array)
        return landmarks_array
    else: 
        return None

def get_measurements_of_fingertips(landmarks_array):
    """Calculate distances between fingertips and wrist"""
    landmarks = landmarks_array.reshape(-1, 3)
    wrist = landmarks[0]
    # fingertip_indices = [4, 8]  # Thumb, Index
    distance = np.linalg.norm(landmarks[4] - landmarks[8])
    angle = np.degrees(np.arctan2(landmarks[8][1] - landmarks[0][1], landmarks[8][0] - landmarks[0][0]))
    return distance, angle


#prepare hands
list_hand_landmarks = []
mp_drawing_styles = mp.solutions.drawing_styles
mp_drawing = mp.solutions.drawing_utils
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
        static_image_mode=False,  # Better for video
        max_num_hands=1,  # Only detect 1 hand (faster)
        min_detection_confidence=0.5,  # Lower threshold for speed
        min_tracking_confidence=0.99)  # Lower threshold for speed

model_path = os.path.join(os.path.dirname(__file__), 'AI/model_sign.keras')
model = tf.keras.models.load_model(model_path)


logger.info("Model loaded. Starting video processing...")
while True:
    frame = get_picture_from_url(url_cam)  # Returns RGB image
    if frame is None:
        logger.warning("Retrying connection to camera...")
        time.sleep(2)
        continue
    image_rgb = cv2.flip(frame, 1)  # Flip horizontally, keep RGB
    
    image_rgb_processing = image_rgb.copy()

    landmarks = process_image_by_mediapipe(image_rgb, hands)
    
    if landmarks is not None:
        prediction = model.predict(np.array([landmarks], dtype=np.float32), verbose=0)
        predicted_label = labels[np.argmax(prediction)]
        confidence = np.max(prediction)
        if confidence < minconfidence:
            predicted_label = "None"

        distance, angle = get_measurements_of_fingertips(landmarks)

        logger.info(f"Prediction: {predicted_label} with confidence {confidence:.2f}")
        logger.info(f"Distance = {distance:.3f}, Angle = {angle:.1f}")
        
        
        try:
            response = requests.post(url_app, json={"label": predicted_label, "distance": distance, "angle": angle}, timeout=2)
            if response.status_code == 200:
                #logger.info(f"Label '{predicted_label}' sent to app.py")
                print()
            else:
                logger.error(f"Failed to send label to app.py: {response.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"Error sending label to app.py: {e}")

