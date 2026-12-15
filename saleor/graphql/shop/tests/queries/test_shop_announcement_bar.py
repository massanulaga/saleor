from ....tests.utils import get_graphql_content

SHOP_ANNOUNCEMENT_BAR_QUERY = """
    query {
        shop { announcementBarEnabled announcementBarMessage }
    }
"""


def test_shop_announcement_bar_defaults_to_off_and_empty(api_client, site_settings):
    # given: freshly created site settings (default)
    assert site_settings.announcement_bar_enabled is False
    assert site_settings.announcement_bar_message == ""

    # when
    response = api_client.post_graphql(SHOP_ANNOUNCEMENT_BAR_QUERY)
    content = get_graphql_content(response)

    # then
    assert content["data"]["shop"]["announcementBarEnabled"] is False
    assert content["data"]["shop"]["announcementBarMessage"] == ""


def test_shop_announcement_bar_reflects_stored_values(api_client, site_settings):
    # given
    site_settings.announcement_bar_enabled = True
    site_settings.announcement_bar_message = "Store closes at 6 PM"
    site_settings.save(
        update_fields=["announcement_bar_enabled", "announcement_bar_message"]
    )

    # when
    response = api_client.post_graphql(SHOP_ANNOUNCEMENT_BAR_QUERY)
    content = get_graphql_content(response)

    # then
    assert content["data"]["shop"]["announcementBarEnabled"] is True
    assert content["data"]["shop"]["announcementBarMessage"] == "Store closes at 6 PM"


def test_shop_announcement_bar_switch_off_with_message_stored(
    api_client, site_settings
):
    # given
    site_settings.announcement_bar_enabled = False
    site_settings.announcement_bar_message = "Hidden message"
    site_settings.save(
        update_fields=["announcement_bar_enabled", "announcement_bar_message"]
    )

    # when
    response = api_client.post_graphql(SHOP_ANNOUNCEMENT_BAR_QUERY)
    content = get_graphql_content(response)

    # then
    assert content["data"]["shop"]["announcementBarEnabled"] is False
    assert content["data"]["shop"]["announcementBarMessage"] == "Hidden message"


def test_shop_announcement_bar_empty_message_returns_empty_string(
    api_client, site_settings
):
    # given
    site_settings.announcement_bar_enabled = True
    site_settings.announcement_bar_message = ""
    site_settings.save(
        update_fields=["announcement_bar_enabled", "announcement_bar_message"]
    )

    # when
    response = api_client.post_graphql(SHOP_ANNOUNCEMENT_BAR_QUERY)
    content = get_graphql_content(response)

    # then
    assert content["data"]["shop"]["announcementBarMessage"] == ""
