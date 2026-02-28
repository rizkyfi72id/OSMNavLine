import cv2
import numpy as np
import logging
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
from datetime import datetime
import json

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ============ ENUMS & DATA CLASSES ============

class TrafficLightState(Enum):
    """Traffic light states"""
    RED = "red"
    YELLOW = "yellow"
    GREEN = "green"
    UNKNOWN = "unknown"

class LanePosition(Enum):
    """Vehicle position relative to lane"""
    CENTER = "center"
    LEFT = "left"
    RIGHT = "right"
    OFF_ROAD = "off_road"

@dataclass
class TrafficLightData:
    """Traffic light detection data"""
    state: TrafficLightState
    confidence: float
    x: int
    y: int
    width: int
    height: int
    distance_m: Optional[float] = None
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'state': self.state.value,
            'confidence': float(self.confidence),
            'x': int(self.x),
            'y': int(self.y),
            'width': int(self.width),
            'height': int(self.height),
            'distance_m': self.distance_m,
            'timestamp': self.timestamp
        }

@dataclass
class LaneData:
    """Lane detection data"""
    left_line: List[Tuple[int, int]]
    right_line: List[Tuple[int, int]]
    center_line: List[Tuple[int, int]]
    lane_position: LanePosition
    steering_angle: float  # degrees, negative = turn left, positive = turn right
    lane_deviation: float  # distance from center in pixels
    confidence: float
    timestamp: str = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now().isoformat()
    
    def to_dict(self) -> Dict:
        """Convert to dictionary"""
        return {
            'lane_position': self.lane_position.value,
            'steering_angle': float(self.steering_angle),
            'lane_deviation': float(self.lane_deviation),
            'confidence': float(self.confidence),
            'timestamp': self.timestamp
        }

# Adaptive Speed Control
def calculate_safe_distance(speed, unit='kmh'):
    """
    Calculates safe following distance based on speed.
    Typical rule: 2 seconds rule.
    speed: speed of the vehicle
    unit: 'kmh' for kilometers per hour, 'mph' for miles per hour
    Returns distance in meters or yards
    """
    if unit == 'kmh':
        distance = speed * 1000 / 3600 * 2  # 2 seconds rule
        return distance  # meters
    elif unit == 'mph':
        distance = speed * 1609.34 / 3600 * 2  # 2 seconds rule
        return distance * 1.09361  # yards
    else:
        raise ValueError("Unsupported unit. Use 'kmh' or 'mph'.")


# ============ LANE DETECTION & NAVIGATION ============

def detect_lanes_advanced(frame) -> Tuple[List[np.ndarray], float]:
    """
    Advanced lane detection using color space analysis and line fitting.
    
    Args:
        frame: Input frame from camera
    
    Returns:
        Tuple of (detected_lines, confidence)
    """
    try:
        # Convert to HLS color space (better for lane detection)
        hls = cv2.cvtColor(frame, cv2.COLOR_BGR2HLS)
        
        # Create masks for white and yellow lanes
        lower_white = np.array([0, 200, 0])
        upper_white = np.array([255, 255, 255])
        white_mask = cv2.inRange(hls, lower_white, upper_white)
        
        lower_yellow = np.array([15, 0, 100])
        upper_yellow = np.array([35, 255, 255])
        yellow_mask = cv2.inRange(hls, lower_yellow, upper_yellow)
        
        # Combine masks
        combined_mask = cv2.bitwise_or(white_mask, yellow_mask)
        
        # Apply Canny edge detection
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(combined_mask, 50, 150)
        
        # Region of interest (lower half of frame)
        height, width = frame.shape[:2]
        roi_vertices = np.array([
            (0, height),
            (width, height),
            (width, int(height * 0.5)),
            (0, int(height * 0.5))
        ], dtype=np.int32)
        
        mask = np.zeros_like(edges)
        cv2.fillPoly(mask, [roi_vertices], 255)
        cropped_edges = cv2.bitwise_and(edges, mask)
        
        # Hough line transform
        lines = cv2.HoughLinesP(
            cropped_edges,
            rho=2,
            theta=np.pi/180,
            threshold=50,
            minLineLength=100,
            maxLineGap=50
        )
        
        if lines is None:
            return [], 0.0
        
        # Separate left and right lanes
        left_lines = []
        right_lines = []
        
        for line in lines:
            x1, y1, x2, y2 = line[0]
            if x1 == x2:  # Vertical line, skip
                continue
            
            slope = (y2 - y1) / (x2 - x1)
            
            # Left lanes have negative slope, right lanes have positive slope
            if slope < -0.5:  # Left lane
                left_lines.append(line[0])
            elif slope > 0.5:  # Right lane
                right_lines.append(line[0])
        
        confidence = len(lines) / 20.0 if len(lines) > 0 else 0.0
        confidence = min(confidence, 1.0)
        
        return [left_lines, right_lines], confidence
    
    except Exception as e:
        logger.error(f"Error in advanced lane detection: {e}")
        return [], 0.0


