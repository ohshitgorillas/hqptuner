"""The five CoreAudio settings staged and applied through the REST API reach a Mac daemon in one whole-form post."""

from pathlib import Path

from fake_mac_http import BEFORE_XML
from mac_preset_rig import applied, mac_api

#: What is staged, each value apart from the captured config's own; the page lists device 83.
STAGED = {
    "coreaudio_device": "83",
    "coreaudio_offset": "2",
    "coreaudio_bits": "24",
    "coreaudio_dop": "1",
    "coreaudio_anydsd": "1",
}
#: The file the daemon writes once it took them.
WRITTEN = applied(
    BEFORE_XML,
    device="83",
    dev_name="MacBook Pro Speakers",
    channel_offset="2",
    dac_bits="24",
    pack_sdm="1",
    any_dsd="1",
)


def test_mac_coreaudio_settings_staged_together_reach_the_daemon_in_one_config_post(tmp_path: Path) -> None:
    with mac_api(tmp_path, WRITTEN) as api:
        api.stage(**STAGED)
        api.post("/api/config/apply")
        posts = [(post.path, {name: post.fields.get(name) for name in STAGED}) for post in api.daemon.posts]
    assert posts == [("/config", STAGED)]
