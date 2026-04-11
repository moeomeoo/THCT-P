import cv2
import easyocr
from ultralytics import YOLO
import re

class PlateFormatter:
    """chuẩn hóa và sửa lỗi"""
    TO_NUM = {'D': '0', 'Z': '2', 'S': '5', 'G': '6', 'B': '8', 'T': '1', 'A': '4', 'Y' : '9'}
    TO_CHAR = {'0': 'D', '2': 'Z', '5': 'S', '6': 'G', '8': 'B', '1': 'T', '4': 'A', '9' : 'Y'}

    @staticmethod
    def correct_format(text):
        text = re.sub(r'[^A-Z0-9]', '', text.upper())
        if len(text) < 7:
            return text

        res = list(text)
        match = re.search(r'([A-Z0-9]{2}[A-Z]{1}[A-Z0-9]{4,6})', "".join(res))
        if match:
            res = list(match.group(1))

        for i in range(min(2, len(res))):
            if res[i] in PlateFormatter.TO_NUM: 
                res[i] = PlateFormatter.TO_NUM[res[i]]

        if len(res) > 2 and res[2] in PlateFormatter.TO_CHAR:
            res[2] = PlateFormatter.TO_CHAR[res[2]]

        for i in range(3, len(res)):
            if res[i] in PlateFormatter.TO_NUM:
                res[i] = PlateFormatter.TO_NUM[res[i]]

        return "".join(res)

class PlateRecognizer:
    """detect & read."""
    def __init__(self, yolo_weights_path):
        self.model = YOLO(yolo_weights_path)
        self.reader = easyocr.Reader(['en'], gpu=True)
        
    def preprocess_image(self, plate_crop):
        plate_padded = cv2.copyMakeBorder(plate_crop, 15, 15, 15, 15, cv2.BORDER_REPLICATE)
        gray = cv2.cvtColor(plate_padded, cv2.COLOR_BGR2GRAY)
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(4, 4))
        return clahe.apply(gray)

    def extract_text_from_detections(self, detections):
        if not detections:
            return ""
            
        boxes = []
        heights = [det[0][2][1] - det[0][0][1] for det in detections]
        max_height = max(heights) if heights else 0
        
        for det in detections:
            pts = det[0]
            y_coords = [p[1] for p in pts]
            x_coords = [p[0] for p in pts]
            
            center_y = sum(y_coords) / 4
            min_x = min(x_coords)
            height = max(y_coords) - min(y_coords)
            
            if height < max_height * 0.4:
                continue
            boxes.append({'det': det, 'center_y': center_y, 'min_x': min_x, 'height': height})
        
        if not boxes: 
            return ""

        boxes.sort(key=lambda b: b['center_y'])
        lines = []
        current_line = [boxes[0]]
        
        for b in boxes[1:]:
            y_diff = abs(b['center_y'] - current_line[0]['center_y'])
            avg_height = sum(curr['height'] for curr in current_line) / len(current_line)
            
            if y_diff < avg_height * 0.5:
                current_line.append(b)
            else:
                lines.append(current_line)
                current_line = [b]
        lines.append(current_line)
        
        sorted_detections = []
        for line in lines:
            line.sort(key=lambda b: b['min_x'])
            sorted_detections.extend([b['det'] for b in line])
        
        return "".join([det[1] for det in sorted_detections])

    def process_image(self, image, conf_thresh=0.3):
        results = self.model(image, conf=conf_thresh)[0]
        detected_plates = []
        boxes_data = results.boxes.data.tolist() 

        if len(boxes_data) == 0:
            return detected_plates 

        for box in boxes_data:
            x1, y1, x2, y2, score, class_id = map(int, box[:6])
            plate_crop = image[y1:y2, x1:x2]
            
            if plate_crop.size == 0: 
                continue

            processed_crop = self.preprocess_image(plate_crop)
            
            ocr_detections = self.reader.readtext(
                processed_crop, 
                allowlist='0123456789ABCDEFGHKLMNPSTUVXYZ-.',
                mag_ratio=2.5,
                text_threshold=0.6,
                link_threshold=0.3,
                min_size=15
            )

            raw_text = self.extract_text_from_detections(ocr_detections)
            
            if raw_text:
                final_text = PlateFormatter.correct_format(raw_text)
                detected_plates.append({
                    'box': (x1, y1, x2, y2), 
                    'text': final_text, 
                    'status': 'SUCCESS'
                })
            else:
                detected_plates.append({
                    'box': (x1, y1, x2, y2), 
                    'text': None, 
                    'status': 'NO_TEXT'
                })

        return detected_plates