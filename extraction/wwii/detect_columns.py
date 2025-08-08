#!/usr/bin/env python3
"""
Column boundary detection for WWII casualty images.

Detects outer text margins and internal column dividers in WWII casualty pages,
accounting for page skew. Identifies four key vertical boundaries:
- Left outer: text edge minus margin
- Left internal: leftmost column divider  
- Right internal: rightmost column divider
- Right outer: text edge plus margin

This is a critical component of the OCR pipeline, as it enables proper
column-wise text extraction from the scanned casualty lists.
"""

import cv2
import numpy as np
import math
import logging
from pathlib import Path
from PIL import Image
from typing import Tuple, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class ColumnDetector:
    """Detects column boundaries in WWII casualty images."""
    
    def __init__(self, margin: int = 8):
        """
        Initialize the column detector.
        
        Args:
            margin: Pixel margin to add around detected text boundaries
        """
        self.margin = margin
        
    def load_image(self, image_path: str) -> np.ndarray:
        """
        Load image and convert to BGR format.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Image in BGR format
        """
        try:
            pil_image = Image.open(image_path)
            if pil_image.mode != "RGB":
                pil_image = pil_image.convert("RGB")
            return cv2.cvtColor(np.array(pil_image), cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.error(f"Failed to load image {image_path}: {e}")
            raise
    
    def create_vertical_mask(self, gray: np.ndarray) -> np.ndarray:
        """
        Create mask highlighting vertical structures (column dividers).
        
        Args:
            gray: Grayscale image
            
        Returns:
            Binary mask with vertical structures
        """
        h = gray.shape[0]
        
        # Adaptive threshold to handle varying lighting
        threshold = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY, 15, 5
        )
        
        # Invert to make text white
        inverted = cv2.bitwise_not(threshold)
        
        # Vertical kernel to emphasize vertical lines
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, h // 30))
        mask = cv2.morphologyEx(inverted, cv2.MORPH_OPEN, kernel, iterations=1)
        
        return mask
    
    def find_internal_dividers(self, mask: np.ndarray) -> List[int]:
        """
        Find internal column dividers from the vertical mask.
        
        Args:
            mask: Binary mask with vertical structures
            
        Returns:
            X-coordinates of column dividers (leftmost and rightmost)
        """
        h, w = mask.shape
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        divider_positions = []
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            area = cv2.contourArea(contour)
            
            # Filter for vertical lines (tall and thin)
            if height < h * 0.15 or width == 0 or height / width < 5 or area < 50:
                continue
                
            # Get center X position
            center_x = x + width // 2
            
            # Ignore edges
            if 30 < center_x < w - 30:
                divider_positions.append(center_x)
        
        # Sort and return leftmost and rightmost
        divider_positions = sorted(divider_positions)
        if len(divider_positions) >= 2:
            return [divider_positions[0], divider_positions[-1]]
        return divider_positions
    
    def find_outer_bounds(self, gray: np.ndarray) -> Tuple[int, int]:
        """
        Find outer boundaries of text content.
        
        Args:
            gray: Grayscale image
            
        Returns:
            Tuple of (left_bound, right_bound)
        """
        h, w = gray.shape
        
        # Binary threshold
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        binary_inv = cv2.bitwise_not(binary)
        
        # Find text regions via column sums
        col_sums = np.sum(binary_inv, axis=0) / 255
        text_cols = np.where(col_sums > 10)[0]
        
        if len(text_cols) > 0:
            left_edge = text_cols[0]
            right_edge = text_cols[-1]
        else:
            # Fallback to contours
            contours, _ = cv2.findContours(binary_inv, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            x_positions = []
            for contour in contours:
                x, y, width, height = cv2.boundingRect(contour)
                if width > 3 and height > 3:
                    x_positions.extend([x, x + width])
            
            if not x_positions:
                return self.margin, w - self.margin - 1
            
            left_edge, right_edge = min(x_positions), max(x_positions)
        
        # Add margin
        left_bound = max(0, left_edge - self.margin)
        right_bound = min(w - 1, right_edge + self.margin)
        
        return left_bound, right_bound
    
    def estimate_skew(self, mask: np.ndarray) -> float:
        """
        Estimate page skew angle using Hough transform.
        
        Args:
            mask: Binary mask with vertical structures
            
        Returns:
            Skew angle in degrees
        """
        edges = cv2.Canny(mask, 30, 100)
        h, _ = mask.shape
        
        # Detect lines
        lines = cv2.HoughLinesP(
            edges, 1, np.pi / 180, 80,
            minLineLength=h // 3, maxLineGap=h // 8
        )
        
        if lines is None:
            return 0.0
        
        # Calculate angles from vertical
        angles = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            dy, dx = y2 - y1, x2 - x1
            
            if dy == 0:
                continue
                
            angle = math.degrees(math.atan(dx / dy))
            if abs(angle) < 10:  # Reasonable skew range
                angles.append(angle)
        
        return float(np.median(angles)) if angles else 0.0
    
    def detect_boundaries(self, image_path: str) -> Optional[dict]:
        """
        Detect all column boundaries in the image.
        
        Args:
            image_path: Path to the image file
            
        Returns:
            Dictionary with boundary information or None if detection fails
        """
        # Load and process image
        image = self.load_image(image_path)
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Create vertical mask
        mask = self.create_vertical_mask(gray)
        
        # Find internal dividers
        internal_dividers = self.find_internal_dividers(mask)
        if len(internal_dividers) < 2:
            logger.warning(f"Could not find two internal dividers in {image_path}")
            # Continue with outer bounds only
            internal_dividers = []
        
        # Find outer bounds
        left_outer, right_outer = self.find_outer_bounds(gray)
        
        # Estimate skew
        skew_angle = self.estimate_skew(mask)
        
        # Compile results
        result = {
            'image_path': str(image_path),
            'image_shape': image.shape,
            'left_outer': left_outer,
            'right_outer': right_outer,
            'internal_dividers': internal_dividers,
            'skew_angle': skew_angle,
            'columns': []
        }
        
        # Define column regions
        if len(internal_dividers) >= 2:
            result['columns'] = [
                {'index': 0, 'left': left_outer, 'right': internal_dividers[0]},
                {'index': 1, 'left': internal_dividers[0], 'right': internal_dividers[1]},
                {'index': 2, 'left': internal_dividers[1], 'right': right_outer}
            ]
        else:
            # Single column fallback
            result['columns'] = [
                {'index': 0, 'left': left_outer, 'right': right_outer}
            ]
        
        logger.info(f"Detected {len(result['columns'])} columns with skew {skew_angle:.2f}°")
        
        return result
    
    def draw_boundaries(self, image: np.ndarray, boundaries: dict, 
                        output_path: Optional[str] = None) -> np.ndarray:
        """
        Draw detected boundaries on the image.
        
        Args:
            image: Original image
            boundaries: Boundary detection results
            output_path: Optional path to save the output
            
        Returns:
            Image with boundaries drawn
        """
        output = image.copy()
        h = image.shape[0]
        skew_rad = math.radians(boundaries['skew_angle'])
        
        def draw_skewed_line(img, x_center, color, thickness=3):
            """Draw a skewed vertical line."""
            dx = (h / 2) * math.tan(skew_rad)
            pt1 = (int(round(x_center - dx)), 0)
            pt2 = (int(round(x_center + dx)), h - 1)
            cv2.line(img, pt1, pt2, color, thickness)
        
        # Draw outer boundaries (red)
        draw_skewed_line(output, boundaries['left_outer'], (0, 0, 255), 4)
        draw_skewed_line(output, boundaries['right_outer'], (0, 0, 255), 4)
        
        # Draw internal dividers if present
        if boundaries['internal_dividers']:
            # Left internal (cyan)
            draw_skewed_line(output, boundaries['internal_dividers'][0], (255, 255, 0), 3)
            # Right internal (blue) 
            if len(boundaries['internal_dividers']) > 1:
                draw_skewed_line(output, boundaries['internal_dividers'][1], (255, 0, 0), 3)
        
        # Add legend
        cv2.putText(output, f"Skew: {boundaries['skew_angle']:.2f} deg", 
                   (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(output, f"Columns: {len(boundaries['columns'])}", 
                   (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        
        if output_path:
            cv2.imwrite(output_path, output)
            logger.info(f"Saved boundary visualization to {output_path}")
        
        return output


def main():
    """Example usage of the ColumnDetector."""
    # Example image path
    test_image = Path("/home/lindellca/Projects/IDPFs/WWII_Casualties_Images/Army_and_Air_Force/Alabama/001_Autauga_Baldwin_Barbour_Bibb_and_Blount.gif")
    
    if not test_image.exists():
        logger.error(f"Test image not found: {test_image}")
        return
    
    # Initialize detector
    detector = ColumnDetector(margin=8)
    
    # Detect boundaries
    boundaries = detector.detect_boundaries(str(test_image))
    
    if boundaries:
        # Load image for visualization
        image = detector.load_image(str(test_image))
        
        # Draw boundaries
        output_path = "column_boundaries_detected.png"
        detector.draw_boundaries(image, boundaries, output_path)
        
        # Print results
        print("\nDetection Results:")
        print(f"  Skew angle: {boundaries['skew_angle']:.3f}°")
        print(f"  Outer bounds: [{boundaries['left_outer']}, {boundaries['right_outer']}]")
        print(f"  Internal dividers: {boundaries['internal_dividers']}")
        print(f"  Columns detected: {len(boundaries['columns'])}")
        for col in boundaries['columns']:
            print(f"    Column {col['index']}: [{col['left']}, {col['right']}]")


if __name__ == "__main__":
    main()