from pathlib import Path

from django.core.exceptions import ValidationError


MAX_NOTE_FILE_SIZE = 50 * 1024 * 1024

MAX_TITLE_WORDS = 25
MAX_SUMMARY_WORDS = 450

def count_words(value):
    return len(value.split())
ALLOWED_FILE_TYPES = {
    "pdf": {".pdf"},
}


def validate_note_file(upload, post_type):
    if upload.size > MAX_NOTE_FILE_SIZE:
        raise ValidationError("Ukuran tiap file maksimal 50 MB.")

    suffix = Path(upload.name).suffix.lower()
    allowed = ALLOWED_FILE_TYPES.get(post_type, set())
    if suffix not in allowed:
        raise ValidationError("Unggahan hanya menerima file PDF.")

    header = upload.read(1024)
    upload.seek(0)
    if suffix == ".pdf" and b"%PDF-" not in header:
        raise ValidationError("Isi berkas tidak dikenali sebagai PDF.")
