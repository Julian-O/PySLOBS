# Changelog

User-visible changes, for release notes. Each entry is added in the same
commit as the change. At release time, "Unreleased" gets the version number.

## Unreleased

- Fixed: if Streamlabs Desktop sent a scene item's position as a list
  rather than a dict, `transform.position` was a 1-tuple containing an
  `IVec2` instead of an `IVec2`, so `.position.x` raised `AttributeError`.
- Fixed: two `ProtocolError` messages ("Expected void response" and
  "should include `id` or `result`") showed as a tuple with an unfilled
  `%s`/`%r` instead of a formatted message.
- Packaging: moved from `setup.py` to `pyproject.toml`. The MIT license is
  now declared in the package metadata, so it shows on PyPI.
