import os

import cv2
from dotenv import load_dotenv

load_dotenv()

STREAM_URL = os.getenv("STREAM_URL")
if not STREAM_URL:
    raise SystemExit("STREAM_URL is not set. See .env.example.")

print("Attempting to connect to stream...")
cap = cv2.VideoCapture(STREAM_URL)

if not cap.isOpened():
    print("Failed to open stream")
else:
    print("Stream opened successfully")
    ret, frame = cap.read()
    if ret:
        print(f"Frame captured: {frame.shape}")
        cv2.imwrite("test_frame.jpg", frame)
        print("Saved to test_frame.jpg")
    else:
        print("Stream opened but couldn't read frame")
    cap.release()
