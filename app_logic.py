"""
Application logic for document validation and fuzzy matching.
Uses modular tools from the tools/ directory.
"""
import re
from rapidfuzz import fuzz

from config import FUZZY_DICT
from database import get_known_cadastral_data
from ocr_engine import clean_moroccan_cin

import re, os, shutil
from tools.if1_tool import detect_if1, process_if1_smart_waiting_room
from tools.origine_tool import detect_origine, process_origine
from tools.pv_tool import detect_pv, process_pv_smart_waiting_room
from tools.acte_tool import detect_acte, process_acte

def detect_and_route(text, file_path, file_name, parcel_num, target_dir, 
                     waiting_room=None, thread_lock=None, 
                     log_callback=None, db_callback=None):
    """
    Central Router: Detects document type and routes to appropriate tool for processing.
    
    Returns: (status, message, doc_type or None, new_filename or None)
             status: 'COMPLETE', 'WAITING', 'ERROR', 'UNKNOWN'
    """
    debug_log = ["\n" + "═"*45, "🧠 [الموجه المركزي - نظام الأدوات المستقلة]"]
    
    # 🧹 Deep cleaning of OCR text
    text_clean = re.sub(r'\s+', ' ', text)

    # 🛠️ Route to IF1 Tool (with Smart Waiting Room for 2-page documents)
    if detect_if1(text_clean):
        debug_log.append("✅ توجيه لأداة IF1")
        if log_callback:
            log_callback("\n".join(debug_log))
        
        # IF1 requires waiting_room and thread_lock for Smart Waiting Room
        if waiting_room is None or thread_lock is None:
            return 'ERROR', "IF1 requires waiting_room and thread_lock", None, None
        
        with thread_lock:
            if parcel_num not in waiting_room:
                waiting_room[parcel_num] = {}
            room = waiting_room[parcel_num]
            
            status, msg, new_name = process_if1_smart_waiting_room(
                file_path, file_name, parcel_num, room, target_dir, text_clean
            )
            
            if status in ['COMPLETE'] and db_callback:
                db_callback(parcel_num, "IF1", new_name)
            elif status in ['WAITING', 'MERGED_WAITING']:
                # Still in waiting room, no DB entry yet
                pass
                
        return status, msg, "IF1", new_name

    # 🛠️ Route to ORIGINE Tool
    if detect_origine(text_clean):
        debug_log.append("✅ توجيه لأداة ORIGINE-PROPRIETE")
        if log_callback:
            log_callback("\n".join(debug_log))
        status, msg, new_name = process_origine(file_path, file_name, parcel_num, target_dir)
        if db_callback:
            db_callback(parcel_num, "ORIGINE-PROPRIETE", new_name)
        return status, msg, "ORIGINE-PROPRIETE", new_name

    # 🛠️ Route to PV-AQUIESSEMENT Tool (with Smart Waiting Room)
    if detect_pv(text_clean):
        debug_log.append("✅ توجيه لأداة PV-AQUIESSEMENT")
        if log_callback:
            log_callback("\n".join(debug_log))
        
        # PV requires waiting_room and thread_lock
        if waiting_room is None or thread_lock is None:
            return 'ERROR', "PV-AQUIESSEMENT requires waiting_room and thread_lock", None, None
        
        with thread_lock:
            if parcel_num not in waiting_room:
                waiting_room[parcel_num] = {}
            room = waiting_room[parcel_num]
            
            status, msg, new_name = process_pv_smart_waiting_room(
                file_path, file_name, parcel_num, room, target_dir, text_clean
            )
        
        if status == 'COMPLETE' and db_callback:
            db_callback(parcel_num, "PV-AQUIESSEMENT", new_name)
        return status, msg, "PV-AQUIESSEMENT", new_name

    # 🛠️ Route to ACTE Tool (Ownership Deeds)
    if detect_acte(text_clean):
        debug_log.append("✅ توجيه لأداة ACTE (أصل التملك)")
        if log_callback:
            log_callback("\n".join(debug_log))
        status, msg, new_name = process_acte(file_path, file_name, parcel_num, target_dir)
        if db_callback:
            db_callback(parcel_num, "ACTE", new_name)
        return status, msg, "ACTE", new_name

    # 🛠️ Route to NOTORIETE Tool (Administrative Notoriety Certificates)
    from tools.notoriete_tool import detect_notoriete, process_notoriete
    if detect_notoriete(text_clean):
        debug_log.append("✅ توجيه لأداة ACTE-NOTORIETE (شهادة إدارية)")
        if log_callback:
            log_callback("\n".join(debug_log))
        status, msg, new_name = process_notoriete(file_path, file_name, parcel_num, target_dir)
        if db_callback:
            db_callback(parcel_num, "ACTE-NOTORIETE", new_name)
        return status, msg, "ACTE-NOTORIETE", new_name

    debug_log.append("⚠️ تنبيه: لم يتم التعرف على الملف بواسطة أي أداة.")
    
    # 🔍 SMART UNRECOGNIZED DEBUG LOGGING
    # Create a debug file next to the unrecognized PDF containing the extracted text
    debug_filepath = str(file_path) + "_UNRECOGNIZED_OCR.txt"
    try:
        with open(debug_filepath, "w", encoding="utf-8") as debug_file:
            debug_file.write("=== ⚠️ UNRECOGNIZED DOCUMENT OCR TEXT ===\n")
            debug_file.write("Check the text below to understand why it missed the keywords:\n")
            debug_file.write("-" * 50 + "\n\n")
            debug_file.write(text_clean) # Use the variable holding the extracted OCR text
    except Exception:
        pass
    
    if log_callback:
        log_callback("\n".join(debug_log))
    return 'UNKNOWN', "لم يتم التعرف على نوع الملف", None, None


