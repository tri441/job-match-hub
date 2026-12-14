"""Writes samples/eicar-test.docx: the harmless industry-standard antivirus test string inside a DOCX."""
import shutil
import zipfile
from pathlib import Path

SAMPLES = Path(__file__).parents[1] / "samples"
# Split so that this source file is not itself detected.
EICAR = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$" + "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"

if __name__ == "__main__":
    target = SAMPLES / "eicar-test.docx"
    shutil.copy(SAMPLES / "cv-en.docx", target)
    with zipfile.ZipFile(target, "a", zipfile.ZIP_DEFLATED) as z:
        z.writestr("word/embeddings/eicar.com", EICAR)
    print(target)
