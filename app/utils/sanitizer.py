import re

def sanitize_input(text: str) -> str:
    """
    Normalizes the input string:
    - UPPERCASE
    - Remove spaces, dashes, dots, slashes.
    """
    if not text:
        return ""
    # Convert to uppercase
    text = text.upper()
    # Remove unwanted characters
    text = re.sub(r'[\s\.\-\/]', '', text)
    return text

def detect_input_type(sanitized_text: str) -> str:
    """
    Detects the type of input using regex:
    1. VIN Global
    2. Spanish Modern Plate (4 numbers, 3 letters)
    3. Spanish Old Plate (1-2 letters, 4 numbers, 0-2 letters)
    """
    # VIN Global: 17 characters (excluding I, O, Q)
    vin_regex = r'^[A-HJ-NPR-Z0-9]{17}$'
    # Spanish Modern: 1234BBB (4 digits + 3 letters)
    modern_plate_regex = r'^\d{4}[A-Z]{3}$'
    # Spanish Old: M1234AB or MA1234AB
    old_plate_regex = r'^[A-Z]{1,2}\d{4}[A-Z]{0,2}$'

    if re.match(vin_regex, sanitized_text):
        return "VIN"
    if re.match(modern_plate_regex, sanitized_text):
        return "PLATE_MODERN"
    if re.match(old_plate_regex, sanitized_text):
        return "PLATE_OLD"
    
    return "UNKNOWN"