def calculate_steering_angle(lane_data: List, frame_width: int) -> float:
    """
    Calculate steering angle based on lane position.
    Positive angle = turn right, Negative angle = turn left
    
    Args:
        lane_data: List of [left_lines, right_lines]
        frame_width: Width of the frame
    
    Returns:
        Steering angle in degrees
    """
    try:
        if not lane_data or len(lane_data) < 2:
            return 0.0
        
        left_lines, right_lines = lane_data
        
        # Calculate average position of left and right lanes
        left_x_avg = None
        right_x_avg = None
        
        if len(left_lines) > 0:
            left_x_values = [line[0] for line in left_lines] + [line[2] for line in left_lines]
            left_x_avg = np.mean(left_x_values)
        
        if len(right_lines) > 0:
            right_x_values = [line[0] for line in right_lines] + [line[2] for line in right_lines]
            right_x_avg = np.mean(right_x_values)
        
        # Calculate lane center
        if left_x_avg is not None and right_x_avg is not None:
            lane_center = (left_x_avg + right_x_avg) / 2
        elif left_x_avg is not None:
            lane_center = left_x_avg + (frame_width - left_x_avg) * 0.3
        elif right_x_avg is not None:
            lane_center = right_x_avg - (right_x_avg) * 0.3
        else:
            return 0.0
        
        # Calculate deviation from center (frame center = desired position)
        frame_center = frame_width / 2
        deviation = lane_center - frame_center
        
        # Convert deviation to steering angle (range: -30 to +30 degrees)
        steering_angle = (deviation / frame_width) * 60
        steering_angle = np.clip(steering_angle, -30, 30)
        
        return float(steering_angle)
    
    except Exception as e:
        logger.error(f"Error calculating steering angle: {e}")
        return 0.0


def detect_lane_position(steering_angle: float) -> LanePosition:
    """
    Determine vehicle position in lane based on steering angle.
    
    Args:
        steering_angle: Steering angle in degrees
    
    Returns:
        LanePosition enum
    """
    if abs(steering_angle) < 5:
        return LanePosition.CENTER
    elif steering_angle < -15:
        return LanePosition.RIGHT  # Drifting right
    elif steering_angle > 15:
        return LanePosition.LEFT  # Drifting left
    elif steering_angle < -30 or steering_angle > 30:
        return LanePosition.OFF_ROAD
    else:
        return LanePosition.CENTER


def lane_departure_warning(lane_data: LaneData) -> Tuple[bool, str]:
    """
    Detect lane departure and generate warning.
    
    Args:
        lane_data: Lane detection data
    
    Returns:
        Tuple of (warning_active, warning_message)
    """
    warning_active = False
    warning_msg = ""
    
    if lane_data.lane_position == LanePosition.OFF_ROAD:
        warning_active = True
        warning_msg = "⚠️ WARNING: Vehicle off-road! Correct steering immediately!"
    
    elif lane_data.lane_position == LanePosition.LEFT:
        warning_active = True
        warning_msg = f"⚠️ Lane departure detected left (angle: {lane_data.steering_angle:.1f}°)"
    
    elif lane_data.lane_position == LanePosition.RIGHT:
        warning_active = True
        warning_msg = f"⚠️ Lane departure detected right (angle: {lane_data.steering_angle:.1f}°)"
    
    return warning_active, warning_msg