# Legacy function for backward compatibility
def detect_doc_type_fuzzy(text, threshold=75):
    """Legacy detection-only function for backward compatibility."""
    text_clean = re.sub(r'\s+', ' ', text)
    
    if detect_if1(text_clean):
        return {"IF1"}, "Detected: IF1"
    if detect_origine(text_clean):
        return {"ORIGINE-PROPRIETE"}, "Detected: ORIGINE-PROPRIETE"
    if detect_pv(text_clean):
        return {"PV-AQUIESSEMENT"}, "Detected: PV-AQUIESSEMENT"
    if detect_acte(text_clean):
        return {"ACTE"}, "Detected: ACTE (Ownership Deed)"
    
    from tools.notoriete_tool import detect_notoriete
    if detect_notoriete(text_clean):
        return {"ACTE-NOTORIETE"}, "Detected: ACTE-NOTORIETE"
    
    return set(), "Unknown document type"

def validate_and_correct_cin(extracted_cin, known_cins, threshold=75):
    """
    التحقق من CIN المستخرج وتصحيحه تلقائياً إذا كان مشابهاً جداً لبيانات معروفة
    """
    if not extracted_cin or extracted_cin == "SANS_CIN":
        return extracted_cin, False
    
    if not known_cins:
        return extracted_cin, False
    
    # تنظيف CIN المستخرج
    clean_extracted = clean_moroccan_cin(extracted_cin)
    
    # التحقق من التطابق التام أولاً
    if clean_extracted in known_cins:
        return clean_extracted, False  # لا يحتاج تصحيح
    
    # البحث عن التشابه باستخدام rapidfuzz
    best_match = None
    best_score = 0
    
    for known_cin in known_cins:
        # حساب درجة التشابه
        score = fuzz.ratio(clean_extracted.upper(), known_cin.upper())
        if score > best_score and score >= threshold:
            best_score = score
            best_match = known_cin
    
    if best_match and best_score >= threshold:
        # التصحيح التلقائي
        return best_match, True
    
    return clean_extracted, False

def validate_and_correct_parcelle(extracted_parcelle, known_parcelles, threshold=80):
    """
    التحقق من رقم القطعة المستخرج وتصحيحه تلقائياً
    """
    if not extracted_parcelle or extracted_parcelle == "N/A":
        return extracted_parcelle, False
    
    if not known_parcelles:
        return extracted_parcelle, False
    
    # توحيد تنسيق القطعة
    clean_extracted = re.sub(r'\D', '', extracted_parcelle).zfill(2)
    
    # التحقق من التطابق التام
    if clean_extracted in known_parcelles:
        return clean_extracted, False
    
    # البحث عن التشابه
    best_match = None
    best_score = 0
    
    for known_parcelle in known_parcelles:
        score = fuzz.ratio(clean_extracted, known_parcelle)
        if score > best_score and score >= threshold:
            best_score = score
            best_match = known_parcelle
    
    if best_match and best_score >= threshold:
        return best_match, True
    
    return clean_extracted, False

def cross_validate_extraction(extracted_cin, extracted_parcelle, log_func=None):
    """
    التحقق المتبادل من البيانات المستخرجة مقابل قاعدة البيانات
    """
    known_cins, known_parcelles = get_known_cadastral_data()
    
    corrections = []
    
    # التحقق من CIN
    corrected_cin, was_corrected_cin = validate_and_correct_cin(
        extracted_cin, known_cins, threshold=75
    )
    if was_corrected_cin:
        corrections.append(f"CIN: {extracted_cin} → {corrected_cin}")
    
    # التحقق من Parcelle
    corrected_parcelle, was_corrected_parcelle = validate_and_correct_parcelle(
        extracted_parcelle, known_parcelles, threshold=80
    )
    if was_corrected_parcelle:
        corrections.append(f"Parcelle: {extracted_parcelle} → {corrected_parcelle}")
    
    # تسجيل التصحيحات إذا وجدت
    if corrections and log_func:
        log_func(f"🔄 تصحيح تلقائي: {' | '.join(corrections)}")
    
    return corrected_cin, corrected_parcelle
