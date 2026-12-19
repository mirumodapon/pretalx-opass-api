from pretalx.common.plugins import get_all_plugins


def test_plugin_is_registered():
    assert "pretalx_opass" in [plugin.module for plugin in get_all_plugins()]
