import pytest
import trimesh


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("PRINTQ_HOME", str(h))
    return h


@pytest.fixture
def cube(tmp_path):
    n = [0]

    def make(size):
        n[0] += 1
        p = tmp_path / f"cube{n[0]}.stl"
        trimesh.creation.box(extents=size).export(p)
        return p

    return make
