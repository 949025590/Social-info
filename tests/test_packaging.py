from pathlib import Path


def test_installer_has_versioned_upgrade_and_safe_close():
    text = Path("installer.iss").read_text(encoding="utf-8")
    assert "AppId={{8A3F57B8-16E6-4C1D-9A1B-949025590001}" in text
    assert "AppVersion=0.4.0" in text
    assert "OutputBaseFilename=SocialInfo-Setup-0.4.0" in text
    assert "VersionInfoVersion=0.4.0.0" in text
    assert "--shutdown" in text
    assert "WaitForAppExit(10000)" in text
    assert "mbConfirmation, MB_YESNO" in text


def test_extension_and_package_versions_match():
    import json
    from social_info import __version__
    manifest = json.loads(Path("extension/manifest.json").read_text(encoding="utf-8"))
    assert manifest["version"] == __version__ == "0.4.0"
