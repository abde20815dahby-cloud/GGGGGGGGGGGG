"""
OCR Engine with PaddleOCR and Tesseract for Arabic/French document processing.
"""
import sys
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
import re, logging, cv2, numpy as np, pytesseract, torch, os, fitz
from PIL import Image, ImageEnhance
from collections import Counter
from paddleocr import PaddleOCR
from config import TESSERACT_CMD, TESSDATA_PREFIX, TESS_CONFIG

pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
os.environ['TESSDATA_PREFIX'] = TESSDATA_PREFIX

def initialize_paddle_ocr():
    logging.getLogger("ppocr").setLevel(logging.ERROR)
    # Disable auto-angle to force our manual 4-way rotation
    try: return PaddleOCR(lang='ar', use_angle_cls=False)
    except: return PaddleOCR(use_angle_cls=False)

paddle_engine = initialize_paddle_ocr()

def clean_moroccan_cin(raw_cin):
    try:
        raw_cin = re.sub(r'[\s\-\._]', '', raw_cin.upper())
        if not raw_cin: return ""
        if len(raw_cin) > 4:
            if raw_cin[0] in ['8', '6', '7', 'B', '0', 'O'] and raw_cin[1].isalpha() and (len(raw_cin) < 3 or not raw_cin[2].isalpha()):
                raw_cin = raw_cin[1:]
        if raw_cin.isdigit() and raw_cin[0] in ['6', '7', '8']: raw_cin = 'F' + raw_cin[1:]
        match = re.match(r'^([A-Z]{1,2})(.*)$', raw_cin)
        if not match: return raw_cin
        letters, rest = match.group(1), match.group(2)
        replacements = {'O':'0', 'D':'0', 'U':'0', 'Q':'0', 'C':'0', 'I':'1', 'L':'1', '|':'1', 'Z':'2', 'S':'5', 'G':'6', 'T':'7', 'B':'8', 'P':'9', 'A':'4'}
        cleaned_rest = "".join([replacements.get(c, c) for c in rest])
        return letters + re.sub(r'\D', '', cleaned_rest)
    except: return raw_cin

def extract_cin_with_consensus(cv_image):
    try:
        pil_image = Image.fromarray(cv_image)
        versions = [pil_image, ImageEnhance.Contrast(pil_image).enhance(2.0), ImageEnhance.Sharpness(pil_image).enhance(2.0)]
        extracted_cins = []
        for img in versions:
            try:
                text = pytesseract.image_to_string(img, lang='ara+fra', config=TESS_CONFIG)
                match = re.search(r'(?:(?:تعريفه|بطاق[ةه]|بطاقت[هه]ا|الوطنية|رقم|CIN|C\.I\.N|N°|N\s*°|\bN\b)[\s\W]*|<[0-9]?)([A-Za-z]{1,2}[\s\-\.]*\d{4,8})', text, re.IGNORECASE)
                if match:
                    clean_cin = clean_moroccan_cin(match.group(1).upper())
                    if clean_cin and bool(re.match(r'^[A-Z]{1,2}\d{4,8}$', clean_cin)): extracted_cins.append(clean_cin)
            except: continue
        if not extracted_cins: return None
        return Counter(extracted_cins).most_common(1)[0][0]
    except: return None

def extract_text_fast(pdf_path, max_pages=3):
    full_text = ""
    consensus_cin = None
    try:
        with fitz.open(pdf_path) as doc:
            for page_num in range(min(len(doc), max_pages)):
                try:
                    page = doc.load_page(page_num)
                    
                    pix = page.get_pixmap(matrix=fitz.Matrix(3, 3))
                    img_bytes = pix.tobytes("png")
                    np_arr = np.frombuffer(img_bytes, np.uint8)
                    original_img_color = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
                    if original_img_color is None: continue
                    original_img_gray = cv2.cvtColor(original_img_color, cv2.COLOR_BGR2GRAY)
                    
                    if not consensus_cin: consensus_cin = extract_cin_with_consensus(original_img_gray)
                    
                    best_text = ""
                    max_score = -1
                    
                    angles = [None, cv2.ROTATE_180, cv2.ROTATE_90_CLOCKWISE, cv2.ROTATE_90_COUNTERCLOCKWISE]
                    
                    # 1. PaddleOCR with Smart Keyword Scoring
                    for angle in angles:
                        img_rot = original_img_color.copy()
                        if angle is not None: img_rot = cv2.rotate(img_rot, angle)
                        
                        try:
                            result = paddle_engine.ocr(img_rot, cls=False)
                            if result and result[0]:
                                paddle_text = " \n ".join([line[1][0] for line in result[0]])
                                
                                # Score = (Arabic words * 1) + (Specific French Cadastral Keywords * 10)
                                ar_words = len(re.findall(r'[أ-ي]{3,}', paddle_text))
                                fr_keywords = len(re.findall(r'(?i)(nord|direction|cadastre|echelle|parcelle|propri[éèe]t[éèe]|titre|zone|mappe|plan|contenance|dite)', paddle_text))
                                
                                score = ar_words + (fr_keywords * 10)
                                
                                if score > max_score:
                                    max_score = score
                                    best_text = paddle_text
                        except: pass
                    
                    # 2. Tesseract Fallback with Smart Keyword Scoring
                    if max_score < 2:
                        for angle in angles:
                            img_rot = original_img_gray.copy()
                            if angle is not None: img_rot = cv2.rotate(img_rot, angle)
                            
                            img_tess = cv2.resize(img_rot, None, fx=1.2, fy=1.2, interpolation=cv2.INTER_CUBIC)
                            try:
                                extracted = pytesseract.image_to_string(Image.fromarray(img_tess), lang='ara+fra', config=TESS_CONFIG)
                                
                                ar_words = len(re.findall(r'[أ-ي]{3,}', extracted))
                                fr_keywords = len(re.findall(r'(?i)(nord|direction|cadastre|echelle|parcelle|propri[éèe]t[éèe]|titre|zone|mappe|plan|contenance|dite)', extracted))
                                
                                score = ar_words + (fr_keywords * 10)
                                
                                if score > max_score:
                                    max_score = score
                                    best_text = extracted
                            except: pass

                    full_text += best_text + "\n"
                except: continue
    except: pass
    
    if consensus_cin: full_text += f"\nCIN {consensus_cin}\n"
        
    # Only generate debug file if extraction appears to have failed
    ar_words = len(re.findall(r'[أ-ي]{3,}', full_text))
    fr_keywords = len(re.findall(r'(?i)(nord|direction|cadastre|echelle|parcelle|propri[éèe]t[éèe]|titre|zone|mappe|plan|contenance|dite)', full_text))
    total_score = ar_words + (fr_keywords * 10)
    
    # Debug file only if text is garbage (no valid content detected)
    if total_score < 3:
        try:
            with open(str(pdf_path) + "_OCR_DEBUG.txt", "w", encoding="utf-8") as debug_file:
                debug_file.write("=== EXACT OCR EXTRACTED TEXT ===\n\n" + full_text)
                debug_file.write(f"\n\n=== DEBUG INFO ===\n")
                debug_file.write(f"Arabic words: {ar_words}\n")
                debug_file.write(f"French keywords: {fr_keywords}\n")
                debug_file.write(f"Total score: {total_score}\n")
                debug_file.write("WARNING: Low score indicates possible OCR failure!\n")
        except: pass
    
    return full_text
