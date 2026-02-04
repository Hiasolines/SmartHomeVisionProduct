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
from flask import Flask, Response
import logging
from queue import Queue



# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
tf.get_logger().setLevel(logging.ERROR)

# Definition
res_x = 1280
res_y = 720
labels = ["paper", "rock", "scissors"]
training_folder = 'training_images_rps'
minconfidence = 1
change_time = time.time()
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
        print(f"Error getting IP: {e}")
        return None

url_cam = "http://admin:12345@10.100.91.200/image/jpeg.cgi"
url_shelly = f"http://{get_local_ip()}:8080/rest/items/ShellyLight_Betrieb"

display_image = False  # Set to True to enable image display and streaming

def switch_light(predicted_label, shelly_state, change_time):
    if predicted_label == "scissors" and (time.time() - change_time) > 1.5:
        # Toggle the light
        new_state = "OFF" if shelly_state == "ON" else "ON"
        control_shelly_light(state=new_state)
        shelly_state = new_state
        print(f"Light toggled to: {shelly_state}")
        change_time = time.time()
    return shelly_state, change_time

def control_shelly_light(state="ON", auth_token="oh.ToggleLight.i994VVCmkKJgzwUanlkAFP1Pi86QpajtliS9OYdETG1vBh1c58DQTnZa0mjXp95MS8KBpYn7Fu5GtYRgbiaQ", url=url_shelly):
    headers = {"Content-Type": "text/plain"}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    try:
        response = requests.post(url, data=state, headers=headers)
        
        if response.status_code == 200:
            print(f"✓ Light successfully set to {state}")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
        else:
            print(f"✗ Failed to control light")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            
        return response
        
    except requests.exceptions.RequestException as e:
        print(f"✗ Error occurred: {e}")
        return None

def get_picture_from_url(url = url_cam):
    response = requests.get(url)
    response.raise_for_status()
    image = Image.open(BytesIO(response.content))
    # PIL returns RGB, keep it as RGB for now
    return np.array(image)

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
        landmarks_array = []
        for landmark in hand_landmarks.landmark:
            landmarks_array.extend([landmark.x, landmark.y, landmark.z])
        landmarks_array = np.array(landmarks_array)
        landmarks_array = normalize_landmarks(landmarks_array)
        return landmarks_array
    else: 
        return None


#prepare hands
list_hand_landmarks = []
mp_drawing_styles = mp.solutions.drawing_styles
mp_drawing = mp.solutions.drawing_utils
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
        min_detection_confidence=0.9,
        min_tracking_confidence=0.7)
model = tf.keras.models.load_model('/home/smarthomevision/code/AI/model.keras')

# Flask app for streaming
app = Flask(__name__)
current_frame = None
frame_lock = threading.Lock()
current_prediction = {"label": "None", "confidence": 0.0}
prediction_lock = threading.Lock()

def print_stream(image_rgb, predicted_label, confidence):
    global current_frame
    image_bgr = cv2.cvtColor(image_rgb, cv2.COLOR_RGB2BGR)
    if hand_results.multi_hand_landmarks:
        for hand_landmarks in hand_results.multi_hand_landmarks:
            mp_drawing.draw_landmarks(
                image_bgr,
                hand_landmarks,
                mp_hands.HAND_CONNECTIONS,
                mp_drawing.DrawingSpec(color=(121, 22, 76), thickness=2, circle_radius=4),
                mp_drawing.DrawingSpec(color=(250, 44, 250), thickness=2, circle_radius=2)
            )
    mp_pose = mp.solutions.pose
    with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
        img_for_pose = image_rgb.copy()
        img_for_pose.flags.writeable = False
        pose_results = pose.process(img_for_pose)
        if pose_results.pose_landmarks:
            mp_drawing.draw_landmarks(
                image_bgr,
                pose_results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS,
                mp_drawing.DrawingSpec(color=(245, 117, 66), thickness=2, circle_radius=4),
                mp_drawing.DrawingSpec(color=(245, 66, 230), thickness=2, circle_radius=2),
            )

    text = f"{predicted_label}: {confidence:.2%}"
    with frame_lock:
        current_frame = image_bgr.copy()

