"""Pack the app into one EC2 user-data script. Contains no secrets."""
import base64
import io
import pathlib
import tarfile

root = pathlib.Path(__file__).resolve().parent.parent
buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w:gz") as tar:
    for name in ("app.py", "rag.py", "requirements.txt", ".streamlit/config.toml"):
        data = (root / name).read_bytes().replace(b"\r\n", b"\n")
        info = tarfile.TarInfo(name)
        info.size, info.mode = len(data), 0o644
        tar.addfile(info, io.BytesIO(data))
payload = "\n".join(base64.encodebytes(buf.getvalue()).decode().split())
template = (root / "deploy" / "user_data.template.sh").read_text(encoding="utf-8")
out = template.replace("@@PAYLOAD@@", payload).replace("\r\n", "\n")
assert len(out.encode()) < 16384, "EC2 user data is limited to 16 KB"
(root / "deploy" / "user_data.sh").write_bytes(out.encode())
print("user_data.sh:", len(out.encode()), "bytes")
