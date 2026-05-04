import os
import shutil

def detect_origine(text_clean):
    """Detect Origine de Propriété (Ownership Deeds, Malkiya, Achats) with extremely high fault tolerance."""
    text_lower = text_clean.lower().replace('\n', ' ')
    
    strong_keywords = [
        "رسم ملكية", "عقد شراء", "عقد بيع", "أصل التملك", "شراء", "ملكي", "ملكية",
        "مدة تزيد", "مداة تزيد", "منازع ينازعه", "متأزع نازيم", "يعارضه", "يعارةيه"
    ]
    supporting_keywords = [
        "يشهد", "عدلان", "الحد لان", "بمضمن رسم", "الحمد لله", "كناش", "صحيفة", "عدد", 
        "قسم التوثيق", "قسم التوثين", "قسم التوثي", "محكمة التوثيق", "المحكمة", 
        "المحكمة الابتدائية", "لمحكمة الا بتد اثية", "المحكمةالابتد", 
        "وزارة العدل", "وزارةالعسددل", "15 سنة"
    ]
    
    score = sum(3 for kw in strong_keywords if kw in text_lower)
    score += sum(1 for kw in supporting_keywords if kw in text_lower)
    
    return score >= 3

def process_origine(file_path, file_name, parcel_num, target_dir):
    """Process and rename to ORIGINE-PROPRIETE."""
    # STRICTLY ENFORCE THE NEW NAME HERE
    doc_type = "ORIGINE-PROPRIETE"
    new_name = f"P{parcel_num}-{doc_type}.pdf"
    dest_path = os.path.join(target_dir, new_name)
    
    # Handle multiple deeds for the same parcel (e.g., _1, _2)
    counter = 1
    while os.path.exists(dest_path):
        new_name = f"P{parcel_num}-{doc_type}_{counter}.pdf"
        dest_path = os.path.join(target_dir, new_name)
        counter += 1
        
    shutil.move(file_path, dest_path)
    return 'COMPLETE', f"✅ تم فرز أصل التملك: {new_name}", new_name

# Fallback aliases just in case app_logic.py is still calling the old function names
detect_acte = detect_origine
process_acte = process_origine
