"""Where uploaded PDFs are kept after indexing.

If ``UPLOAD_BUCKET`` is set (AWS), the original PDF goes to S3 under
``uploads/<file_id>.pdf``. Otherwise (local dev, Railway) it stays on local disk
under ``DATA_DIR/uploads``. The chat path never reads the PDF back: retrieval
only needs the vectors in Postgres.
"""

import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("DATA_DIR") or Path(__file__).resolve().parent.parent)
UPLOAD_DIR = DATA_DIR / "uploads"


def upload_bucket() -> str | None:
    return os.environ.get("UPLOAD_BUCKET") or None


def store_pdf(file_id: str, local_path: Path) -> str:
    """Persist the PDF and return where it ended up. Blocking: use ``asyncio.to_thread``."""
    bucket = upload_bucket()
    key = f"uploads/{file_id}.pdf"
    if bucket:
        import boto3  # imported lazily so local dev does not need AWS credentials

        boto3.client("s3").upload_file(
            str(local_path), bucket, key, ExtraArgs={"ContentType": "application/pdf"}
        )
        return f"s3://{bucket}/{key}"

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    dest = UPLOAD_DIR / f"{file_id}.pdf"
    if local_path != dest:
        dest.write_bytes(local_path.read_bytes())
    return str(dest)