@app.route('/')
def index():
    """Root route with streaming page"""
    return '''
    <!DOCTYPE html>
    <html>
    <head>
        <title>SmartHome Vision Stream</title>
        <style>
            body {
                font-family: Arial, sans-serif;
                text-align: center;
                background-color: #f0f0f0;
            }
            h1 {
                color: #333;
            }
            .container {
                max-width: 1280px;
                margin: 0 auto;
                background-color: white;
                padding: 20px;
                border-radius: 10px;
                box-shadow: 0 0 10px rgba(0,0,0,0.1);
            }
            img {
                max-width: 100%;
                height: auto;
                border-radius: 5px;
            }
            .prediction {
                font-size: 24px;
                font-weight: bold;
                margin-top: 20px;
                padding: 15px;
                background-color: #e8f5e9;
                border-radius: 5px;
                color: #2e7d32;
            }
        </style>
        <script>
            function updatePrediction() {
                fetch('/get_prediction')
                    .then(response => response.json())
                    .then(data => {
                        document.getElementById('prediction').innerText = 
                            `Prediction: ${data.label} (${(data.confidence * 100).toFixed(1)}%)`;
                    })
                    .catch(error => console.error('Error:', error));
            }
            setInterval(updatePrediction, 500);
        </script>
    </head>
    <body>
        <div class="container">
            <h1>Live Hand Detection Stream</h1>
            <img src="/video_feed" width="1280" height="720">
            <div class="prediction" id="prediction">Prediction: None (0.0%)</div>
        </div>
    </body>
    </html>
    '''

@app.route('/video_feed')
def video_feed():
    """Stream frames as MJPEG"""
    def gen():
        while True:
            with frame_lock:
                if current_frame is not None:
                    ret, buffer = cv2.imencode('.jpg', current_frame)
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n'
                           b'Content-Length: ' + str(len(frame_bytes)).encode() + b'\r\n\r\n'
                           + frame_bytes + b'\r\n')
            time.sleep(0.033)
    
    return Response(gen(), mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/image')
def get_image():
    """Get single image as JPEG"""
    with frame_lock:
        if current_frame is not None:
            ret, buffer = cv2.imencode('.jpg', current_frame)
            frame_bytes = buffer.tobytes()
            return Response(frame_bytes, mimetype='image/jpeg')
    return "No frame available", 404

@app.route('/get_prediction')
def get_prediction():
    """Get current prediction as JSON"""
    with prediction_lock:
        return {
            'label': current_prediction['label'],
            'confidence': current_prediction['confidence']
        }

def start_streaming_server(port=5001):
    """Start Flask streaming server in background thread"""
    local_ip = get_local_ip()
    print(f"Streaming server available at http://{local_ip}:{port}/")
    print(f"Video feed available at http://{local_ip}:{port}/video_feed")
    print(f"Single image available at http://{local_ip}:{port}/image")
    
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True, use_reloader=False)

# Start streaming server in background thread only if display_image is True
if display_image:
    streaming_thread = threading.Thread(target=start_streaming_server, kwargs={'port': 5001}, daemon=True)
    streaming_thread.start()
    print("Streaming server started in background...")

while True:
    frame = get_picture_from_url(url_cam)  # Returns RGB image
    image_rgb = cv2.flip(frame, 1)  # Flip horizontally, keep RGB
    
    image_rgb_processing = image_rgb.copy()
    image_rgb_processing.flags.writeable = False
    hand_results = hands.process(image_rgb_processing)

    landmarks = process_image_by_mediapipe(image_rgb_processing, hands)
    
    if landmarks is not None:
        prediction = model.predict(np.array([landmarks], dtype=np.float32), verbose=0)
        predicted_label = labels[np.argmax(prediction)]
        confidence = np.max(prediction)
        if confidence < minconfidence:
            predicted_label = "None"
        
        # Store prediction for web display
        with prediction_lock:
            current_prediction['label'] = predicted_label
            current_prediction['confidence'] = float(confidence)
        
        print(f"Prediction: {predicted_label} with confidence {confidence:.2f}")
        shelly_state, change_time = switch_light(predicted_label, shelly_state, change_time)
        # Put prediction in queue for app.py
        queue.put(predicted_label)
        if display_image:
            print_stream(image_rgb, predicted_label, confidence)
            
    if cv2.waitKey(10) & 0xFF == ord('q') & display_image:
        cv2.destroyAllWindows()
        break