def process_lane_data(frame, lines: List, frame_width: int, frame_height: int) -> LaneData:
    """
    Process raw lane data and generate navigation instructions.
    
    Args:
        frame: Input frame
        lines: Detected lane lines
        frame_width: Width of frame
        frame_height: Height of frame
    
    Returns:
        LaneData object with steering information
    """
    try:
        # Calculate steering angle
        steering_angle = calculate_steering_angle(lines, frame_width)
        
        # Detect position
        position = detect_lane_position(steering_angle)
        
        # Calculate lane deviation
        frame_center = frame_width / 2
        center_line_x = frame_width / 2
        if len(lines) > 0:
            if len(lines[0]) > 0:
                left_x = np.mean([l[0] for l in lines[0]])
                center_line_x += (left_x - frame_center) * 0.5
            if len(lines[1]) > 0:
                right_x = np.mean([l[0] for l in lines[1]])
                center_line_x += (right_x - frame_center) * 0.5
        
        lane_deviation = center_line_x - frame_center
        
        # Create center line points for visualization
        center_line = [
            (int(center_line_x), frame_height),
            (int(center_line_x), int(frame_height * 0.5))
        ]
        
        # Create left and right line lists from detected lines
        left_line = [(l[0], l[1]) for l in lines[0]] if len(lines) > 0 and len(lines[0]) > 0 else []
        right_line = [(l[0], l[1]) for l in lines[1]] if len(lines) > 1 and len(lines[1]) > 0 else []
        
        lane_data = LaneData(
            left_line=left_line,
            right_line=right_line,
            center_line=center_line,
            lane_position=position,
            steering_angle=steering_angle,
            lane_deviation=lane_deviation,
            confidence=0.85
        )
        
        return lane_data
    
    except Exception as e:
        logger.error(f"Error processing lane data: {e}")
        return LaneData(
            left_line=[],
            right_line=[],
            center_line=[],
            lane_position=LanePosition.UNKNOWN,
            steering_angle=0.0,
            lane_deviation=0.0,
            confidence=0.0
        )


