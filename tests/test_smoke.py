def test_package_importable():
    import bidagent
    assert bidagent.__version__ == "0.1.0"
