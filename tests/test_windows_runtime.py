from memo.system.windows_runtime import CPP_RUNTIME, copy_cpp_runtime


def test_runtime_is_put_next_to_the_engine(tmp_path):
    bundled, engine = tmp_path / "bundled", tmp_path / "engine"
    bundled.mkdir()
    engine.mkdir()
    for name in CPP_RUNTIME:
        (bundled / name).write_bytes(b"new")
    (engine / CPP_RUNTIME[0]).write_bytes(b"shipped with the engine")

    copy_cpp_runtime(engine, [tmp_path / "absent", bundled])

    assert (engine / CPP_RUNTIME[0]).read_bytes() == b"shipped with the engine"
    assert all((engine / name).read_bytes() == b"new" for name in CPP_RUNTIME[1:])
