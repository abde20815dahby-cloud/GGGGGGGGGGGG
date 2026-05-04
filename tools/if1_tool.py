import re
import os
import time
import shutil
import fitz

def detect_if1(text_clean):
    # شبكة صيد واسعة تشمل العربية والفرنسية مع توقع أخطاء الـ OCR
    # Page 1: مطلب تحفيظ + الوكالة الوطنية
    # Page 2: بيان الحقوق + Droits réels + Charges Foncière
    pattern = r'تعرضات\s*وطلبات|Oppositions\s+et\s+demandes|مطلب\s*تحف[يیي]ظ|Agence\s+Nationale|Conservation\s+Fonci[eè]re|الوكال[ةه]\s*الوطني[ةه]|تصريح\s*متعلق\s*بالحياز|relative\s*[aà]\s*la\s*possession|بيان\s*الحقوق|Droits\s*r[eé]els|Charges\s*Fonci[eè]re|Contenance\s*totale|Valeur\s*v[eé]nale|Valeurs\s*venate|R[eé]q\s*n'
    return bool(re.search(pattern, text_clean, re.IGNORECASE))

def merge_pdfs_safe(file1, file2, output_path):
    """Merge two PDFs safely using PyMuPDF (fitz)."""
    try:
        merged_doc = fitz.open()
        for pdf_path in [file1, file2]:
            with fitz.open(pdf_path) as doc:
                merged_doc.insert_pdf(doc)
        merged_doc.save(output_path)
        merged_doc.close()
        return True
    except Exception as e:
        print(f"[MERGE ERROR] {e}")
        return False

def fix_internal_if1_order(file_path):
    """
    Internal Self-Correction: Fix inverted page order within a single IF1 PDF.
    If Page 1 contains Page 2 keywords (Droits Réels) and vice versa, swap them.
    
    Returns: True if fixed, False otherwise
    """
    try:
        with fitz.open(file_path) as doc:
            if len(doc) != 2:
                return False  # Only handle exactly 2 pages
            
            p1_text = doc[0].get_text()
            p2_text = doc[1].get_text()
            
            # Page 1 keywords (should be in Page 1, not Page 2)
            page1_kw = ["مطلب تحفيظ", "مطلب تحفیظ", "تعرضات", "وطلبات", "الوكالة الوطنية", "agence nationale"]
            # Page 2 keywords (should be in Page 2, not Page 1)
            page2_kw = ["بيان الحقوق", "droits réels", "droits reels", "charges", "foncière", "contenance", "valeur"]
            
            # Check if Page 1 actually contains Page 2 content (inverted)
            is_p1_actually_p2 = any(kw.lower() in p1_text.lower() for kw in page2_kw)
            # Check if Page 2 actually contains Page 1 content (inverted)
            is_p2_actually_p1 = any(kw.lower() in p2_text.lower() for kw in page1_kw)
            
            # If both conditions are true, pages are inverted
            if is_p1_actually_p2 and is_p2_actually_p1:
                print(f"[IF1 SELF-CORRECTION] Inverted pages detected in {file_path}, swapping...")
                doc.move_page(1, 0)  # Move Page 2 to position 0 (front)
                doc.save(file_path, incremental=False, encryption=fitz.PDF_ENCRYPT_KEEP)
                print(f"[IF1 SELF-CORRECTION] Pages swapped successfully!")
                return True
                
            # Also handle case where Page 1 has Page 2 content but Page 2 content is unclear
            if is_p1_actually_p2:
                print(f"[IF1 SELF-CORRECTION] Page 1 has Page 2 content, swapping...")
                doc.move_page(1, 0)
                doc.save(file_path, incremental=False, encryption=fitz.PDF_ENCRYPT_KEEP)
                return True
                
    except Exception as e:
        print(f"[IF1 SELF-CORRECTION ERROR] {e}")
        pass
    return False

