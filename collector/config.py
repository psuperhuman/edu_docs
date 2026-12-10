from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "EDUCATION_DATA"

JEE_MAIN_DIR = DATA_DIR / "JEE" / "JEE_MAIN"
JEE_AIEEE_DIR = JEE_MAIN_DIR / "AIEEE"
JEE_ADV_DIR = DATA_DIR / "JEE" / "JEE_ADVANCED"
JEE_KEYS_DIR = DATA_DIR / "JEE" / "ANSWER_KEYS"
JEE_SOLUTIONS_DIR = DATA_DIR / "JEE" / "SOLUTIONS"

NCERT_DIR = DATA_DIR / "NCERT"
CBSE_DIR = DATA_DIR / "CBSE"
METADATA_DIR = DATA_DIR / "METADATA"
REPORTS_DIR = DATA_DIR / "REPORTS"
EXTRACTED_DIR = DATA_DIR / "EXTRACTED"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

DEFAULT_TIMEOUT = 30
MAX_RETRIES = 3
RATE_LIMIT_SECONDS = 0.6


def ensure_directory_tree():
    """Create the standardized EDUCATION_DATA directory hierarchy."""
    dirs = [
        JEE_KEYS_DIR,
        JEE_SOLUTIONS_DIR,
        METADATA_DIR,
        REPORTS_DIR,
        EXTRACTED_DIR,
        NCERT_DIR / "CLASS_09",
        NCERT_DIR / "CLASS_10",
        NCERT_DIR / "CLASS_11" / "PHYSICS",
        NCERT_DIR / "CLASS_11" / "CHEMISTRY",
        NCERT_DIR / "CLASS_11" / "MATHEMATICS",
        NCERT_DIR / "CLASS_12" / "PHYSICS",
        NCERT_DIR / "CLASS_12" / "CHEMISTRY",
        NCERT_DIR / "CLASS_12" / "MATHEMATICS",
        NCERT_DIR / "HISTORICAL_EDITIONS",
        NCERT_DIR / "EXEMPLAR",
        CBSE_DIR / "CLASS_10",
        CBSE_DIR / "CLASS_12",
        CBSE_DIR / "SAMPLE_PAPERS",
        CBSE_DIR / "MARKING_SCHEMES",
    ]
    for y in range(2007, 2013):
        dirs.append(JEE_AIEEE_DIR / str(y))
    for y in range(2013, 2027):
        dirs.append(JEE_MAIN_DIR / str(y))
    for y in range(2007, 2027):
        dirs.append(JEE_ADV_DIR / str(y))
    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
