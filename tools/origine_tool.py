import re, os, shutil

def detect_origine(text_clean):
    """Check if text matches ORIGINE (property origin/contract) patterns."""
    pattern = r'محكم[ةه]\s*الاستئناف|وزار[ةه]\s*العدل|قضاء\s*الأسر[ةه]|عقد\s*بيع|رسم\s*شراء|موجب\s*ملكي[ةه]|[إا]راث[ةه]'
    return bool(re.search(pattern, text_clean, re.IGNORECASE))

def process_origine(file_path, file_name, parcel_num, target_dir):
    """Process ORIGINE-PROPRIETE document: rename and move to target directory."""
    doc_type = "ORIGINE-PROPRIETE"
    new_name = f"P{parcel_num}-{doc_type}.pdf"
    dest_path = os.path.join(target_dir, new_name)
    counter = 1
    while os.path.exists(dest_path):
        new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter += 1
    shutil.move(file_path, dest_path)
    return 'COMPLETE', f"✅ تم فرز أصل التملك: {new_name}", new_name