def visualize_lane_assistance(frame, lane_data: LaneData) -> np.ndarray:
    """
    Draw lane assistance overlay on frame.
    
    Args:
        frame: Input frame
        lane_data: Lane detection data
    
    Returns:
        Frame with overlay
    """
    frame_copy = frame.copy()
    
    try:
        # Draw left lane
        if lane_data.left_line:
            pts = np.array(lane_data.left_line, dtype=np.int32)
            cv2.polylines(frame_copy, [pts], False, (255, 0, 0), 3)
        
        # Draw right lane
        if lane_data.right_line:
            pts = np.array(lane_data.right_line, dtype=np.int32)
            cv2.polylines(frame_copy, [pts], False, (255, 0, 0), 3)
        
        # Draw center line (steering guide)
        if lane_data.center_line and len(lane_data.center_line) >= 2:
            pt1 = lane_data.center_line[0]
            pt2 = lane_data.center_line[1]
            
            # Color based on steering angle
            if abs(lane_data.steering_angle) < 5:
                color = (0, 255, 0)  # Green - centered
            elif abs(lane_data.steering_angle) < 15:
                color = (0, 255, 255)  # Yellow - slight drift
            else:
                color = (0, 0, 255)  # Red - danger zone
            
            cv2.line(frame_copy, pt1, pt2, color, 3)
        
        # Draw steering angle
        h, w = frame.shape[:2]
        text = f"Angle: {lane_data.steering_angle:.1f}° | Pos: {lane_data.lane_position.value}"
        cv2.putText(frame_copy, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        # Draw deviation
        text_dev = f"Deviation: {lane_data.lane_deviation:.1f}px"
        cv2.putText(frame_copy, text_dev, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        return frame_copy
    
    except Exception as e:
        logger.error(f"Error visualizing lane assistance: {e}")
        return frame

# Object Detection (using YOLOv3 as example)
def detect_objects(frame, net, output_layers, classes):
    """
    Detect objects in a frame using a pre-trained YOLOv3 network.
    Returns detected objects with bounding boxes and labels.
    """
    height, width = frame.shape[:2]
    blob = cv2.dnn.blobFromImage(frame, 1/255.0, (416, 416), swapRB=True, crop=False)
    net.setInput(blob)
    outputs = net.forward(output_layers)
    boxes, confidences, class_ids = [], [], []
    for output in outputs:
        for detection in output:
            scores = detection[5:]
            class_id = np.argmax(scores)
            confidence = scores[class_id]
            if confidence > 0.5:
                center_x, center_y, w, h = (detection[0:4] * np.array([width, height, width, height])).astype("int")
                x = int(center_x - w / 2)
                y = int(center_y - h / 2)
                boxes.append([x, y, int(w), int(h)])
                confidences.append(float(confidence))
                class_ids.append(class_id)
    indices = cv2.dnn.NMSBoxes(boxes, confidences, 0.5, 0.4)
    detections = []
    for i in indices.flatten():
        x, y, w, h = boxes[i]
        label = str(classes[class_ids[i]])
        detections.append({'box': [x, y, w, h], 'label': label, 'confidence': confidences[i]})
    return detections

# ============ TRAFFIC LIGHT DETECTION & DATA ============

def detect_traffic_lights(frame, net=None, output_layers=None, classes=None) -> List[TrafficLightData]:
    """
    Detect traffic lights in frame and classify their state (red/yellow/green).
    Uses color-based detection combined with optional YOLO for object localization.
    
    Args:
        frame: Input frame from camera
        net: Optional YOLO network for better detection
        output_layers: Optional YOLO output layers
        classes: Optional class list for YOLO
    
    Returns:
        List of TrafficLightData objects
    """
    try:
        traffic_lights = []
        
        # Convert to HSV for better color detection
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        
        # Define color ranges for traffic lights
        # Red lights (two ranges due to HSV wrapping)
        lower_red1 = np.array([0, 100, 100])
        upper_red1 = np.array([10, 255, 255])
        lower_red2 = np.array([170, 100, 100])
        upper_red2 = np.array([180, 255, 255])
        
        # Yellow lights
        lower_yellow = np.array([15, 100, 100])
        upper_yellow = np.array([35, 255, 255])
        
        # Green lights
        lower_green = np.array([40, 100, 100])
        upper_green = np.array([90, 255, 255])
        
        # Create masks
        mask_red = cv2.inRange(hsv, lower_red1, upper_red1) | cv2.inRange(hsv, lower_red2, upper_red2)
        mask_yellow = cv2.inRange(hsv, lower_yellow, upper_yellow)
        mask_green = cv2.inRange(hsv, lower_green, upper_green)
        
        # Apply morphological operations to clean masks
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask_red = cv2.morphologyEx(mask_red, cv2.MORPH_OPEN, kernel)
        mask_yellow = cv2.morphologyEx(mask_yellow, cv2.MORPH_OPEN, kernel)
        mask_green = cv2.morphologyEx(mask_green, cv2.MORPH_OPEN, kernel)
        
        # Detect contours for each color
        frame_height, frame_width = frame.shape[:2]
        
        for mask, state in [(mask_red, TrafficLightState.RED), 
                            (mask_yellow, TrafficLightState.YELLOW),
                            (mask_green, TrafficLightState.GREEN)]:
            
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            
            for contour in contours:
                # Filter by area to avoid noise
                area = cv2.contourArea(contour)
                if area < 100:  # Minimum area threshold
                    continue
                
                # Get bounding box
                x, y, w, h = cv2.boundingRect(contour)
                
                # Filter by aspect ratio (traffic lights are roughly circular/square)
                aspect_ratio = float(w) / h if h > 0 else 0
                if aspect_ratio < 0.5 or aspect_ratio > 2.0:
                    continue
                
                # Calculate distance (approximate using bounding box size)
                # Assuming standard traffic light is ~0.3m wide
                focal_length = frame_width  # Approximate focal length
                known_width = 0.3  # meters
                distance = (known_width * focal_length) / w if w > 0 else None
                
                # Calculate confidence based on color intensity
                color_intensity = np.sum(mask[y:y+h, x:x+w]) / (w * h * 255.0)
                confidence = min(color_intensity, 1.0)
                
                # Create traffic light data
                traffic_light = TrafficLightData(
                    state=state,
                    confidence=float(confidence),
                    x=int(x),
                    y=int(y),
                    width=int(w),
                    height=int(h),
                    distance_m=float(distance) if distance else None
                )
                
                traffic_lights.append(traffic_light)
        
        return traffic_lights
    
    except Exception as e:
        logger.error(f"Error detecting traffic lights: {e}")
        return []


def predict_traffic_light_change(traffic_lights: List[TrafficLightData]) -> Dict:
    """
    Predict when traffic light might change based on state and timing.
    
    Args:
        traffic_lights: List of detected traffic light data
    
    Returns:
        Dictionary with predictions
    """
    try:
        predictions = {
            'current_lights': [],
            'recommendations': [],
            'estimated_change_time': None,
            'safety_status': 'OK'
        }
        
        if not traffic_lights:
            predictions['safety_status'] = 'NO_LIGHTS_DETECTED'
            return predictions
        
        for light in traffic_lights:
            light_info = light.to_dict()
            predictions['current_lights'].append(light_info)
            
            # Standard timing patterns
            if light.state == TrafficLightState.RED:
                predictions['safety_status'] = 'STOP'
                predictions['recommendations'].append('STOP - Red light')
                predictions['estimated_change_time'] = 30  # Typical red light duration
                
            elif light.state == TrafficLightState.YELLOW:
                predictions['safety_status'] = 'CAUTION'
                predictions['recommendations'].append('PREPARE_TO_STOP - Yellow light')
                predictions['estimated_change_time'] = 3  # Typical yellow light duration
                
            elif light.state == TrafficLightState.GREEN:
                predictions['safety_status'] = 'GO'
                predictions['recommendations'].append('PROCEED - Green light')
                predictions['estimated_change_time'] = 25  # Typical green light duration
            
            # Add distance-based recommendations
            if light.distance_m and light.distance_m < 50:
                predictions['recommendations'].append(f'TRAFFIC_LIGHT_AHEAD ({light.distance_m:.1f}m)')
        
        return predictions
    
    except Exception as e:
        logger.error(f"Error predicting traffic light change: {e}")
        return {'error': str(e)}


def visualize_traffic_lights(frame, traffic_lights: List[TrafficLightData]) -> np.ndarray:
    """
    Draw traffic light detections and status on frame.
    
    Args:
        frame: Input frame
        traffic_lights: List of detected traffic lights
    
    Returns:
        Frame with overlays
    """
    frame_copy = frame.copy()
    
    try:
        # Color mapping for visualization
        color_map = {
            TrafficLightState.RED: (0, 0, 255),      # Blue in BGR
            TrafficLightState.YELLOW: (0, 255, 255), # Cyan in BGR
            TrafficLightState.GREEN: (0, 255, 0),    # Green in BGR
            TrafficLightState.UNKNOWN: (128, 128, 128) # Gray
        }
        
        for i, light in enumerate(traffic_lights):
            color = color_map.get(light.state, (128, 128, 128))
            
            # Draw bounding box
            cv2.rectangle(
                frame_copy,
                (light.x, light.y),
                (light.x + light.width, light.y + light.height),
                color, 2
            )
            
            # Draw traffic light state
            state_text = f"{light.state.value.upper()}"
            cv2.putText(
                frame_copy,
                state_text,
                (light.x, light.y - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                color,
                2
            )
            
            # Draw confidence
            conf_text = f"Conf: {light.confidence:.2f}"
            cv2.putText(
                frame_copy,
                conf_text,
                (light.x, light.y + light.height + 20),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                color,
                1
            )
            
            # Draw distance if available
            if light.distance_m:
                dist_text = f"{light.distance_m:.1f}m"
                cv2.putText(
                    frame_copy,
                    dist_text,
                    (light.x, light.y + light.height + 40),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    color,
                    1
                )
        
        # Draw summary at top
        if traffic_lights:
            summary = f"Traffic Lights Detected: {len(traffic_lights)} | "
            summary += " | ".join([f"{tl.state.value}" for tl in traffic_lights])
            cv2.putText(
                frame_copy,
                summary,
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (255, 255, 255),
                2
            )
        
        return frame_copy
    
    except Exception as e:
        logger.error(f"Error visualizing traffic lights: {e}")
        return frame


def store_traffic_light_data(traffic_lights: List[TrafficLightData], location_lat: float, 
                             location_lon: float) -> Dict:
    """
    Store traffic light data for mapping and navigation services.
    
    Args:
        traffic_lights: List of detected traffic lights
        location_lat: Current latitude
        location_lon: Current longitude
    
    Returns:
        Dictionary with stored data
    """
    try:
        data_record = {
            'timestamp': datetime.now().isoformat(),
            'location': {
                'latitude': float(location_lat),
                'longitude': float(location_lon)
            },
            'traffic_lights': [tl.to_dict() for tl in traffic_lights],
            'count': len(traffic_lights)
        }
        
        return data_record
    
    except Exception as e:
        logger.error(f"Error storing traffic light data: {e}")
        return {'error': str(e)}
def detect_lanes(frame):
    """
    Detect lanes in the input frame using simple color thresholding and Hough Transform.
    Returns a frame with lane lines drawn.
    """
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    edges = cv2.Canny(blur, 50, 150)
    height = frame.shape[0]
    mask = np.zeros_like(edges)
    polygon = np.array([[
        (0, height),
        (frame.shape[1], height),
        (frame.shape[1], int(height*0.6)),
        (0, int(height*0.6)),
    ]], np.int32)
    cv2.fillPoly(mask, polygon, 255)
    cropped_edges = cv2.bitwise_and(edges, mask)
    lines = cv2.HoughLinesP(cropped_edges, 1, np.pi/180, threshold=50, minLineLength=100, maxLineGap=50)
    line_image = np.zeros_like(frame)
    if lines is not None:
        for line in lines:
            x1, y1, x2, y2 = line[0]
            cv2.line(line_image, (x1, y1), (x2, y2), (0, 255, 0), 5)
    lanes_detected = cv2.addWeighted(frame, 0.8, line_image, 1, 1)
    return lanes_detected

# Example usage
if __name__ == "__main__":
    # Load YOLOv3 weights and config (optional for traffic light detection)
    try:
        net = cv2.dnn.readNet("yolov3.weights", "yolov3.cfg")
        with open("coco.names", "r") as f:
            classes = [line.strip() for line in f.readlines()]
        layer_names = net.getLayerNames()
        output_layers = [layer_names[i - 1] for i in net.getUnconnectedOutLayers()]
    except:
        logger.warning("YOLO weights not found - using color-based detection only")
        net = None
        output_layers = None
        classes = None

    cap = cv2.VideoCapture('input_video.mp4')  # Or 0 for webcam
    
    # Simulated location (in real app, get from GPS)
    current_lat = 21.028
    current_lon = 105.853
    
    frame_count = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        
        frame_count += 1
        h, w = frame.shape[:2]
        
        # ============ LANE ASSISTANCE ============
        lines, lane_confidence = detect_lanes_advanced(frame)
        lane_data = process_lane_data(frame, lines, w, h)
        
        # Draw lane assistance
        frame = visualize_lane_assistance(frame, lane_data)
        
        # Check for lane departure
        warning_active, warning_msg = lane_departure_warning(lane_data)
        if warning_active:
            logger.warning(warning_msg)
            # Draw warning on frame
            cv2.putText(frame, warning_msg, (10, h - 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
        
        # ============ TRAFFIC LIGHT DETECTION ============
        traffic_lights = detect_traffic_lights(frame, net, output_layers, classes)
        
        # Draw traffic lights
        frame = visualize_traffic_lights(frame, traffic_lights)
        
        # Get traffic light predictions
        predictions = predict_traffic_light_change(traffic_lights)
        
        # Store traffic light data
        if traffic_lights:
            stored_data = store_traffic_light_data(traffic_lights, current_lat, current_lon)
            logger.info(f"Traffic lights stored: {stored_data['count']} lights detected")
            # In real app, send this to backend/database
        
        # ============ OBJECT DETECTION ============
        if net and output_layers and classes:
            detections = detect_objects(frame, net, output_layers, classes)
            for det in detections:
                x, y, w_det, h_det = det['box']
                label = det['label']
                cv2.rectangle(frame, (x, y), (x + w_det, y + h_det), (255, 0, 0), 2)
                cv2.putText(frame, label, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
        
        # ============ ADAPTIVE SPEED ============
        speed = 80  # km/h
        distance = calculate_safe_distance(speed, unit='kmh')
        
        # Draw speed and distance info
        speed_text = f"Speed: {speed} km/h | Safe Distance: {distance:.1f}m"
        cv2.putText(frame, speed_text, (10, h - 50), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw navigation suggestions
        nav_text = f"Lane Pos: {lane_data.lane_position.value} | Steering: {lane_data.steering_angle:.1f}°"
        cv2.putText(frame, nav_text, (10, h - 80), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw traffic light status
        if predictions['current_lights']:
            status_text = f"Traffic Light Status: {predictions['safety_status']}"
            status_color = {
                'STOP': (0, 0, 255),
                'CAUTION': (0, 255, 255),
                'GO': (0, 255, 0),
                'OK': (255, 255, 255)
            }
            color = status_color.get(predictions['safety_status'], (255, 255, 255))
            cv2.putText(frame, status_text, (10, h - 110), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
        
        # Display frame
        cv2.imshow("Advanced Driver Assistance System", frame)
        
        # Print periodic debug info
        if frame_count % 30 == 0:
            logger.info(f"Frame {frame_count}: Lane confidence={lane_confidence:.2f}, "
                       f"Traffic lights={len(traffic_lights)}, "
                       f"Lane pos={lane_data.lane_position.value}, "
                       f"Steering={lane_data.steering_angle:.1f}°")
        
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
    
    cap.release()
    cv2.destroyAllWindows()
    logger.info("Driver assistance system closed")