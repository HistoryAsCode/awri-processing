#!/usr/bin/env python3
"""
Row detection for WWII casualty images within detected columns.

Handles the specific challenge of 5-line casualty groups where OCR often
merges rows. Uses OCR word positions to detect individual rows and identifies
when rows have been incorrectly merged by the OCR engine.

This is critical for accurate data extraction as each casualty record spans
multiple lines in a specific pattern.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from collections import defaultdict

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class RowDetector:
    """Detects rows within columns using OCR word positions."""
    
    def __init__(self, tolerance: int = 5):
        """
        Initialize the row detector.
        
        Args:
            tolerance: Vertical tolerance in pixels for grouping words into rows
        """
        self.tolerance = tolerance
        
    def load_ocr_data(self, ocr_path: str) -> List[Dict]:
        """
        Load OCR data from Azure JSON output.
        
        Args:
            ocr_path: Path to the OCR JSON file
            
        Returns:
            List of word dictionaries with position and confidence info
        """
        if not Path(ocr_path).exists():
            logger.warning(f"OCR file not found: {ocr_path}")
            return []
        
        try:
            with open(ocr_path, 'r') as f:
                data = json.load(f)
        except Exception as e:
            logger.error(f"Failed to load OCR data: {e}")
            return []
        
        words = []
        
        # Parse Azure OCR format
        if 'pages' in data and len(data['pages']) > 0:
            for word in data['pages'][0].get('words', []):
                content = word.get('content', '').strip()
                if not content:
                    continue
                
                polygon = word.get('polygon', [])
                if len(polygon) < 8:
                    continue
                
                # Extract bounding box from polygon
                x_min = min(polygon[0], polygon[6])
                x_max = max(polygon[2], polygon[4])
                y_min = min(polygon[1], polygon[3])
                y_max = max(polygon[5], polygon[7])
                y_center = (y_min + y_max) / 2
                
                words.append({
                    'content': content,
                    'x': x_min,
                    'y': y_min,
                    'x_end': x_max,
                    'y_end': y_max,
                    'y_center': y_center,
                    'confidence': word.get('confidence', 0.5)
                })
        
        logger.info(f"Loaded {len(words)} words from OCR data")
        return words
    
    def detect_rows_in_column(self, words: List[Dict], 
                             col_left: int, col_right: int) -> List[Dict]:
        """
        Group words into rows within a specific column.
        
        Args:
            words: List of OCR word dictionaries
            col_left: Left boundary of column
            col_right: Right boundary of column
            
        Returns:
            List of row dictionaries with word groups
        """
        # Filter words within column boundaries
        column_words = []
        for word in words:
            word_center_x = (word['x'] + word['x_end']) / 2
            if col_left <= word_center_x <= col_right:
                column_words.append(word)
        
        if not column_words:
            return []
        
        # Sort by vertical position
        column_words.sort(key=lambda w: w['y_center'])
        
        # Group into rows
        rows = []
        current_row_y = None
        current_row_words = []
        
        for word in column_words:
            if current_row_y is None:
                # Start first row
                current_row_y = word['y_center']
                current_row_words = [word]
            elif abs(word['y_center'] - current_row_y) <= self.tolerance:
                # Add to current row
                current_row_words.append(word)
                # Update row center as average
                current_row_y = sum(w['y_center'] for w in current_row_words) / len(current_row_words)
            else:
                # Start new row
                if current_row_words:
                    rows.append(self._create_row_dict(current_row_words, current_row_y))
                current_row_y = word['y_center']
                current_row_words = [word]
        
        # Add final row
        if current_row_words:
            rows.append(self._create_row_dict(current_row_words, current_row_y))
        
        return rows
    
    def _create_row_dict(self, words: List[Dict], y_center: float) -> Dict:
        """Create a row dictionary from word list."""
        return {
            'y': y_center,
            'words': words,
            'left_x': min(w['x'] for w in words),
            'right_x': max(w['x_end'] for w in words),
            'text': ' '.join(w['content'] for w in words),
            'avg_confidence': sum(w['confidence'] for w in words) / len(words),
            'synthetic': False
        }
    
    def detect_5line_groups(self, rows: List[Dict]) -> List[Tuple[int, int]]:
        """
        Identify 5-line casualty groups based on spacing patterns.
        
        WWII casualty lists typically have records in 5-line groups with
        consistent spacing within groups and larger gaps between groups.
        
        Args:
            rows: List of detected rows
            
        Returns:
            List of (start_index, end_index) tuples for 5-line groups
        """
        if len(rows) < 5:
            return []
        
        groups = []
        i = 0
        
        while i < len(rows) - 4:
            # Check if next 5 rows form a group
            group_spacings = []
            for j in range(i, min(i + 4, len(rows) - 1)):
                spacing = rows[j + 1]['y'] - rows[j]['y']
                group_spacings.append(spacing)
            
            if group_spacings:
                avg_spacing = sum(group_spacings) / len(group_spacings)
                # Check for consistent spacing within group
                is_consistent = all(abs(s - avg_spacing) < 5 for s in group_spacings)
                
                # Check for larger gap after group
                if i + 5 < len(rows):
                    gap_after = rows[i + 5]['y'] - rows[i + 4]['y']
                    if is_consistent and gap_after > avg_spacing * 1.5:
                        groups.append((i, i + 5))
                        i += 5
                        continue
                elif is_consistent:
                    # Last group might not have gap after
                    groups.append((i, i + 5))
                    i += 5
                    continue
            
            i += 1
        
        logger.info(f"Detected {len(groups)} 5-line groups")
        return groups
    
    def fix_merged_rows(self, rows: List[Dict], column_words: List[Dict],
                       col_left: int, col_right: int) -> List[Dict]:
        """
        Fix OCR issues where rows have been merged, especially in 5-line groups.
        
        Args:
            rows: Initial row detection
            column_words: All words in the column
            col_left: Left column boundary
            col_right: Right column boundary
            
        Returns:
            Corrected list of rows with synthetic rows added where needed
        """
        if len(rows) < 3:
            return rows
        
        # Calculate typical row spacing
        spacings = []
        for i in range(len(rows) - 1):
            spacing = rows[i + 1]['y'] - rows[i]['y']
            if 10 < spacing < 30:  # Reasonable range
                spacings.append(spacing)
        
        if not spacings:
            return rows
        
        typical_spacing = sum(spacings) / len(spacings)
        
        # Check for merged rows (gaps that are too small)
        corrected_rows = []
        for i, row in enumerate(rows):
            corrected_rows.append(row)
            
            # Check gap to next row
            if i < len(rows) - 1:
                gap = rows[i + 1]['y'] - row['y']
                
                # If gap is suspiciously small, might be merged rows
                if gap < typical_spacing * 0.7:
                    # Analyze word Y positions to detect merging
                    row_words = row['words']
                    if self._has_multiple_y_clusters(row_words):
                        logger.info(f"Detected merged rows at Y={row['y']:.0f}")
                        # Add synthetic row
                        synthetic_y = row['y'] + typical_spacing / 2
                        synthetic_row = {
                            'y': synthetic_y,
                            'words': [],
                            'left_x': col_left + 10,
                            'right_x': col_right - 10,
                            'text': '[MERGED ROW - NEEDS REVIEW]',
                            'avg_confidence': 0.0,
                            'synthetic': True
                        }
                        corrected_rows.append(synthetic_row)
        
        return sorted(corrected_rows, key=lambda r: r['y'])
    
    def _has_multiple_y_clusters(self, words: List[Dict], threshold: float = 5) -> bool:
        """Check if words have multiple distinct Y-position clusters."""
        if len(words) < 2:
            return False
        
        # Cluster words by Y position
        clusters = []
        for word in sorted(words, key=lambda w: w['y_center']):
            added = False
            for cluster in clusters:
                if abs(word['y_center'] - cluster['center']) < threshold:
                    cluster['words'].append(word)
                    cluster['center'] = sum(w['y_center'] for w in cluster['words']) / len(cluster['words'])
                    added = True
                    break
            
            if not added:
                clusters.append({
                    'center': word['y_center'],
                    'words': [word]
                })
        
        return len(clusters) > 1
    
    def detect_all_rows(self, ocr_path: str, columns: List[Dict]) -> Dict:
        """
        Detect all rows across all columns in the image.
        
        Args:
            ocr_path: Path to OCR JSON file
            columns: List of column boundary dictionaries
            
        Returns:
            Dictionary with row detection results for each column
        """
        # Load OCR data
        words = self.load_ocr_data(ocr_path)
        if not words:
            return {'columns': [], 'total_rows': 0}
        
        results = {
            'ocr_path': ocr_path,
            'total_words': len(words),
            'columns': [],
            'total_rows': 0,
            'total_synthetic': 0
        }
        
        # Process each column
        for col_info in columns:
            col_left = col_info['left']
            col_right = col_info['right']
            col_index = col_info.get('index', 0)
            
            # Detect rows
            rows = self.detect_rows_in_column(words, col_left, col_right)
            
            # Fix merged rows
            column_words = [w for w in words 
                          if col_left <= (w['x'] + w['x_end'])/2 <= col_right]
            rows = self.fix_merged_rows(rows, column_words, col_left, col_right)
            
            # Detect 5-line groups
            groups = self.detect_5line_groups(rows)
            
            # Count synthetic rows
            real_rows = [r for r in rows if not r.get('synthetic', False)]
            synthetic_rows = [r for r in rows if r.get('synthetic', False)]
            
            column_result = {
                'index': col_index,
                'boundaries': {'left': col_left, 'right': col_right},
                'total_rows': len(rows),
                'real_rows': len(real_rows),
                'synthetic_rows': len(synthetic_rows),
                'five_line_groups': len(groups),
                'rows': rows
            }
            
            results['columns'].append(column_result)
            results['total_rows'] += len(rows)
            results['total_synthetic'] += len(synthetic_rows)
            
            logger.info(f"Column {col_index}: {len(real_rows)} real rows, "
                       f"{len(synthetic_rows)} synthetic rows, "
                       f"{len(groups)} 5-line groups")
        
        return results


def main():
    """Example usage of the RowDetector."""
    # Example paths
    ocr_path = Path("/home/lindellca/Projects/IDPFs/WWII_Casualties_OCR/Army_and_Air_Force/Alabama/001_Autauga_Baldwin_Barbour_Bibb_and_Blount.json")
    
    # Example column boundaries (would come from detect_columns.py)
    columns = [
        {'index': 0, 'left': 50, 'right': 350},
        {'index': 1, 'left': 350, 'right': 650},
        {'index': 2, 'left': 650, 'right': 950}
    ]
    
    if not ocr_path.exists():
        logger.error(f"OCR file not found: {ocr_path}")
        return
    
    # Initialize detector
    detector = RowDetector(tolerance=5)
    
    # Detect rows
    results = detector.detect_all_rows(str(ocr_path), columns)
    
    # Print summary
    print("\nRow Detection Results:")
    print(f"  Total words: {results['total_words']}")
    print(f"  Total rows: {results['total_rows']}")
    print(f"  Synthetic rows: {results['total_synthetic']}")
    
    for col in results['columns']:
        print(f"\n  Column {col['index']}:")
        print(f"    Real rows: {col['real_rows']}")
        print(f"    Synthetic rows: {col['synthetic_rows']}")
        print(f"    5-line groups: {col['five_line_groups']}")


if __name__ == "__main__":
    main()