def process_if1_smart_waiting_room(file_path, file_name, parcel_num, room, target_dir, text_clean):
    """
    Handles the IF1 Smart Waiting Room logic.
    Target: Exactly 2 pages.
    """
    try:
        with fitz.open(file_path) as doc:
            num_pages = len(doc)
    except Exception as e:
        return 'ERROR', f"❌ خطأ في قراءة صفحات {file_name}: {str(e)[:50]}", None

    doc_type = "IF1"
    
    # 1. المطلب كامل من البداية (2 صفحات أو أكثر)
    if num_pages >= 2:
        # 🔄 Internal Self-Correction: Check and fix inverted pages in 2-page files
        if num_pages == 2:
            fixed = fix_internal_if1_order(file_path)
            if fixed:
                print(f"[IF1] Internal page order corrected for {file_name}")
        
        new_name = f"P{parcel_num}-{doc_type}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
            dest_path = os.path.join(target_dir, new_name)
            counter += 1
        shutil.move(file_path, dest_path)
        return 'COMPLETE', f"✅ تم فرز المطلب الكامل ({num_pages} صفحات): {new_name}", new_name

    # 2. المطلب ناقص (صفحة 1 فقط)، ندخله قاعة الانتظار
    if "IF1_PENDING" not in room:
        pending_name = f"TEMP_P{parcel_num}_IF1_PART_{int(time.time())}.pdf"
        pending_path = os.path.join(target_dir, pending_name)
        shutil.move(file_path, pending_path)
        room["IF1_PENDING"] = pending_path
        return 'WAITING', f"⏳ {file_name} (مطلب) ناقص ({num_pages} صفحة). تم وضعه في قاعة الانتظار...", None

    # 3. الجزء الثاني وصل! الدمج الذكي
    existing_part = room["IF1_PENDING"]
    
    # التعرف الذكي على الصفحة الثانية (كلمات فرنسية وعربية قوية)
    is_page_2 = any(kw.lower() in text_clean.lower() for kw in [
        "بيان الحقوق", "droits réels", "droits reels", "charges", "foncière", "fonciere", "contenance", "valeur", "venate"
    ])
    
    temp_merge_name = f"TEMP_MERGE_IF1_{int(time.time())}.pdf"
    temp_merge_path = os.path.join(target_dir, temp_merge_name)

    # الترتيب: الصفحة 2 في الأخير
    if is_page_2:
        success = merge_pdfs_safe(existing_part, file_path, temp_merge_path)
    else:
        success = merge_pdfs_safe(file_path, existing_part, temp_merge_path)

    if not success:
        return 'ERROR', f"❌ فشل دمج أجزاء المطلب للقطعة {parcel_num}", None

    # تنظيف الأجزاء المجزأة القديمة
    try: os.remove(existing_part)
    except: pass
    try: os.remove(file_path)
    except: pass

    # فحص النتيجة بعد الدمج
    with fitz.open(temp_merge_path) as merged_doc:
        new_total_pages = len(merged_doc)

    if new_total_pages >= 2:
        new_name = f"P{parcel_num}-{doc_type}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter = 1
        while os.path.exists(dest_path):
            new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
            dest_path = os.path.join(target_dir, new_name)
            counter += 1
            
        os.rename(temp_merge_path, dest_path)
        del room["IF1_PENDING"]
        return 'COMPLETE', f"🧩 اكتمل المطلب بنجاح ({new_total_pages} صفحات): {new_name}", new_name
    else:
        room["IF1_PENDING"] = temp_merge_path 
        return 'MERGED_WAITING', f"⏳ الدمج تم ولكن المطلب ناقص ({new_total_pages} صفحة)...", None

# Legacy function for backward compatibility
def process_if1(file_path, file_name, parcel_num, target_dir):
    """Legacy process function for simple IF1 processing."""
    doc_type = "IF1"
    new_name = f"P{parcel_num}-{doc_type}.pdf"
    dest_path = os.path.join(target_dir, new_name)
    counter = 1
    while os.path.exists(dest_path):
        new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter += 1
    shutil.move(file_path, dest_path)
    return 'COMPLETE', f"✅ تم فرز المطلب: {new_name}", new_name
