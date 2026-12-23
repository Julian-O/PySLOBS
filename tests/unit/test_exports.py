import pyslobs


def test_every_name_in_all_can_be_imported():
    missing = [name for name in pyslobs.__all__ if not hasattr(pyslobs, name)]
    assert missing == []


def test_public_types_are_exported():
    # Types that public methods return or take must be importable from pyslobs.
    for name in [
        "IAudioSourceModel",
        "ISceneNodeAddOptions",
        "ISelectionModel",
        "ISourceModel",
    ]:
        assert name in pyslobs.__all__
