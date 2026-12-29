import io
import zipfile

from kitsmith import ldraw_lib


def test_download_sends_named_user_agent(tmp_path, monkeypatch):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("ldraw/parts/3001.dat", "0 Brick 2 x 4")
        zf.writestr("ldraw/LDConfig.ldr", "0 config")
    seen = {}

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def fake(req, timeout=0):
        seen["ua"] = req.get_header("User-agent")
        return Resp(buf.getvalue())

    monkeypatch.setenv("KITSMITH_DATA", str(tmp_path))
    monkeypatch.delenv("KITSMITH_LDRAW", raising=False)
    monkeypatch.setattr("urllib.request.urlopen", fake)
    lib = ldraw_lib.ensure_ldraw_library(progress=lambda m: None)
    assert (lib / "parts" / "3001.dat").exists()
    assert seen["ua"] and "kitsmith" in seen["ua"] and "Python-urllib" not in seen["ua"]
    assert not (tmp_path / "complete.zip").exists()
