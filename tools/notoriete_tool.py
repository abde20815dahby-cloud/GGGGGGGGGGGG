import re
import os
import shutil

def detect_notoriete(text_clean):
    """Detect Acte de Notoriété (Notoriety Deeds / شهادة بالملك)."""
    text_lower = text_clean.lower()
    
    # Keywords specific to Moroccan notoriety deeds
    notoriete_keywords = [
        "شهادةبالملك", "شهادة بالملك", "التحفيظ الجماعي", "تحفيظ جماعي",
        "شهادة ملكية", "عدلان يشهد", "شهادة إدارية", "قائد المقاطعة",
        "السلطة المحلية", "شهادة بالتملك", "طبيعة التعرض", "الملك العام",
        "الملك الخاص", "أراضي الجموع"
    ]
    
    return any(kw in text_lower for kw in notoriete_keywords)

def process_notoriete(file_path, file_name, parcel_num, target_dir):
    """Process and move the Acte de Notoriété document."""
    doc_type = "ACTE-NOTORIETE"
    new_name = f"P{parcel_num}-{doc_type}.pdf"
    dest_path = os.path.join(target_dir, new_name)
    
    # Handle duplicates if an ACTE-NOTORIETE already exists
    counter = 1
    while os.path.exists(dest_path):
        new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter += 1
        
    shutil.move(file_path, dest_path)
    return 'COMPLETE', f"✅ تم فرز الشهادة الإدارية: {new_name}", new_name
