import re, os, time, shutil, fitz

def detect_pv(text_clean):
    """Detect PV-AQUIESSEMENT documents (Text agreements AND Map/Croquis pages)."""
    text_lower = text_clean.lower()
    
    # Expanded hybrid keywords: Arabic PV terms + Extensive French mapping terms
    pv_keywords = [
        "محضر التحديد", "عملية التحديد", "الموافقة على عملية", "تحديد", 
        "croquis", "nord", "echelle", "cadastre", 
        "parcelle", "mappe", "i.f.e", "sous_zone", "propriété dite", "propriete dite"
    ]
    
    return any(kw in text_lower for kw in pv_keywords)

def merge_pdfs_safe(file1, file2, output_path):
    try:
        merged_doc = fitz.open()
        for pdf_path in [file1, file2]:
            with fitz.open(pdf_path) as doc: merged_doc.insert_pdf(doc)
        merged_doc.save(output_path)
        merged_doc.close()
        return True
    except: return False

def process_pv_smart_waiting_room(file_path, file_name, parcel_num, room, target_dir, text_clean):
    try:
        with fitz.open(file_path) as doc: num_pages = len(doc)
    except: return 'ERROR', f"❌ خطأ", None

    doc_type = "PV-AQUIESSEMENT"

    if num_pages >= 3:
        new_name = f"P{parcel_num}-{doc_type}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
            dest_path = os.path.join(target_dir, new_name)
            counter += 1
        shutil.move(file_path, dest_path)
        return 'COMPLETE', f"✅ تم فرز المحضر: {new_name}", new_name

    if "PV_PENDING" not in room:
        pending_name = f"TEMP_P{parcel_num}_PV_{int(time.time())}.pdf"
        pending_path = os.path.join(target_dir, pending_name)
        shutil.move(file_path, pending_path)
        room["PV_PENDING"] = pending_path
        return 'WAITING', f"⏳ {file_name} ناقص. قاعة الانتظار...", None

    existing_part = room["PV_PENDING"]
    
    # 🚀 MAGIC SORTING VIA OCR TEXT: Is the currently incoming file the Arabic Text page?
    text_kws = ["موافقة", "أصرح", "بطاقة", "وطنية", "ساكن", "مشتملات", "عملية", "توقيع", "الموقع"]
    is_text_page = any(kw in text_clean.lower() for kw in text_kws)

    temp_merge_path = os.path.join(target_dir, f"TEMP_MERGE_PV_{int(time.time())}.pdf")
    
    # If it is the Text Agreement page, it MUST go first (file_path, existing_part)
    # If it is a Map/Croquis, it goes last (existing_part, file_path)
    if is_text_page:
        success = merge_pdfs_safe(file_path, existing_part, temp_merge_path)
    else:
        success = merge_pdfs_safe(existing_part, file_path, temp_merge_path)

    if not success: return 'ERROR', f"❌ فشل الدمج", None

    try: os.remove(existing_part); os.remove(file_path)
    except: pass

    with fitz.open(temp_merge_path) as merged_doc: new_total_pages = len(merged_doc)

    if new_total_pages >= 3:
        new_name = f"P{parcel_num}-{doc_type}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
            dest_path = os.path.join(target_dir, new_name)
            counter += 1
        os.rename(temp_merge_path, dest_path)
        del room["PV_PENDING"]
        return 'COMPLETE', f"🧩 اكتمل المحضر مرتباً: {new_name}", new_name
    else:
        room["PV_PENDING"] = temp_merge_path
        return 'MERGED_WAITING', f"⏳ الدمج تم ولكن ناقص ({new_total_pages} صفحات)...", None

def process_pv(file_path, file_name, parcel_num, target_dir):
    return process_pv_smart_waiting_room(file_path, file_name, parcel_num, {}, target_dir, "")
