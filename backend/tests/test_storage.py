from unittest.mock import MagicMock, patch

import src.storage as storage


def test_store_pdf_on_local_disk_without_bucket(tmp_path, monkeypatch):
    monkeypatch.delenv("UPLOAD_BUCKET", raising=False)
    monkeypatch.setattr(storage, "UPLOAD_DIR", tmp_path / "uploads")
    src = tmp_path / "in.pdf"
    src.write_bytes(b"%PDF-1.4\n")

    location = storage.store_pdf("abc", src)

    assert location == str(tmp_path / "uploads" / "abc.pdf")
    assert (tmp_path / "uploads" / "abc.pdf").read_bytes() == b"%PDF-1.4\n"


def test_store_pdf_uploads_to_s3_when_bucket_set(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_BUCKET", "my-bucket")
    src = tmp_path / "in.pdf"
    src.write_bytes(b"%PDF-1.4\n")
    s3 = MagicMock()

    with patch("boto3.client", return_value=s3):
        location = storage.store_pdf("abc", src)

    assert location == "s3://my-bucket/uploads/abc.pdf"
    s3.upload_file.assert_called_once_with(
        str(src), "my-bucket", "uploads/abc.pdf", ExtraArgs={"ContentType": "application/pdf"}
    )
