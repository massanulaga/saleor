import pytest
from django.utils import timezone

from .....core.gift import GiftCardType
from ....core.utils import to_global_id_or_none
from ....tests.utils import get_graphql_content

CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION = """
    mutation checkoutGiftMessageUpdate(
        $id: ID!
        $input: CheckoutGiftMessageUpdateInput!
    ) {
        checkoutGiftMessageUpdate(id: $id, input: $input) {
            checkout {
                id
                giftMessage
                giftCardType
            }
            checkoutErrors {
                field
                code
                message
            }
        }
    }
"""


def test_checkout_gift_message_update_sets_message_and_card_type(
    user_api_client, checkout_with_item
):
    # given
    previous_last_change = checkout_with_item.last_change
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": "Happy birthday!", "giftCardType": "BIRTHDAY"},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert not data["checkoutErrors"]
    assert data["checkout"]["giftMessage"] == "Happy birthday!"
    assert data["checkout"]["giftCardType"] == "BIRTHDAY"
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == "Happy birthday!"
    assert checkout_with_item.gift_card_type == GiftCardType.BIRTHDAY
    assert checkout_with_item.last_change != previous_last_change


def test_checkout_gift_message_update_omitted_fields_keep_stored_values(
    user_api_client, checkout_with_item
):
    # given
    checkout_with_item.gift_message = "Stored message"
    checkout_with_item.gift_card_type = GiftCardType.WEDDING
    checkout_with_item.save(update_fields=["gift_message", "gift_card_type"])
    variables = {"id": to_global_id_or_none(checkout_with_item), "input": {}}

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert not data["checkoutErrors"]
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == "Stored message"
    assert checkout_with_item.gift_card_type == GiftCardType.WEDDING


@pytest.mark.parametrize(
    ("_case", "gift_message_arg"),
    [
        ("null clears message", None),
        ("empty string clears message", ""),
    ],
)
def test_checkout_gift_message_update_clears_values(
    _case, gift_message_arg, user_api_client, checkout_with_item
):
    # given
    checkout_with_item.gift_message = "Stored message"
    checkout_with_item.gift_card_type = GiftCardType.CELEBRATION
    checkout_with_item.save(update_fields=["gift_message", "gift_card_type"])
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": gift_message_arg, "giftCardType": None},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert not data["checkoutErrors"]
    assert data["checkout"]["giftMessage"] == ""
    assert data["checkout"]["giftCardType"] is None
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == ""
    assert checkout_with_item.gift_card_type == ""


def test_checkout_gift_message_update_accepts_300_characters(
    user_api_client, checkout_with_item
):
    # given
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": "a" * 300},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert not data["checkoutErrors"]
    checkout_with_item.refresh_from_db()
    assert len(checkout_with_item.gift_message) == 300


@pytest.mark.parametrize(
    ("_case", "gift_message"),
    [
        ("301 characters", "a" * 301),
        ("line feed", "first line\nsecond line"),
        ("carriage return", "first line\rsecond line"),
    ],
)
def test_checkout_gift_message_update_rejects_invalid_message(
    _case, gift_message, user_api_client, checkout_with_item
):
    # given
    checkout_with_item.gift_message = "Stored message"
    checkout_with_item.save(update_fields=["gift_message"])
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": gift_message},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert data["checkout"] is None
    assert [(error["field"], error["code"]) for error in data["checkoutErrors"]] == [
        ("giftMessage", "INVALID")
    ]
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == "Stored message"


def test_checkout_gift_message_update_rejects_unknown_card_type(
    user_api_client, checkout_with_item
):
    # given
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": "Hello", "giftCardType": "BIRTHDAY_PARTY"},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response, ignore_errors=True)
    assert content["errors"]
    assert content.get("data") is None
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == ""


def test_checkout_gift_message_update_rejected_while_completing(
    user_api_client, checkout_with_item
):
    # given
    checkout_with_item.completing_started_at = timezone.now()
    checkout_with_item.save(update_fields=["completing_started_at"])
    variables = {
        "id": to_global_id_or_none(checkout_with_item),
        "input": {"giftMessage": "Too late"},
    }

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert data["checkout"] is None
    assert [error["field"] for error in data["checkoutErrors"]] == ["id"]
    checkout_with_item.refresh_from_db()
    assert checkout_with_item.gift_message == ""


def test_checkout_gift_message_update_completed_checkout_not_found(
    user_api_client, checkout_with_item
):
    # given
    checkout_id = to_global_id_or_none(checkout_with_item)
    checkout_with_item.delete()
    variables = {"id": checkout_id, "input": {"giftMessage": "Too late"}}

    # when
    response = user_api_client.post_graphql(
        CHECKOUT_GIFT_MESSAGE_UPDATE_MUTATION, variables
    )

    # then
    content = get_graphql_content(response)
    data = content["data"]["checkoutGiftMessageUpdate"]
    assert data["checkout"] is None
    assert [error["code"] for error in data["checkoutErrors"]] == ["NOT_FOUND"]
